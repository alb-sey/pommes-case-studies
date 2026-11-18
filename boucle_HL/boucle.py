"""Boucle H ↔ L — premier aller-retour entre les cas H et L (point de départ des mini-projets).

**Aller (H → L).** Pour chaque prix du CO₂ testé (`co2_points`), on lit dans ``H_industrie_co2/results.json`` la demande
d'électricité de l'industrie française à l'année de la boucle (séries ``elec_<secteur>``, MWh, somme sur les secteurs).
Le supplément ajouté à la France de base du cas L est cette somme **moins celle de la variante à CO₂ nul** (convention
`convention_supplement` de ``hypotheses.yaml``) : la demande native du TYNDP 2026 NT+ de L contient déjà la consommation
de base de l'industrie, et ses 8 GW d'électrolyseurs y restent — on n'ajoute que l'écart, pour ne rien compter deux fois.
Le supplément en TWh est passé au cas L en GW moyens (÷ 8,76) : ``Ml.france(config, gw)``, en ruban et en flexible.

**Retour (L → H).** Les trois tarifs de H (tous les heures, 50 % et 25 % d'heures les moins chères) ont chacun leur
équivalent sur la courbe des prix horaires français de L (configuration `config_retour`, moyenne des trois années
météo) : ``tarif_moyen``, ``tarif_50``, ``tarif_25``, calculés comme ``tarifs_jeu`` de H. Chaque tarif de H reçoit
**son propre écart**, celui que la demande ajoutée provoque dans L (convention `convention_retour`) :
``delta_r = tarif_r de L (GW ajoutés) − tarif_r de L (0 GW)``. Le réseau reste compté par H ; à CO₂ nul (0 GW ajouté)
l'écart est nul par construction. H refait alors son choix de procédés
(``Mh.resoudre([Variante(co2=…, delta_elec={tarif: écart})])``) et on relit sa demande d'électricité, ses émissions et
ses familles de procédés à l'année de la boucle.

Trois itérations (`iterations`) disent si la boucle converge (table ``convergence`` : ce qui bouge encore d'une
itération à la suivante). Les résultats vont dans ``results.json`` (tables ``aller``, ``retour``, ``convergence``),
relues par les pages et les notebooks des deux cas.

    python boucle_HL/boucle.py                   # 3 itérations, CO₂ 0/100/200, 3 configurations → results.json
    python boucle_HL/boucle.py --iterations 5    # plus d'itérations
    python boucle_HL/boucle.py --rapide          # 1 itération, CO₂ 100, rigide + électrolyse annuelle : ≈ 1 min
"""

from __future__ import annotations

import argparse
import hashlib
import importlib.util
import logging
import sys
import time
from importlib.metadata import version

import numpy as np
from pathlib import Path

ICI = Path(__file__).resolve().parent
REPO = ICI.parent
sys.path.insert(0, str(REPO))
from pommes_cases.hypotheses import load_hypotheses  # noqa: E402
from pommes_cases.results import read_results, write_results  # noqa: E402

H = load_hypotheses(ICI / "hypotheses.yaml")
V = lambda k: H.value(k)  # noqa: E731

JEU = V("jeu")
ANNEE = int(V("annee"))
POINTS = sorted({0.0} | {float(x) for x in V("co2_points")})
CONFIGS = list(V("configs"))
CONFIG_RETOUR = V("config_retour")
N_IT = int(V("iterations"))
KWH_GW = float(V("kwh_par_gw_an"))  # TWh/an par GW moyen
# chaque tarif de H (model.TARIFS) et son équivalent calculé sur les prix horaires de L
EQUIVALENTS = {"electricity": "tarif_moyen", "electricity_50%_LF": "tarif_50", "electricity_25%_LF": "tarif_25"}

_MH = _ML = None


def _modele(dossier: str):
    """Le ``model.py`` d'un cas, chargé sous un nom propre (chaque cas a le sien)."""
    spec = importlib.util.spec_from_file_location(f"boucle_{dossier}", REPO / dossier / "model.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)
    return mod


def Mh():
    global _MH
    if _MH is None:
        _MH = _modele("H_industrie_co2")
    return _MH


def Ml():
    global _ML
    if _ML is None:
        _ML = _modele("L_industrie_flexible")
    return _ML


# --------------------------------------------------------------------------- lecture des résultats du cas H


def elec_resultats(v: dict, i: int) -> dict[str, float]:
    """``{elec_<secteur>: MWh}`` d'une variante de ``results.json`` du cas H, à l'année d'indice ``i``."""
    return {k: float(vec[i]) for k, vec in v["series"].items() if k.startswith("elec_")}


def elec_depuis_tables(tables: dict, etiquette: str, annee: int) -> dict[str, float]:
    """Idem depuis les tables d'une résolution du cas H, comme ``grid.compacter`` (routes ``conso_*``)."""
    nom = tables["variantes"].set_index("zone").etiquette
    z = nom[nom == etiquette].index[0]
    ro = tables["routes"]
    ro = ro[(ro.zone == z) & (ro.annee == annee) & ro.produit.str.startswith("conso_")]
    out: dict[str, float] = {}
    for r in ro.itertuples():
        g = ("h2_" if r.produit == "conso_hydrogen" else "elec_") + Mh().secteur(r.techno)
        out[g] = out.get(g, 0.0) + float(r.valeur)
    return out


def emissions_depuis_tables(tables: dict, etiquette: str, annee: int) -> float:
    nom = tables["variantes"].set_index("zone").etiquette
    z = nom[nom == etiquette].index[0]
    s = tables["series"]
    s = s[(s.zone == z) & (s.annee == annee) & (s.grandeur == "emissions_t")]
    return float(s.valeur.sum())


def familles_depuis_tables(tables: dict, etiquette: str, annee: int, produit: str) -> dict[str, float]:
    """Parts de chaque famille de procédés dans la production de ``produit`` (t/an)."""
    nom = tables["variantes"].set_index("zone").etiquette
    z = nom[nom == etiquette].index[0]
    ro = tables["routes"]
    ro = ro[(ro.zone == z) & (ro.annee == annee) & (ro.produit == produit)]
    g = ro.groupby("famille").valeur.sum()
    tot = float(g.sum())
    return {k: float(x) / tot for k, x in g.items()} if tot > 0 else {}


def familles_resultats(v: dict, i: int, produit: str) -> dict[str, float]:
    """Idem depuis une variante de ``results.json`` du cas H (``routes[produit]`` : {route: {f, v}})."""
    ro = v["routes"].get(produit, {})
    g: dict[str, float] = {}
    for r in ro.values():
        g[r["f"]] = g.get(r["f"], 0.0) + float(r["v"][i])
    tot = sum(g.values())
    return {k: x / tot for k, x in g.items()} if tot > 0 else {}


def elec_totale(elec: dict[str, float]) -> float:
    return sum(elec.values())


def supplement_gw(elec_co2: dict[str, float], elec_ref: dict[str, float]) -> float:
    """GW moyens à ajouter au cas L : (élec au CO₂ testé − élec au CO₂ nul) en TWh ÷ 8,76, borné à zéro."""
    return max(0.0, (elec_totale(elec_co2) - elec_totale(elec_ref)) / 1e6 / KWH_GW)


def tarifs_equivalents(prix: np.ndarray) -> dict[str, float]:
    """Les équivalents des trois tarifs de H sur une année de prix horaires : moyenne de toutes les heures, des 50 % et
    des 25 % d'heures les moins chères (comme ``tarifs_jeu`` du cas H)."""
    p = np.sort(np.asarray(prix, float))
    n = len(p)
    return {"tarif_moyen": float(p.mean()), "tarif_50": float(p[: n // 2].mean()), "tarif_25": float(p[: n // 4].mean())}


def deltas_retour(l_gw: dict[str, float], l_ref: dict[str, float]) -> dict[str, float]:
    """Écarts renvoyés au cas H, un par tarif : ``tarif_r de L avec les GW ajoutés − tarif_r de L sans (0 GW)``.

    Le réseau n'y entre pas (H l'ajoute toujours) ; à 0 GW ajouté, les écarts sont nuls par construction."""
    return {r: float(l_gw[e]) - float(l_ref[e]) for r, e in EQUIVALENTS.items()}


# --------------------------------------------------------------------------- les deux tours


def tour_L(gw_by_co2: dict[float, float], points: list[float], configs: list[str], iteration: int,
           solves: list[dict]) -> tuple[list[dict], dict[float, dict]]:
    """Aller : pour chaque CO₂, chaque configuration, la France de 2035 du cas L avec ``gw`` GW moyens en plus.

    Renvoie les lignes de la table ``aller`` et ``{co2: {config: indicateurs moyens sur les 3 années météo}}``.
    """
    M = Ml()
    rows, out = [], {}
    for co2 in points:
        gw = gw_by_co2[co2]
        out[co2] = {}
        for cfg in configs:
            b, t, series = M.france(cfg, gw, horaires=True)
            solves.append({"id": f"L_it{iteration}_co2{co2:g}_{cfg}", **t})
            pp = b["prix_paye_ind"].astype(float).fillna(b["prix_moyen"])  # à 0 GW : pas d'industrie, prix moyen
            eq = [tarifs_equivalents(s["prix"]) for s in series.values()]
            m = {"gw": gw, "prix_moyen": float(b.prix_moyen.mean()), "prix_paye_ind": float(pp.mean()),
                 **{k: float(np.mean([e[k] for e in eq])) for k in EQUIVALENTS.values()},
                 "ind_twh": float(b.ind_twh.mean()), "heures_prix_bas": float(b.heures_prix_bas.mean()),
                 "co2_total_mt": float(b.co2_total_mt.mean()), "defaillance_gwh": float(b.defaillance_gwh.mean())}
            out[co2][cfg] = m
            rows.append({"iteration": iteration, "co2": co2, "config": cfg, **m})
            print(f"L it{iteration} co2={co2:g} {cfg} gw={gw:.2f} : tarifs {m['tarif_moyen']:.2f} / {m['tarif_50']:.2f} / "
                  f"{m['tarif_25']:.2f}, payé {m['prix_paye_ind']:.1f} €/MWh ({t['resolution_s']:.0f} s)", flush=True)
    return rows, out


def tour_H(deltas: dict[float, dict[str, float]], points: list[float], iteration: int, solves: list[dict],
           tarifs: dict[str, float] | None = None) -> tuple[list[dict], dict]:
    """Retour : H refait son choix de procédés avec ses trois écarts par prix du CO₂ ; une résolution, une zone par
    variante. ``tarifs`` : les trois tarifs de H à l'année de la boucle, réseau compris, sans écart (pour la table)."""
    M = Mh()
    variantes = [M.Variante(f"it{iteration}_co2_{p:g}", jeu=JEU, co2=float(p), delta_elec=deltas[p], famille="boucle")
                 for p in points]
    tables, t = M.resoudre(variantes)
    solves.append({"id": f"H_it{iteration}", **t})
    rows, out = [], {}
    for p in points:
        e = elec_depuis_tables(tables, f"it{iteration}_co2_{p:g}", ANNEE)
        d = deltas[p]
        r = {"iteration": iteration, "co2": p, **ligne_deltas(d, tarifs),
             "elec_h_twh": elec_totale(e) / 1e6, "emissions_h_mt": emissions_depuis_tables(tables, f"it{iteration}_co2_{p:g}", ANNEE) / 1e6,
             "familles_steel": familles_depuis_tables(tables, f"it{iteration}_co2_{p:g}", ANNEE, "steel_primary"),
             "familles_clinker": familles_depuis_tables(tables, f"it{iteration}_co2_{p:g}", ANNEE, "clinker")}
        rows.append(r)
        out[p] = {"elec": e, **r}
        print(f"H it{iteration} co2={p:g} écarts {d['electricity']:+.2f} / {d['electricity_50%_LF']:+.2f} / "
              f"{d['electricity_25%_LF']:+.2f} €/MWh : élec {r['elec_h_twh']:.1f} TWh, "
              f"émissions {r['emissions_h_mt']:.2f} Mt ({t['resolution_s']:.0f} s)", flush=True)
    return rows, out


def ligne_deltas(d: dict[str, float], tarifs: dict[str, float] | None) -> dict[str, float]:
    """Colonnes de la table ``retour`` : les trois écarts et, si ``tarifs`` est donné, les trois tarifs de H qui en
    résultent à l'année de la boucle (réseau compris)."""
    out = {"delta_elec": d["electricity"], "delta_elec_50": d["electricity_50%_LF"], "delta_elec_25": d["electricity_25%_LF"]}
    if tarifs is not None:
        out |= {"tarif_h": tarifs["electricity"] + d["electricity"],
                "tarif_h_50": tarifs["electricity_50%_LF"] + d["electricity_50%_LF"],
                "tarif_h_25": tarifs["electricity_25%_LF"] + d["electricity_25%_LF"]}
    return out


# --------------------------------------------------------------------------- la boucle


def lire_resultats(rapide: bool = False) -> dict | None:
    """Les tables ``aller`` / ``retour`` de ``results.json``, pour les pages des cas H et L (None si absent)."""
    f = ICI / ("results_rapide.json" if rapide else "results.json")
    if not f.exists():
        return None
    r = read_results(f)
    return {"aller": r["tables"]["aller"], "retour": r["tables"]["retour"],
            "convergence": r["tables"].get("convergence", []),
            "meta": {k: r["meta"].get(k) for k in ("jeu", "annee", "co2_points", "configs", "config_retour",
                                                    "iterations", "n_resolutions", "date", "commit", "tarifs_h",
                                                    "reseau")}}


def main(rapide: bool = False, iterations: int | None = None) -> None:
    logging.disable(logging.WARNING)
    points = POINTS if not rapide else [100.0]
    points_solve = sorted(set(points) | {0.0})   # la variante à CO₂ nul sert de référence à chaque itération
    configs = CONFIGS if not rapide else [c for c in ("rigide", "electrolyse_annuelle") if c in CONFIGS]
    n_it = iterations or (N_IT if not rapide else 1)
    t0 = time.perf_counter()

    # référence : la grille versionnée du cas H (variantes du balayage du jeu de la boucle)
    res = read_results(REPO / "H_industrie_co2" / "results.json")
    i = res["meta"]["annees"].index(ANNEE)
    var = {v["etiquette"]: v for v in res["tables"]["variantes"]}
    ref = {p: elec_resultats(var[f"{JEU}|co2_{p:g}"], i) for p in points_solve}
    ref0 = ref[0.0]

    reseau = float(Mh().V("reseau"))
    tj = Mh().tarifs_jeu(JEU).loc[ANNEE]
    tarifs_h = {r: float(tj[r]) + reseau for r in EQUIVALENTS}   # les trois tarifs de H à l'année, réseau compris
    zero = dict.fromkeys(EQUIVALENTS, 0.0)
    solves: list[dict] = []
    aller: list[dict] = []
    convergence: list[dict] = []
    retour: list[dict] = [{"iteration": 0, "co2": p, **ligne_deltas(zero, tarifs_h),
                           "elec_h_twh": elec_totale(ref[p]) / 1e6,
                           "emissions_h_mt": float(var[f"{JEU}|co2_{p:g}"]["series"]["emissions_t"][i]) / 1e6,
                           "familles_steel": familles_resultats(var[f"{JEU}|co2_{p:g}"], i, "steel_primary"),
                           "familles_clinker": familles_resultats(var[f"{JEU}|co2_{p:g}"], i, "clinker")} for p in points_solve]

    gw_by = {p: supplement_gw(ref[p], ref0) for p in points_solve}
    print(f"référence (H, {JEU}, {ANNEE}) : élec CO₂ nul {elec_totale(ref0)/1e6:.1f} TWh ; "
          + ", ".join(f"co2={p:g} → +{gw_by[p]:.2f} GW" for p in points_solve), flush=True)
    elec_prec = {p: elec_totale(ref[p]) / 1e6 for p in points_solve}
    for it in range(1, n_it + 1):
        rows, L = tour_L(gw_by, points_solve, configs, it, solves)
        aller += rows
        l_ref = L[0.0][CONFIG_RETOUR]   # 0 GW ajouté : la France de base de L, référence des écarts
        deltas = {p: deltas_retour(L[p][CONFIG_RETOUR], l_ref) for p in points_solve}
        rows, Hr = tour_H(deltas, points_solve, it, solves, tarifs_h)
        retour += rows
        ref0 = Hr[0.0]["elec"]
        gw_prec, gw_by = gw_by, {p: supplement_gw(Hr[p]["elec"], ref0) for p in points_solve}
        for p in points_solve:
            e = Hr[p]["elec_h_twh"]
            convergence.append({"iteration": it, "co2": p, "elec_h_twh": e, "d_elec_h_twh": e - elec_prec[p],
                                "gw": gw_prec[p], "gw_suivant": gw_by[p], "d_gw": gw_by[p] - gw_prec[p]})
            elec_prec[p] = e
        print(f"it{it} : gw suivant " + ", ".join(f"co2={p:g} → {gw_by[p]:.2f} GW" for p in points_solve)
              + " ; Δ élec H " + ", ".join(f"{c['d_elec_h_twh']:+.2f}" for c in convergence[-len(points_solve):])
              + " TWh", flush=True)

    out = ICI / ("results_rapide.json" if rapide else "results.json")
    write_results(out, {"aller": aller, "retour": retour, "convergence": convergence}, solves, solveur="HiGHS", rapide=rapide,
                  jeu=JEU, annee=ANNEE, co2_points=points_solve, configs=configs, config_retour=CONFIG_RETOUR,
                  iterations=n_it, kwh_par_gw_an=KWH_GW, tarifs_h=tarifs_h, reseau=reseau,
                  versions={p: version(p) for p in ("pommes", "pommes_craft", "linopy", "highspy")},
                  empreintes={f: hashlib.sha256((ICI / f).read_bytes()).hexdigest()[:12]
                              for f in ("boucle.py", "hypotheses.yaml")} |
                             {f"H_industrie_co2/{f}": hashlib.sha256((REPO / "H_industrie_co2" / f).read_bytes()).hexdigest()[:12]
                              for f in ("model.py", "grid.py", "hypotheses.yaml")} |
                             {f"L_industrie_flexible/{f}": hashlib.sha256((REPO / "L_industrie_flexible" / f).read_bytes()).hexdigest()[:12]
                              for f in ("model.py", "grid.py", "hypotheses.yaml")})
    print(f"{out.name} : {len(solves)} résolutions, {len(aller)} lignes aller, {len(retour)} lignes retour, "
          f"{time.perf_counter() - t0:.0f} s")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--rapide", action="store_true", help="1 itération, CO₂ 100, rigide + électrolyse annuelle (contrôle)")
    ap.add_argument("--iterations", type=int, default=None, help="nombre d'itérations (défaut : hypotheses.yaml)")
    a = ap.parse_args()
    main(a.rapide, a.iterations)
