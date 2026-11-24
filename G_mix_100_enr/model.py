"""Cas G — Un mix ~100 % EnR passe-t-il une semaine sans vent ? Le modèle.

Quatre pays sont modélisés (FR, DE, ES, IT, comme le notebook « 100 % renouvelable » de l'édition 2025) sur la brique
:mod:`pommes_cases.europe` ; la Belgique, la Suisse et la Grande-Bretagne restent à leurs flux du TYNDP, imposés.

**Le parc « ~100 % EnR »** : celui du TYNDP 2026 NT+ 2040, dont on retire le thermique et le nucléaire
(``th:*:mw`` et ``capacite_nucleaire`` à zéro, électrolyse à zéro — système électrique seul) et dont on recale les
renouvelables (PV, éolien) par un facteur
d'échelle par pays, calculé pour que l'énergie disponible d'une année centrale (EnR + lacs) couvre la demande
annuelle moyenne + ``marge`` (:func:`facteur_echelle`). Lacs, STEP, batteries et effacements du TYNDP sont conservés.

**La pire semaine** : pour chaque année météo (WS), fenêtre de 168 h (une semaine, comme les budgets hebdomadaires
des lacs) qui maximise le résidu agrégé des quatre pays — demande nette − EnR − lacs (:func:`residu`,
:func:`pire_semaine`) — détectée sur les profils PECD de ce WS (méthode des sécheresses d'énergie renouvelable,
Morin et al. 2025, DOI 10.1016/j.renene.2025.123392). Elle est ensuite relue dans le dispatch : le délestage par
semaine du modèle dit si la semaine passe.

**Les leviers** (:data:`VARIANTES`), chacun rejoué sur les 3 WS publiés de 2040 et sur la pire année météo : batteries
× k, énergie STEP × k, turbine à hydrogène de secours (combustible H₂ à ``valeur_h2``), nucléaire français rajouté,
interconnexions FR + x GW, « sans stockage » (batteries et STEP à zéro) et un stockage de 100 h de type fer-air
(``fer_air_gw`` GW sur les quatre pays, répartis au prorata de la demande, :func:`parts_fer_air`), que ``grid.py``
balaie aussi avec le surdimensionnement et la turbine (son coût se calcule hors du modèle, dans ``couts.py``).

Un WS hors des trois publiés par le TYNDP (le scan des 30) : facteurs de charge du PECD de ce WS, demande, flux et
lacs remplacés par la moyenne horaire des WS publiés (repli de :mod:`pommes_cases.europe`, noté dans
``model.meta["ws_moyenne_horaire"]``).
"""

from __future__ import annotations

import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

ICI = Path(__file__).resolve().parent
REPO = ICI.parent
sys.path.insert(0, str(REPO))
from pommes_cases import europe as E  # noqa: E402
from pommes_cases.hypotheses import load_hypotheses  # noqa: E402
from pommes_cases.meteo import meteos, ws_poids  # noqa: E402
from pommes_cases.solve import solve_with_extra_constraints  # noqa: E402

H = load_hypotheses(ICI / "hypotheses.yaml")
V = lambda k: float(H.value(k))  # noqa: E731
ANNEE = int(V("annee"))
N = 8760
ZONES_G = ("FR", "DE", "ES", "IT")


def statuts() -> dict[str, str]:
    """Les quatre pays modélisés ; BE, CH, GB à flux imposés (statut ``"fixe"``)."""
    return E.statuts(*ZONES_G, autres="fixe")


def ws_central() -> str:
    """Le WS publié de plus grand poids (WS071 en 2040)."""
    p = ws_poids(ANNEE)
    return max(p, key=p.get)


def tous_les_ws() -> list[str]:
    """Les 30 WS de l'année cible (les quatre pays les ont tous en 2040 dans ``data/meteo``)."""
    return meteos("FR", ANNEE)


# --------------------------------------------------------------------------- le parc ~100 % EnR


def facteur_echelle(zone: str) -> float:
    """Facteur appliqué aux capacités renouvelables de ``zone`` pour couvrir la demande annuelle moyenne + marge.

    Énergie visée = (demande nette annuelle moyenne des 3 WS publiés × (1 + ``marge``)) − lacs annuels ; énergie
    disponible à facteur 1 = Σ capacités VRE du TYNDP × facteurs de charge du WS central. Les STEP et batteries ne
    comptent pas (énergie limitée), l'électrolyse non plus (c'est une demande)."""
    st = statuts()
    ws0 = ws_central()
    ez0 = E.entrees(ANNEE, ws0, zone, st)
    dem = float(np.mean([E.entrees(ANNEE, w, zone, st).demande_nette.sum() for w in E.ws_publies(ANNEE)]))
    lac = float(np.mean([E.entrees(ANNEE, w, zone, st).lac_hebdo.sum() for w in E.ws_publies(ANNEE)]))
    p = E.parc(ANNEE, zone)
    den = float(sum(p.get(f"capacite_{t}", 0.0) * ez0.cf[t].sum() for t in E.VRE))
    return (dem * (1 + V("marge")) - lac) / den


def parts_fer_air() -> dict[str, float]:
    """La part de chaque pays dans le stockage fer-air : sa demande nette annuelle moyenne (3 WS publiés) sur celle des
    quatre pays (répartition tranchée le 24/11/2026)."""
    st = statuts()
    dem = {z: float(np.mean([E.entrees(ANNEE, w, z, st).demande_nette.sum() for w in E.ws_publies(ANNEE)]))
           for z in ZONES_G}
    tot = sum(dem.values())
    return {z: d / tot for z, d in dem.items()}


def capacites(zone: str, var: dict | None = None) -> dict:
    """Les capacités de ``zone`` pour le parc ~100 % EnR, plus la variante ``var`` (voir :data:`VARIANTES`)."""
    p = dict(E.parc(ANNEE, zone))
    var = var or {}
    for k in list(p):  # thermique à zéro
        if k.startswith("th:") and k.endswith(":mw"):
            p[k] = 0.0
    p["capacite_nucleaire"] = 0.0  # pas de nucléaire dans le mix de base
    p["capacite_electrolyse"] = 0.0  # système électrique seul : pas de demande d'hydrogène interne
    s = facteur_echelle(zone) * var.get("vre", 1)  # variante « surdimensionnement » : le facteur d'échelle lui-même
    for t in E.VRE:  # renouvelables recalés
        if p.get(f"capacite_{t}", 0.0) > 0:
            p[f"capacite_{t}"] = p[f"capacite_{t}"] * s
    if "batterie" in var:
        p["capacite_batterie"] *= var["batterie"]
        p["capacite_batterie_gwh"] *= var["batterie"]
    if "step" in var:
        p["energie_step"] *= var["step"]
    if var.get("sans_stockage"):
        p["capacite_batterie"] = p["capacite_batterie_gwh"] = 0.0
        p["capacite_step"] = p["capacite_step_pompe"] = p["energie_step"] = 0.0
    if "h2_gw" in var:  # turbine de secours à hydrogène (combustible H₂ à valeur_h2, comme les turbines H₂ du TYNDP)
        p["th:h2_secours:mw"] = var["h2_gw"] * 1000
        p["th:h2_secours:rendement"] = V("rendement_h2_secours")
        p["th:h2_secours:co2"] = 0.0
        p["th:h2_secours:variable"] = 0.0
        p["th:h2_secours:combustible:hydrogene"] = 1.0
    if zone == "FR" and "nuc_fr_gw" in var:
        p["capacite_nucleaire"] = var["nuc_fr_gw"] * 1000
    if var.get("fer_air_gw"):  # stockage de 100 h : la part du pays (valeurs de hypotheses.yaml, vérifiées par un test)
        p["capacite_fer_air"] = var["fer_air_gw"] * 1000 * V(f"part_fer_air_{zone.lower()}")
        p["energie_fer_air"] = p["capacite_fer_air"] * V("duree_fer_air")
    return p


def ntc_levier(delta_gw: float) -> dict:
    """Les capacités d'échange du TYNDP, + ``delta_gw`` GW sur chaque frontière de la France."""
    n = E.ntc_tyndp(ANNEE)
    for k in list(n):
        if "FR" in k:
            n[k] = max(n[k] + delta_gw * 1000, 0.0)
    return n


# Les leviers lisent leurs valeurs dans hypotheses.yaml (bloc « leviers ») ; les clés sont les noms des variantes dans
# results.json et sur la page, écrits pour les valeurs du fichier (×2, ×4).
VARIANTES = {
    "base": {},
    "vre_x2": {"vre": V("vre_x")},
    "batterie_x2": {"batterie": float(H.value("batterie_x")[0])},
    "batterie_x4": {"batterie": float(H.value("batterie_x")[1])},
    "step_x4": {"step": V("step_x")},
    "h2_secours": {"h2_gw": V("h2_secours_gw_par_pays")},
    "nuc_fr": {"nuc_fr_gw": V("nuc_fr_gw")},
    "ntc_plus": {"ntc_gw": V("ntc_plus_gw")},
    "sans_stockage": {"sans_stockage": True},
    "fer_air": {"fer_air_gw": V("fer_air_gw")},
}


def dissipation_horaire() -> float:
    """L'autodécharge du fer-air (%/jour dans hypotheses.yaml) en part de l'énergie stockée perdue par heure."""
    return 1 - (1 - V("autodecharge_fer_air") / 100) ** (1 / 24)


# --------------------------------------------------------------------------- détection de la pire semaine


def residu(ws: str, var: dict | None = None) -> np.ndarray:
    """Résidu horaire agrégé sur les quatre pays (MW) : demande nette − EnR − lacs (répartis par semaine)."""
    st = statuts()
    tot = np.zeros(N)
    for z in ZONES_G:
        ez = E.entrees(ANNEE, ws, z, st)
        caps = capacites(z, var)
        enr = sum(caps.get(f"capacite_{t}", 0.0) * ez.cf[t] for t in E.VRE)
        lac = np.repeat(ez.lac_hebdo / 168, 168)[:N]  # budget hebdomadaire des lacs (MWh) réparti sur la semaine
        tot = tot + ez.demande_nette - enr - lac
    return tot


def pire_semaine(res: np.ndarray) -> tuple[int, float]:
    """``(semaine, résidu de la fenêtre)`` : la semaine de 168 h de plus fort résidu (demande − EnR − lacs)."""
    par_sem = np.add.reduceat(np.asarray(res, float), np.arange(0, N, 168))
    k = int(np.argmax(par_sem))
    return k, float(par_sem[k])


# --------------------------------------------------------------------------- résolution


def resoudre(ws: list[str], var: dict | None = None, extraits: tuple[str, ...] = ()) -> tuple[pd.DataFrame, dict, dict]:
    """Une résolution : les années météo ``ws`` (une année d'exploitation chacune), la variante ``var``.

    Renvoie (bilan par WS, infos de la résolution, extraits horaires des WS de ``extraits`` autour de leur pire
    semaine : demande, EnR, lacs, batteries, STEP, délestage, prix FR)."""
    var = var or {}
    t0 = time.perf_counter()
    caps = {z: capacites(z, var) for z in ZONES_G}
    ntc = ntc_levier(var["ntc_gw"]) if "ntc_gw" in var else None
    m = E.modele("cas_G", ANNEE, list(ws), statuts=statuts(), capacites=caps, ntc=ntc,
                 valeur_h2=V("valeur_h2"), defaillance=V("defaillance"),
                 rendement_step=V("rendement_step"), rendement_batterie=V("rendement_batterie"), hurdle=V("hurdle"),
                 achat_h2=V("valeur_h2") if "h2_gw" in var else None,
                 rendement_fer_air=V("rendement_fer_air"), dissipation_fer_air=dissipation_horaire())
    lp = solve_with_extra_constraints(m, E.hooks(m))
    sol = lp.solution
    shed = sol["operation_load_shedding_power"].sel(resource=E.ELEC)
    conv = sol["operation_conversion_power"]
    sto = sol["operation_storage_net_generation"].sel(resource=E.ELEC) \
        if "operation_storage_net_generation" in sol else None  # variante « sans stockage » : aucun stockage

    def sto_texte(tech: str, y: int) -> float:
        return 0.0 if sto is None else sum(
            float(sto.sel(area=z, year_op=y, storage_tech=tech).sum()) for z in ZONES_G)

    def fer_air(variable: str, z: str, y: int) -> float:
        """Électricité absorbée (``power_in``) ou rendue (``power_out`` × rendement : pommes compte la sortie en
        unités internes) par le fer-air de ``z`` sur l'année ``y``, MWh."""
        v = sol.get(f"operation_storage_{variable}")
        if v is None or "fer_air" not in v.storage_tech.values or z not in v.area.values:
            return 0.0
        v = v.sel(area=z, year_op=y, storage_tech="fer_air")
        e = float((v.sel(resource=E.ELEC) if "resource" in v.dims else v).sum())
        return e * V("rendement_fer_air") if variable == "power_out" else e

    def turbine(y: int) -> float:
        """Production de la turbine de secours à H₂ sur les quatre pays (MWh)."""
        if "h2_secours" not in conv.conversion_tech.values:
            return 0.0
        return sum(float(conv.sel(area=z, year_op=y, conversion_tech="h2_secours").sum()) for z in ZONES_G)
    pr = E.prix_zones(m, lp)
    fl = E.flux(m, lp)
    poids = m.meta["poids"]
    rows = []
    for y, w in m.meta["ws"].items():
        d_gwh = sum(float(shed.sel(area=z, year_op=y).sum()) for z in ZONES_G) / 1e3
        d_max_gw = max(float(shed.sel(area=z, year_op=y).max()) for z in ZONES_G) / 1e3
        par_sem = np.zeros(53)
        for z in ZONES_G:
            par_sem += np.add.reduceat(shed.sel(area=z, year_op=y).values, np.arange(0, N, 168))
        sem_pire = int(np.argmax(par_sem))
        enr_twh = sum(float(conv.sel(area=z, year_op=y, conversion_tech=t).sum())
                      for z in ZONES_G for t in E.VRE) / 1e6
        lac_twh = sum(float(conv.sel(area=z, year_op=y, conversion_tech="lac").sum()) for z in ZONES_G) / 1e6
        bat_gwh = sto_texte("batterie", y) / 1e3
        step_gwh = sto_texte("step", y) / 1e3
        imp = 0.0
        for (a, b), x in fl.items():
            if "FR" in (a, b):
                f = x[y]
                imp += float(f.sum()) if a == "FR" else -float(f.sum())  # flux de FR vers l'extérieur
        k, res_pire = pire_semaine(residu(w, var))
        rows.append({"ws": w, "poids": poids[y], "defaillance_gwh": d_gwh, "defaillance_max_gw": d_max_gw,
                     "semaine_pire": sem_pire, "semaine_pire_gwh": float(par_sem[sem_pire]) / 1e3,
                     "semaine_detectee": k, "residu_detecte_gwh": res_pire / 1e3,
                     "enr_twh": enr_twh, "lac_twh": lac_twh, "batterie_gwh": bat_gwh, "step_gwh": step_gwh,
                     "import_fr_twh": -imp / 1e6, "prix_moyen_fr": float(pr["FR"][y].mean()),
                     "prix_max_fr": float(pr["FR"][y].max()), "cout_meur": E.couts_par_annee(m, lp)[y] / 1e6,
                     "turbine_twh": turbine(y) / 1e6,
                     "fer_air_charge_twh": sum(fer_air("power_in", z, y) for z in ZONES_G) / 1e6,
                     "fer_air_decharge_twh": sum(fer_air("power_out", z, y) for z in ZONES_G) / 1e6,
                     **{f"fer_air_decharge_{z.lower()}_twh": fer_air("power_out", z, y) / 1e6 for z in ZONES_G}})
    b = pd.DataFrame(rows)
    info = {**m.solve_times, "variables": int(lp.nvars), "contraintes": int(lp.ncons), "annees": len(ws),
            "ws_moyenne_horaire": m.meta["ws_moyenne_horaire"], "total_s": time.perf_counter() - t0}
    ext = {}
    for y, w in m.meta["ws"].items():
        if w not in extraits:
            continue
        k = int(b.loc[b.ws == w, "semaine_pire"].iloc[0])
        sl = slice(k * 168, min(N, (k + 2) * 168))
        dem = sum(E.entrees(ANNEE, w, z, statuts()).demande_nette for z in ZONES_G)
        enr = sum(sum(conv.sel(area=z, year_op=y, conversion_tech=t).values for t in E.VRE) for z in ZONES_G)
        n_ext = sl.stop - sl.start
        bat_h = sum(sto.sel(area=z, year_op=y, storage_tech="batterie").values for z in ZONES_G)[sl] / 1e3 \
            if sto is not None else np.zeros(n_ext)
        step_h = sum(sto.sel(area=z, year_op=y, storage_tech="step").values for z in ZONES_G)[sl] / 1e3 \
            if sto is not None else np.zeros(n_ext)
        fa = [z for z in ZONES_G if sto is not None and "fer_air" in sto.storage_tech.values
              and float(caps[z].get("capacite_fer_air", 0)) > 0]
        fa_h = sum(sto.sel(area=z, year_op=y, storage_tech="fer_air").values for z in fa)[sl] / 1e3 \
            if fa else np.zeros(n_ext)
        ext[w] = {"semaine": k, "debut": sl.start,
                  "demande_gw": (dem[sl] / 1e3).round(1).tolist(),
                  "enr_gw": (enr[sl] / 1e3).round(1).tolist(),
                  "lac_gw": (sum(conv.sel(area=z, year_op=y, conversion_tech="lac").values for z in ZONES_G)[sl] / 1e3).round(2).tolist(),
                  "batterie_gw": bat_h.round(2).tolist(),
                  "step_gw": step_h.round(2).tolist(),
                  "fer_air_gw": np.asarray(fa_h).round(2).tolist(),
                  "defaillance_gw": (sum(shed.sel(area=z, year_op=y).values for z in ZONES_G)[sl] / 1e3).round(2).tolist(),
                  "prix_fr": np.minimum(pr["FR"][y][sl], 3000).round(0).tolist()}
    return b, info, ext


def bilan_mix() -> list[dict]:
    """Le parc ~100 % EnR par pays : facteur d'échelle, capacités, bilan énergétique de l'année centrale."""
    st, ws0, out = statuts(), ws_central(), []
    for z in ZONES_G:
        p = E.parc(ANNEE, z)
        caps = capacites(z)
        ez = E.entrees(ANNEE, ws0, z, st)
        enr = sum(caps[f"capacite_{t}"] * ez.cf[t].sum() for t in E.VRE if caps.get(f"capacite_{t}", 0) > 0)
        out.append({"zone": z, "facteur_echelle": round(facteur_echelle(z), 4),
                    "demande_twh": float(ez.demande_nette.sum() / 1e6), "enr_twh": float(enr / 1e6),
                    "lac_twh": float(ez.lac_hebdo.sum() / 1e6),
                    "pv_gw": round(caps.get("capacite_pv", 0) / 1e3, 1),
                    "pv_toiture_gw": round(caps.get("capacite_pv_toiture", 0) / 1e3, 1),
                    "eolien_terrestre_gw": round(caps.get("capacite_eolien_terrestre", 0) / 1e3, 1),
                    "eolien_mer_gw": round(caps.get("capacite_eolien_mer", 0) / 1e3, 1),
                    "batterie_gw": round(caps.get("capacite_batterie", 0) / 1e3, 1),
                    "batterie_gwh": round(caps.get("capacite_batterie_gwh", 0) / 1e3, 0),
                    "step_gw": round(caps.get("capacite_step", 0) / 1e3, 1),
                    "lac_gw": round(p.get("capacite_lac", 0) / 1e3, 1)})
    return out


if __name__ == "__main__":
    import logging

    logging.disable(logging.WARNING)
    print(pd.DataFrame(bilan_mix()).to_string(index=False))
    ws = E.ws_publies(ANNEE)
    b, info, _ = resoudre(ws)
    print(b.round(1).to_string(index=False))
    print({k: round(v, 1) if isinstance(v, float) else v for k, v in info.items()})
