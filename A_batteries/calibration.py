"""Cas A — calibration de la pente ``s`` : de combien le prix français baisse-t-il par GW de batteries qui déchargent ?

Calcul préalable (hors de la grille de 30 résolutions de la page) : on ajoute ``x`` GW de batteries de 2 h (rendement
du cas A, en plus du parc du TYNDP) dans deux modèles de la France d'une année cible, on lit le prix français avec
et sans elles, et on en tire ``s``.

- **France seule** (:mod:`pommes_cases.systeme_fr`, cas B et C) : parc TYNDP 2026 NT+ fixé, flotte de VE du TYNDP
  non pilotée, électrolyseurs à la valeur calée de l'hydrogène (60 €/MWh), voisins au prix horaire du TYNDP en
  paliers (pente calée, 0,25 €/MWh par GW échangé), défaillance à 3 000 €/MWh : les trois valeurs sont lues dans
  ``hypotheses.yaml`` (``cal_valeur_h2``, ``cal_pente_echanges``, ``cal_defaillance``). 2030, 2035, 2040, sur les 3 WS publiés de chaque année ; en 2035 aussi sur les
  30 WS du TYNDP 2026 (demande reconstruite par la régression du cas C, voisins au prix moyen des 3 WS).
- **Multi-nœuds** (:mod:`pommes_cases.europe`, cas F) : la France et ses six voisins modélisés, reste de l'Europe aux
  flux du TYNDP ; 2030, 2035, 2040 sur les 3 WS publiés. Les batteries des voisins sont celles du TYNDP.

Pour chaque point (modèle, année, WS, ``x``), avec ``Δp_t = p⁰_t − pˣ_t`` (prix sans et avec la flotte) et ``x_t``
l'injection nette de la flotte (GW, > 0 quand elle décharge) :

- ``baisse_decharge`` : baisse moyenne du prix aux heures de décharge, pondérée par la décharge (€/MWh) ;
  ``hausse_charge`` : de même aux heures de charge ;
- ``s_reg`` : la pente du modèle du cas A ajustée par moindres carrés, ``Δp_t = s · x_t`` (toutes les heures,
  heures au plafond exclues) ; ``s_decharge`` et ``s_charge`` : la même, sur les seules heures de décharge ou de charge ;
- ``s_rev`` : **l'estimateur retenu**. La pente qui, dans le modèle du cas A (la flotte face au prix ``p⁰``, marché
  de pente ``s``), rend le revenu par kW que la flotte touche dans le modèle système, ``Σ pˣ_t x_t / kW``. Le cas A ne
  se sert de ``s`` que pour ce revenu : on la cale donc sur lui. La courbe « revenu du cas A en fonction de σ » est
  calculée sur ``p⁰`` pour une grille de σ, et inversée.

``s`` est linéaire en ``x`` si ``s_rev`` ne dépend pas de ``x``.

    python A_batteries/calibration.py            # ≈ 1 h (multi-nœuds ≈ 2 min par résolution) → calibration.json
    python A_batteries/calibration.py --rapide   # France seule 2035, 3 WS, 0 / 5 / 10 GW : ≈ 2 min

Les prix et injections horaires de chaque point sont gardés dans ``calibration_cache/`` (hors git) : une relance
reprend où elle s'était arrêtée. Pour un calcul complet sur un arbre propre, vider le cache d'abord : ``calibration.json``
porte le commit, les versions et les empreintes des fichiers qui l'ont produit.
"""

from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import logging
import sys
import time
from datetime import date
from importlib.metadata import version

import numpy as np

import model as M
from pommes_cases import europe as E
from pommes_cases import systeme_fr as S
from pommes_cases.page import git_commit
from pommes_cases.price_stats import SCARCITY
from pommes_cases.results import _clean
from pommes_cases.solve import solve_with_extra_constraints
from pommes_craft import StorageTechnology

CACHE = M.ICI / "calibration_cache"
OUT = M.ICI / "calibration.json"
ANNEES = (2030, 2035, 2040)
X_GW = (0, 2, 5, 10, 15, 20)            # taille de la flotte ajoutée (GW)
X_GW_COURT = (0, 5, 10, 20)             # 2030 et 2040 en multi-nœuds, 30 WS
DUREE = 2.0                             # h, la durée du « n-ième GW » du cas A
SIGMAS = (0, 2, 5, 10, 15, 20, 30, 40, 60, 80, 120)  # €/MWh, courbe du cas A à inverser
WS_PAR_RESOLUTION_30 = 10
NOM = "batterie_cas_A"
DEFAILLANCE = float(M.H.value("cal_defaillance"))      # €/MWh
PENTE_ECHANGES = float(M.H.value("cal_pente_echanges"))  # €/MWh par GW
VALEUR_H2 = float(M.H.value("cal_valeur_h2"))          # €/MWh d'hydrogène
SOURCES = ("A_batteries/calibration.py", "A_batteries/model.py", "A_batteries/hypotheses.yaml", "pommes_cases/europe.py",
           "pommes_cases/systeme_fr.py", "pommes_cases/blocks.py", "C_thermosensibilite/model.py")


def _cas_c():
    """Le module du cas C (régression de la demande sur la température), chargé sous un autre nom que ``model``."""
    spec = importlib.util.spec_from_file_location("cas_c_model", M.REPO / "C_thermosensibilite" / "model.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = mod  # les dataclasses du module le cherchent là
    spec.loader.exec_module(mod)
    return mod


def _ajoute_flotte(model, x_gw: float, duree_h: float = DUREE) -> None:
    """La flotte du cas A (``x_gw`` GW, ``duree_h`` h, rendement du cas A) dans la zone française, à taille imposée."""
    if x_gw <= 0:
        return
    mw = x_gw * 1000
    with model.context():
        model.areas[S.ZONE].add_component(StorageTechnology(
            name=NOM, factor_in={S.ELEC: -1.0}, factor_out={S.ELEC: M.ETA_OUT}, factor_keep={S.ELEC: 0.0},
            dissipation=0.0, life_span=1000, power_capacity_investment_min=mw, power_capacity_investment_max=mw,
            energy_capacity_investment_min=mw * duree_h, energy_capacity_investment_max=mw * duree_h))


def _injection(lp, year_ops) -> dict[int, np.ndarray]:
    """Injection nette de la flotte (MW), par année d'exploitation ; zéro sans flotte."""
    sol = lp.solution
    if "storage_tech" not in sol.coords or NOM not in sol.storage_tech.values:
        return {int(y): np.zeros(S.N_HOURS) for y in year_ops}
    g = sol["operation_storage_net_generation"].sel(area=S.ZONE, resource=S.ELEC, storage_tech=NOM)
    return {int(y): np.asarray(g.sel(year_op=y).values, float) for y in year_ops}


# --------------------------------------------------------------------------- résolutions


def france_seule(annee: int, ws: list[str], x_gw: float, demandes: dict[str, np.ndarray] | None = None,
                 duree_h: float = DUREE) -> tuple[dict, dict]:
    """France seule, une année d'exploitation par WS. ``demandes`` : demande native reconstruite (30 WS, cas C) ;
    les voisins sont alors au prix moyen des 3 WS publiés. Renvoie ``({ws: (prix, injection)}, temps)``."""
    annees = {i: S.systeme(annee, w, demande=None if demandes is None else demandes[w]) for i, w in enumerate(ws, 1)}
    if demandes is None:
        prix_v = {i: S.prix_voisins(annee, w) for i, w in enumerate(ws, 1)}
    else:
        pv = S.prix_voisins_moyen(annee)
        prix_v = {i: pv for i in annees}
    ech = S.Echanges.tyndp(annee, prix_v, PENTE_ECHANGES)
    m = S.france_model(f"cas_A_cal_{annee}", annees, annee, echanges=ech, valeur_h2=VALEUR_H2,
                       defaillance=DEFAILLANCE, ve=(S.Flotte.tyndp(annee, pilotee=False), annee))
    _ajoute_flotte(m, x_gw, duree_h)
    lp = solve_with_extra_constraints(m, S.hooks(S.exchange_hook(ech), S.lake_hook(annees)))
    pr, inj = S.prix_horaires(lp), _injection(lp, annees)
    return {w: (pr[i], inj[i]) for i, w in enumerate(ws, 1)}, {**m.solve_times, "variables": int(lp.nvars)}


def multi_noeuds(annee: int, ws: list[str], x_gw: float, duree_h: float = DUREE) -> tuple[dict, dict]:
    """La France et ses six voisins modélisés (cas F), une année d'exploitation par WS."""
    m = E.modele(f"cas_A_cal_eu_{annee}", annee, ws)
    _ajoute_flotte(m, x_gw, duree_h)
    lp = solve_with_extra_constraints(m, E.hooks(m))
    pr, inj = E.prix_zones(m, lp)["FR"], _injection(lp, range(1, len(ws) + 1))
    return {w: (pr[i], inj[i]) for i, w in enumerate(ws, 1)}, {**m.solve_times, "variables": int(lp.nvars)}


def _point(famille: str, annee: int, ws: list[str], x_gw: float, duree_h: float = DUREE, demandes=None) -> dict:
    """Une résolution, lue dans le cache si elle y est. Renvoie ``{ws: (prix, injection)}``."""
    CACHE.mkdir(exist_ok=True)
    duree_h = DUREE if x_gw == 0 else duree_h  # sans flotte, la durée n'importe pas
    cle = f"{famille}_{annee}_{'-'.join(ws) if len(ws) <= 3 else ws[0] + '+' + str(len(ws))}_{x_gw:g}gw_{duree_h:g}h"
    f = CACHE / f"{cle}.npz"
    if f.exists():
        DU_CACHE.append(cle)
        z = np.load(f)
        return {w: (z[f"p_{w}"], z[f"x_{w}"]) for w in ws}
    t0 = time.perf_counter()
    if famille == "multi":
        res, t = multi_noeuds(annee, ws, x_gw, duree_h)
    else:
        res, t = france_seule(annee, ws, x_gw, demandes, duree_h)
    np.savez_compressed(f, **{f"p_{w}": p for w, (p, _) in res.items()}, **{f"x_{w}": x for w, (_, x) in res.items()})
    TEMPS.append({"id": cle, **t})
    print(f"{cle} : {t['resolution_s']:.0f} s de résolution ({time.perf_counter() - t0:.0f} s en tout)", flush=True)
    return res


TEMPS: list[dict] = []
DU_CACHE: list[str] = []  # résolutions reprises du cache (0 pour un calcul complet)


# --------------------------------------------------------------------------- mesures


def courbe_cas_a(p0: dict[str, np.ndarray], duree_h: float = DUREE) -> dict[str, np.ndarray]:
    """Revenu par kW du cas A (flotte face à ``p0``, marché de pente finie) pour chaque σ de ``SIGMAS``."""
    out = {w: np.zeros(len(SIGMAS)) for w in p0}
    for k, sg in enumerate(SIGMAS):
        df, _ = M.arbitrage(dict(p0), durees=(duree_h,), puissance_gw=10.0, sigma=float(sg))
        for r in df.itertuples():
            out[r.serie][k] = r.revenu
    return out


def mesures(p0: np.ndarray, px: np.ndarray, x_mw: np.ndarray, x_gw: float, courbe: np.ndarray,
            duree_h: float = DUREE) -> dict:
    """Baisse et hausse du prix, pentes et revenu d'un point (voir le docstring du module)."""
    x = x_mw / 1000  # GW
    dp = p0 - px
    ok = (p0 < SCARCITY) & (px < SCARCITY)  # les heures au plafond (défaillance) écrasent l'ajustement
    d, c = np.clip(x, 0, None), np.clip(-x, 0, None)
    kw = x_gw * 1e6
    rev = float((px * x_mw).sum() / kw)  # €/kW/an : Σ p·x (MWh) / kW
    # σ tel que le revenu du cas A (décroissant en σ) égale le revenu dans le système ; s = σ / x
    sig = np.asarray(SIGMAS, float)
    if rev >= courbe[0]:
        s_rev = 0.0
    elif rev <= courbe[-1]:
        s_rev = None  # au-delà de la grille de σ
    else:
        s_rev = float(np.interp(-rev, -courbe, sig)) / x_gw
    pente = lambda a, b: float((a * b)[ok].sum() / (b * b)[ok].sum()) if (b * b)[ok].sum() > 0 else None  # noqa: E731
    return {
        "revenu_systeme": rev, "revenu_preneur_p0": float(courbe[0]),
        "revenu_dispatch_p0": float((p0 * x_mw).sum() / kw),
        "baisse_decharge": float((dp * d).sum() / d.sum()), "hausse_charge": float((-dp * c).sum() / c.sum()),
        "decharge_moy_gw": float(d[d > 0.01].mean()), "charge_moy_gw": float(c[c > 0.01].mean()),
        "s_reg": pente(dp, x), "s_decharge": pente(dp, d), "s_charge": pente(-dp, c), "s_rev": s_rev,
        "prix_moyen_0": float(p0.mean()), "prix_moyen_x": float(px.mean()),
        "ecart_jour_0": float(np.mean(np.ptp(p0.reshape(365, 24), axis=1))),
        "ecart_jour_x": float(np.mean(np.ptp(px.reshape(365, 24), axis=1))),
        "h_plafond_0": int((p0 >= SCARCITY).sum()), "h_plafond_x": int((px >= SCARCITY).sum()),
        "cycles": float(d.sum() / (x_gw * duree_h * M.ETA_OUT)) if x_gw else None,
    }


def famille(nom: str, annee: int, ws: list[str], xs, demandes=None, duree_h: float = DUREE,
            par_resolution: int = 3) -> list[dict]:
    """Toutes les tailles ``xs`` d'une famille (modèle, année), WS par paquets de ``par_resolution``."""
    paquets = [ws[i:i + par_resolution] for i in range(0, len(ws), par_resolution)]
    base = {}
    for pq in paquets:
        base |= _point(nom, annee, pq, 0, duree_h, demandes)
    courbes = courbe_cas_a({w: p for w, (p, _) in base.items()}, duree_h)
    rows = []
    for x_gw in xs:
        if x_gw == 0:
            continue
        res = {}
        for pq in paquets:
            res |= _point(nom, annee, pq, x_gw, duree_h, demandes)
        for w in ws:
            rows.append({"modele": nom, "annee": annee, "ws": w, "x_gw": x_gw, "duree_h": duree_h,
                         **mesures(base[w][0], res[w][0], res[w][1], x_gw, courbes[w], duree_h)})
        r = [q for q in rows if q["x_gw"] == x_gw]
        sr = [q["s_rev"] for q in r if q["s_rev"] is not None]
        print(f"  {nom} {annee} {x_gw:g} GW {duree_h:g} h : s_rev {np.mean(sr):.2f} ({min(sr):.2f}-{max(sr):.2f}), "
              f"s_reg {np.mean([q['s_reg'] for q in r]):.2f}, baisse à la décharge "
              f"{np.mean([q['baisse_decharge'] for q in r]):.1f} €/MWh", flush=True)
    return rows


# --------------------------------------------------------------------------- synthèse


def synthese(rows: list[dict]) -> dict:
    """La valeur retenue et sa fourchette : ``s_rev`` médian par modèle et année (3 WS publiés, 2 h, 2 à 20 GW)."""
    sel = [r for r in rows if r["duree_h"] == DUREE and r["s_rev"] is not None]
    par = {}
    for r in sel:
        par.setdefault((r["modele"], r["annee"], r["ws"] if r["modele"] != "france_30ws" else "30ws"), []).append(r)
    groupes = {}
    for r in sel:
        groupes.setdefault(f"{r['modele']}|{r['annee']}", []).append(r["s_rev"])
    resume = {k: {"mediane": float(np.median(v)), "min": float(min(v)), "max": float(max(v)), "n": len(v)}
              for k, v in sorted(groupes.items())}
    lin = {}
    for r in sel:
        lin.setdefault(f"{r['modele']}|{r['annee']}", {}).setdefault(r["x_gw"], []).append(r["s_rev"])
    linearite = {k: {f"{x:g}": float(np.mean(v)) for x, v in sorted(d.items())} for k, d in lin.items()}
    return {"par_modele_annee": resume, "s_rev_selon_x": linearite}


def main(rapide: bool = False) -> None:
    logging.disable(logging.WARNING)
    t0 = time.perf_counter()
    rows = []
    if rapide:
        rows += famille("france", 2035, S.ws_publies(2035), (0, 5, 10))
    else:
        for a in ANNEES:
            rows += famille("france", a, S.ws_publies(a), X_GW)
        C = _cas_c()
        dec = C.decomposition()
        ws30 = C.tous_les_ws()
        demandes = {w: C.demande(dec, C.temperature(2035, w)) for w in ws30}
        rows += famille("france_30ws", 2035, ws30, X_GW_COURT, demandes, par_resolution=WS_PAR_RESOLUTION_30)
        rows += famille("france", 2035, S.ws_publies(2035), (10,), duree_h=4.0)
        rows += famille("multi", 2035, E.ws_publies(2035), X_GW)
        rows += famille("multi", 2035, E.ws_publies(2035), (10,), duree_h=4.0)
        for a in (2030, 2040):
            rows += famille("multi", a, E.ws_publies(a), X_GW_COURT)
    out = M.ICI / ("calibration_rapide.json" if rapide else "calibration.json")
    doc = {"meta": {"date": date.today().isoformat(), "commit": git_commit(M.ICI), "rapide": rapide,
                    "duree_h": DUREE, "rendement": M.ETA_OUT, "sigmas": list(SIGMAS), "plafond": SCARCITY,
                    "pente_echanges": PENTE_ECHANGES, "valeur_h2": VALEUR_H2, "defaillance": DEFAILLANCE,
                    "versions": {k: version(k) for k in ("pommes", "pommes_craft", "linopy", "highspy")},
                    "empreintes": {f: hashlib.sha256((M.REPO / f).read_bytes()).hexdigest()[:12] for f in SOURCES},
                    "resolutions_lues_dans_le_cache": len(DU_CACHE),
                    "temps_s": round(time.perf_counter() - t0), "resolutions": TEMPS},
           "synthese": synthese(rows), "points": rows}
    out.write_text(json.dumps(_clean(doc), ensure_ascii=False, indent=0, allow_nan=False), encoding="utf-8")
    print(f"{out.name} : {len(rows)} points, {time.perf_counter() - t0:.0f} s")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--rapide", action="store_true", help="France seule 2035, 3 WS, 0 / 5 / 10 GW")
    sys.exit(main(ap.parse_args().rapide))
