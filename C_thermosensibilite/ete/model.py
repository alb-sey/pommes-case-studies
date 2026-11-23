"""Variante d'été du cas C — un été comme 2026 dans la France de 2035. Le modèle.

Le dispatch du cas C (France 2035, parc du TYNDP 2026 NT+ fixé, 30 années météo, :mod:`C_thermosensibilite.model`),
avec quatre ajouts pour l'été :

- **le nucléaire bridé par la chaleur** (:func:`bridage`) : la disponibilité de chaque heure est l'enveloppe
  hebdomadaire du cas C multipliée par ``1 − u(Tp)``, où ``Tp`` est un proxy de la température des fleuves (la
  température de l'air lissée sur 7 jours, :func:`proxy_fleuve`) et ``u`` monte linéairement de 0 (à ``t0``) à
  ``u_max`` (à ``t1``). ``u_max`` vient de l'été 2026 de RTE (29 % de la capacité disponible, méduses retirées) ;
  ``t1`` et ``t0`` sont calés sur l'été construit (:func:`calage`). Une seule courbe pour tout le parc ;
- **la climatisation qui se développe** : la part de la demande au-dessus de 20 °C (régression du cas C) × ``clim`` ;
- **un été comme 2026** (:func:`temperature`, ``ws="ETE2026"``) : l'été le plus chaud des 30 (WS045) réchauffé pour
  que sa moyenne de juin à août atteigne celle d'un été 2026 (:data:`SEUIL_2026`) ; PV et éolien de WS045 inchangés ;
- **la sécheresse** : l'hydraulique de juin à août (lacs, fil de l'eau) × ``secheresse``.

:func:`frequence` compte, sans résolution, les étés des 30 années météo aussi chauds que 2003 ou 2026 dans les
fenêtres 2030, 2035 et 2040. :func:`resoudre_ete` résout plusieurs (année météo, scénario) dans une résolution.
"""

from __future__ import annotations

import importlib.util
import sys
import time
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd

ICI = Path(__file__).resolve().parent
CAS_C = ICI.parent
REPO = CAS_C.parent
sys.path.insert(0, str(REPO))
from pommes_cases.hypotheses import load_hypotheses  # noqa: E402
from pommes_cases.meteo import load_meteo, meteos  # noqa: E402
from pommes_cases.solve import solve_with_extra_constraints  # noqa: E402


def _cas_c():
    """Le ``model.py`` du cas C, chargé sous un nom propre (la variante a aussi son ``model.py``)."""
    nom = "model_C_thermosensibilite"
    if nom not in sys.modules:
        spec = importlib.util.spec_from_file_location(nom, CAS_C / "model.py")
        mod = importlib.util.module_from_spec(spec)
        sys.modules[nom] = mod
        spec.loader.exec_module(mod)
    return sys.modules[nom]


C = _cas_c()
S = C.S
H = load_hypotheses(ICI / "hypotheses.yaml")
V = lambda k: float(H.value(k))  # noqa: E731
ANNEE, N = C.ANNEE, C.N
ETE = slice(151 * 24, 243 * 24)          # 1er juin - 31 août d'une année de 365 jours
CONSTRUIT = "ETE2026"                    # l'été construit : WS045 réchauffé
SEUIL_2003 = V("era5_jja_2003")
SEUIL_2026 = V("era5_jja_ref") + V("itn_2026")


# --------------------------------------------------------------------------- météo de l'été


def indice_ete(t: np.ndarray) -> float:
    """Température moyenne de juin à août (°C, pondérée par la population)."""
    return float(np.asarray(t, float)[ETE].mean())


def rechauffe(t: np.ndarray, cible: float, rampe_h: int | None = None) -> np.ndarray:
    """``t`` dont la moyenne de juin à août est portée à ``cible`` : décalage uniforme sur l'été, raccordé en
    demi-cosinus sur ``rampe_h`` heures avant et après (la moyenne de juin à août est décalée exactement)."""
    t = np.asarray(t, float)
    rampe_h = int(V("rampe_jours") * 24) if rampe_h is None else rampe_h
    w = np.zeros(len(t))
    w[ETE] = 1.0
    r = 0.5 - 0.5 * np.cos(np.linspace(0, np.pi, rampe_h))
    w[ETE.start - rampe_h:ETE.start] = r
    w[ETE.stop:ETE.stop + rampe_h] = r[::-1]
    return t + (cible - indice_ete(t)) * w


def ws_meteo(ws: str) -> str:
    """L'année météo dont on lit PV, éolien et température : celle de l'été construit, ou ``ws``."""
    return H.value("ws_construit") if ws == CONSTRUIT else ws


def temperature(ws: str, annee: int = ANNEE) -> np.ndarray:
    t = C.temperature(annee, ws_meteo(ws))
    return rechauffe(t, SEUIL_2026) if ws == CONSTRUIT else t


def frequence(fenetres=None) -> list[dict]:
    """Pour chaque fenêtre climatique : les 30 étés (moyenne de juin à août), combien atteignent 2003 et 2026."""
    out = []
    for a in fenetres or [int(x) for x in H.value("fenetres")]:
        ws = meteos("FR", a)
        v = {w: indice_ete(load_meteo("FR", a, w)["temperature"].to_numpy()) for w in ws}
        out.append({"fenetre": a, "n": len(v), "moyenne": float(np.mean(list(v.values()))),
                    "max": max(v.values()), "n_2003": sum(x >= SEUIL_2003 for x in v.values()),
                    "n_2026": sum(x >= SEUIL_2026 for x in v.values()),
                    "ws_2003": sorted(w for w, x in v.items() if x >= SEUIL_2003), "etes": v})
    return out


# --------------------------------------------------------------------------- nucléaire bridé


def proxy_fleuve(t: np.ndarray, tau: float | None = None) -> np.ndarray:
    """Proxy de la température des fleuves (°C) : la température de l'air lissée sur ``tau`` heures."""
    return C.lisse(np.asarray(t, float), V("tau_fleuve") if tau is None else tau)


@dataclass(frozen=True)
class Courbe:
    """Bridage du nucléaire : ``u = u_max · clip((Tp − t0) / (t1 − t0), 0, 1)``."""

    t0: float
    t1: float
    u_max: float
    tau: float

    @classmethod
    def du_cas(cls):
        return cls(V("t0"), V("t1"), V("u_max"), V("tau_fleuve"))

    def u(self, t: np.ndarray) -> np.ndarray:
        """Part de la capacité disponible perdue, heure par heure, pour la température de l'air ``t``."""
        tp = proxy_fleuve(t, self.tau)
        return self.u_max * np.clip((tp - self.t0) / (self.t1 - self.t0), 0, 1)


def bridage(t: np.ndarray, courbe: Courbe | None = None) -> np.ndarray:
    """Disponibilité du nucléaire (part de la capacité, 8 760 h) : enveloppe du cas C × (1 − u)."""
    return S.communs(ANNEE)["nucleaire_dispo"] * (1 - (courbe or Courbe.du_cas()).u(t))


def perte_nucleaire(t: np.ndarray, courbe: Courbe | None = None) -> tuple[float, float]:
    """(TWh, GW au plus) : le potentiel nucléaire perdu (enveloppe × capacité, pas la production)."""
    cap = S.parc(ANNEE)["capacite_nucleaire"]
    p = cap * (S.communs(ANNEE)["nucleaire_dispo"] - bridage(t, courbe))
    return float(p.sum() / 1e6), float(p.max() / 1e3)


def calage(tau: float | None = None, cible_twh: float | None = None) -> Courbe:
    """``t1`` = le proxy le plus chaud de l'été construit (la pointe de 2026 y est atteinte) ; ``t0`` tel que l'été
    construit perde ``cible_twh`` (dichotomie, au centième de degré)."""
    tau = V("tau_fleuve") if tau is None else tau
    cible = V("perte_cible") if cible_twh is None else cible_twh
    t = temperature(CONSTRUIT)
    t1 = float(proxy_fleuve(t, tau).max())
    lo, hi = t1 - 15, t1 - 0.01
    for _ in range(60):
        mid = (lo + hi) / 2
        if perte_nucleaire(t, Courbe(mid, t1, V("u_max"), tau))[0] > cible:
            lo = mid
        else:
            hi = mid
    return Courbe(round((lo + hi) / 2, 2), round(t1, 2), V("u_max"), tau)


# --------------------------------------------------------------------------- scénarios et années


@dataclass(frozen=True)
class Scenario:
    nom: str
    bridage: bool = False
    clim: float = 1.0
    secheresse: bool = False


SCENARIOS = {
    "reference": Scenario("reference"),
    "bride": Scenario("bride", bridage=True),
    "bride_clim15": Scenario("bride_clim15", bridage=True, clim=1.5),
    "bride_clim2": Scenario("bride_clim2", bridage=True, clim=2.0),
    "pire": Scenario("pire", bridage=True, clim=2.0, secheresse=True),
}


def _fil_eau() -> np.ndarray:
    h = S.horaire(ANNEE)
    return h.groupby("hour")["fil_eau"].mean().to_numpy(float)


def annee(ws: str, sc: Scenario, dec, courbe: Courbe | None = None) -> S.Annee:
    """Les entrées d'une année d'exploitation : année météo ``ws`` (ou l'été construit) sous le scénario ``sc``."""
    t = temperature(ws)
    d = C.demande(dec, t) + (sc.clim - 1) * dec.clim(t) + S.ve_tyndp(ANNEE)
    an = S.systeme(ANNEE, ws_meteo(ws), demande=d)
    an.temperature = t
    if sc.bridage:
        an.nucleaire_dispo = bridage(t, courbe)
    if sc.secheresse:
        f = V("secheresse")
        semaines = np.unique(np.arange(N)[ETE] // 168)
        an.lac_hebdo = an.lac_hebdo.copy()
        an.lac_hebdo[semaines] *= f
        h = np.isin(np.arange(N) // 168, semaines)
        an.fixe = an.fixe - (1 - f) * _fil_eau() * h
    an.infos.update({"ws": ws, "scenario": sc.nom, "clim": sc.clim, "bridage": sc.bridage,
                     "secheresse": sc.secheresse})
    return an


# --------------------------------------------------------------------------- résolution


def cout_batterie() -> float:
    """Coût annuel d'un MW de batterie de 4 h (k€/MW/an), TYNDP 2024 : annuité + coût fixe."""
    t = C.V("tac_taux")
    return (t / (1 - (1 + t) ** -30) * 716.48 + 17.912)


def cout_pv() -> float:
    """Coût annuel d'un MW de PV au sol (k€/MW/an), TYNDP 2024 via pommes-tyndp : annuité + coût fixe."""
    t = C.V("tac_taux")
    return t / (1 - (1 + t) ** -40) * 376.2 + 9.405


def investissement(nom: str) -> dict:
    """``capacites`` de :func:`pommes_cases.systeme_fr.france_model` pour une variante d'investissement."""
    p = S.parc(ANNEE)
    if nom == "aucun" or nom == "tac":
        return {}
    if nom.startswith("batteries_"):
        mw = float(nom.split("_")[1]) * 1000
        return {"capacite_batterie": p["capacite_batterie"] + mw,
                "capacite_batterie_gwh": p["capacite_batterie_gwh"] + mw * V("batteries_duree")}  # MWh
    if nom.startswith("pv_"):
        return {"capacite_pv": p["capacite_pv"] + float(nom.split("_")[1]) * 1000}
    raise KeyError(nom)


def resoudre_ete(cas: list[tuple[str, str]], voisins: str = "moyens", dec=None, invest: str = "aucun",
                 courbe: Courbe | None = None, extraits: tuple[tuple[str, str], ...] = ()
                 ) -> tuple[pd.DataFrame, dict, dict]:
    """Les (année météo, scénario) de ``cas``, une année d'exploitation chacun, dans une résolution.

    ``invest`` : ``"aucun"``, ``"batteries_5"``, ``"batteries_10"``, ``"pv_20"`` (GW ajoutés) ou ``"tac"`` (une TAC à
    investir à la place du délestage, :func:`pommes_cases.systeme_fr.tac_hook`). Renvoie (bilan par année, temps et
    taille, extraits horaires : la quinzaine autour du proxy le plus chaud des ``extraits``).
    """
    dec = dec or C.decomposition()
    annees = {i: annee(ws, SCENARIOS[sc], dec, courbe) for i, (ws, sc) in enumerate(cas, start=1)}
    ech = C.echanges(voisins)
    if voisins != "isolee":
        pv = S.prix_voisins_moyen(ANNEE)
        ech = S.Echanges(prix={y: pv for y in annees}, pente=ech.pente, ntc_import_gw=ech.ntc_import_gw,
                         ntc_export_gw=ech.ntc_export_gw)
    t0 = time.perf_counter()
    m = S.france_model("cas_C_ete", annees, ANNEE, echanges=ech, valeur_h2=C.V("valeur_h2"),
                       defaillance=C.V("defaillance"), capacites=investissement(invest))
    crochet = S.tac_hook(C.cout_tac() * 1000, C.cout_variable_tac(), C.V("defaillance")) if invest == "tac" \
        else S.peak_hook(C.V("epsilon_pointe"))
    lp = solve_with_extra_constraints(m, S.hooks(S.exchange_hook(ech), S.lake_hook(annees), crochet))
    b = S.bilan(m, lp).drop(columns=["annee", "meteo"])
    prix = S.prix_horaires(lp)
    sol = lp.solution
    cap = m.meta["parc"]["capacite_nucleaire"]
    env = S.communs(ANNEE)["nucleaire_dispo"]
    rows, ext = [], {}
    for y, an in annees.items():
        conv = sol["operation_conversion_power"].sel(area=S.ZONE, year_op=y)
        g = {t: conv.sel(conversion_tech=t).values for t in conv.conversion_tech.values}
        sto = sol["operation_storage_net_generation"].sel(area=S.ZONE, resource=S.ELEC, year_op=y)
        st = {t: sto.sel(storage_tech=t).values for t in sto.storage_tech.values}
        imp = sol["operation_net_import_import"].sel(area=S.ZONE, resource=S.ELEC, year_op=y).values
        exp = sol["operation_net_import_export"].sel(area=S.ZONE, resource=S.ELEC, year_op=y).values
        ens = sol["operation_load_shedding_power"].sel(area=S.ZONE, resource=S.ELEC, year_op=y).values
        spill = sol["operation_spillage_power"].sel(area=S.ZONE, resource=S.ELEC, year_op=y).values
        gaz = sum(g[t] for t in ("ccgt", "ocgt", "fioul") if t in g)
        e = ETE
        perdu = cap * (env - an.nucleaire_dispo)
        p = prix[y]
        jours = an.temperature.reshape(-1, 24).mean(1)
        chauds = np.argsort(jours[151:243])[-10:] + 151              # les 10 jours les plus chauds de l'été
        hc = np.concatenate([np.arange(j * 24, j * 24 + 24) for j in chauds])
        r = {"ete_t": indice_ete(an.temperature), "proxy_max": float(proxy_fleuve(an.temperature).max()),
             "nucleaire_perdu_twh": float(perdu.sum() / 1e6), "nucleaire_perdu_max_gw": float(perdu.max() / 1e3),
             "demande_ete_twh": float(an.demande[e].sum() / 1e6), "pointe_ete_gw": float(an.demande[e].max() / 1e3),
             "nucleaire_ete_twh": float(g["nucleaire"][e].sum() / 1e6), "gaz_ete_twh": float(gaz[e].sum() / 1e6),
             "import_ete_twh": float(imp[e].sum() / 1e6), "export_ete_twh": float(exp[e].sum() / 1e6),
             "electrolyse_ete_twh": float(np.abs(g.get("electrolyse", np.zeros(N)))[e].sum() / 1e6),
             "effacement_ete_gwh": float(g.get("effacement", np.zeros(N))[e].sum() / 1e3),
             "lac_ete_twh": float(g["lac"][e].sum() / 1e6),
             "stockage_ete_twh": float(sum(v[e] for v in st.values()).sum() / 1e6) if st else 0.0,
             "ecretement_ete_twh": float(spill[e].sum() / 1e6), "defaillance_ete_gwh": float(ens[e].sum() / 1e3),
             "fixe_ete_twh": float(an.fixe[e].sum() / 1e6),
             "prix_ete": float(p[e].mean()), "prix_jours_chauds": float(p[hc].mean()),
             "prix_max_ete": float(min(p[e].max(), C.V("defaillance"))),
             "gaz_max_ete_gw": float(gaz[e].max() / 1e3),
             "prix_ete_heure": [float(x) for x in p[e].reshape(-1, 24).mean(0)],
             "gaz_ete_heure": [float(x) / 1e3 for x in gaz[e].reshape(-1, 24).mean(0)],
             "invest": invest, "voisins": voisins}
        if invest == "tac":
            r["tac_gw"] = float(sol["tac_capacite"].sel(year_op=y)) / 1e3
            r["tac_twh"] = float(sol["tac_production"].sel(year_op=y).sum()) / 1e6
        rows.append(r)
        if (an.infos["ws"], an.infos["scenario"]) in extraits:
            k = int(np.argmax(proxy_fleuve(an.temperature)))
            sl = slice(max(0, k - 240), min(N, k + 96))
            ext[f"{an.infos['ws']}|{an.infos['scenario']}|{invest}|{voisins}"] = {
                "debut": sl.start, "temperature": an.temperature[sl].round(1).tolist(),
                "demande": ((an.demande - an.fixe)[sl] / 1e3).round(2).tolist(),
                "nucleaire": (g["nucleaire"][sl] / 1e3).round(2).tolist(),
                "nucleaire_dispo": (cap * an.nucleaire_dispo[sl] / 1e3).round(2).tolist(),
                "solaire": (sum(g[t] for t in ("pv", "pv_toiture") if t in g)[sl] / 1e3).round(2).tolist(),
                "eolien": (sum(g[t] for t in ("eolien_terrestre", "eolien_mer") if t in g)[sl] / 1e3).round(2).tolist(),
                "gaz": (gaz[sl] / 1e3).round(2).tolist(), "lac": (g["lac"][sl] / 1e3).round(2).tolist(),
                "stockage": (sum(v[sl] for v in st.values()) / 1e3).round(2).tolist() if st else [0.0] * (sl.stop - sl.start),
                "import": (imp[sl] / 1e3).round(2).tolist(), "export": (exp[sl] / 1e3).round(2).tolist(),
                "electrolyse": (np.abs(g.get("electrolyse", np.zeros(N)))[sl] / 1e3).round(2).tolist(),
                "defaillance": (ens[sl] / 1e3).round(2).tolist(), "prix": np.minimum(p[sl], 3000).round(1).tolist()}
    b = pd.concat([b.reset_index(drop=True), pd.DataFrame(rows)], axis=1)
    info = {**m.solve_times, "variables": int(lp.nvars), "contraintes": int(lp.ncons), "annees": len(annees),
            "total_s": time.perf_counter() - t0}
    return b, info, ext


if __name__ == "__main__":  # la fréquence, le calage, et un point : l'été construit, référence contre le pire
    import logging

    logging.disable(logging.WARNING)
    for f in frequence():
        print(f"fenêtre {f['fenetre']} : moyenne {f['moyenne']:.2f} °C, été ≥ 2003 : {f['n_2003']}/{f['n']}, "
              f"≥ 2026 : {f['n_2026']}/{f['n']}")
    c = calage()
    print(f"calage : t0 = {c.t0} °C, t1 = {c.t1} °C (hypotheses.yaml : {V('t0')}, {V('t1')})")
    b, info, _ = resoudre_ete([(CONSTRUIT, "reference"), (CONSTRUIT, "pire")])
    print(b[["ws", "scenario", "nucleaire_perdu_twh", "nucleaire_perdu_max_gw", "cout_systeme_meur", "export_ete_twh",
             "gaz_ete_twh", "defaillance_gwh", "prix_jours_chauds"]].round(1).to_string(index=False))
    print({k: round(v, 1) if isinstance(v, float) else v for k, v in info.items()})
