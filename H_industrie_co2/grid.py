"""Cas H — la grille : toutes les résolutions dont la page et le notebook ont besoin → ``results.json``.

Une résolution empile plusieurs variantes (une zone pommes chacune, :mod:`model`). Quatre familles, 12 résolutions :

1. **Le balayage** (``balayage``) : CO₂ constant de 0 à 300 €/t à partir de 2026, plus le CO₂ du scénario, sous les
   quatre jeux de prix ; deux résolutions de 7 variantes par jeu (8 résolutions, 56 variantes).
2. **L'aviation** (``aviation``) : TYNDP 2026 NT+, avec les kérosènes de ReFuelEU, CO₂ 0, 100, 200, 300 et du
   scénario (1 résolution).
3. **Le prix de l'électricité** (``electricite``) : TYNDP 2026 NT+, les trois tarifs décalés de −20 à +40 €/MWh, CO₂
   100 et 200 €/t (1 résolution, 10 variantes).
4. **Le verrouillage** (``verrouillage``) : TYNDP 2026 NT+ et TYNDP 2024 ; pour chaque prix annoncé (0, 50, 100 €/t),
   le CO₂ saute à 200 €/t en 2035. « Surprise » : les investissements de 2015 à 2034 sont ceux de la variante du
   balayage au prix annoncé ; « prévu » : la même trajectoire connue d'avance (1 résolution par jeu, après le
   balayage de ce jeu).

    python H_industrie_co2/grid.py --workers 4   # ≈ 3 min avec 4 cœurs (≈ 8 min de calcul)
    python H_industrie_co2/grid.py --rapide      # TYNDP 2026, CO₂ 0, 100 et 200 : une résolution, ≈ 20 s
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from importlib.metadata import version

import pandas as pd

import model as M
from pommes_cases import prices
from pommes_cases.results import write_results

ANNEES_PAGE = list(range(2025, 2051))
JEUX_VERROU = ("tyndp2026", "tyndp2024")


def balayage(jeu: str) -> list[tuple[str, list[M.Variante]]]:
    v = [M.Variante(f"{jeu}|co2_{p:g}", jeu=jeu, co2=float(p), famille="balayage") for p in M.H.value("co2_balayage")]
    v.append(M.Variante(f"{jeu}|co2_scenario", jeu=jeu, co2="scenario", famille="balayage"))
    return [(f"balayage_{jeu}_a", v[::2]), (f"balayage_{jeu}_b", v[1::2])]


def aviation() -> list[tuple[str, list[M.Variante]]]:
    return [("aviation", [M.Variante(f"tyndp2026|aviation_co2_{c}", co2=c if c == "scenario" else float(c),
                                     aviation=True, famille="aviation") for c in (0, 100, 200, 300, "scenario")])]


def electricite() -> list[tuple[str, list[M.Variante]]]:
    return [("electricite", [M.Variante(f"tyndp2026|elec_{d:+g}_co2_{c}", co2=float(c), delta_elec=float(d),
                                        famille="electricite")
                             for c in (100, 200) for d in M.H.value("delta_elec")])]


def verrouillage(jeu: str, tables: dict) -> tuple[str, list[M.Variante]]:
    """Les variantes « surprise » et « prévu » d'un jeu, à partir des investissements de son balayage."""
    saut, an = float(M.H.value("co2_saut")), int(M.H.value("annee_saut"))
    out = []
    for a in M.H.value("co2_annonce"):
        marches = {int(M.V("annee_co2")): float(a), an: saut}
        fig = M.investissements(tables, f"{jeu}|co2_{a:g}", an - 1)
        out.append(M.Variante(f"{jeu}|surprise_{a:g}", jeu=jeu, co2=marches, figer=fig, famille="verrouillage",
                              infos={"annonce": float(a), "cas": "surprise"}))
        out.append(M.Variante(f"{jeu}|prevu_{a:g}", jeu=jeu, co2=marches, famille="verrouillage",
                              infos={"annonce": float(a), "cas": "prévu"}))
    return f"verrouillage_{jeu}", out


def _resoudre(arg):
    ident, variantes = arg
    tables, t = M.resoudre(variantes)
    return ident, tables, {"id": ident, **t}


def _empiler(acc: dict, tables: dict, ident: str) -> None:
    """Ajoute les tables d'une résolution à ``acc``, zones renommées par l'étiquette de la variante."""
    nom = tables["variantes"].set_index("zone").etiquette
    for k, df in tables.items():
        df = df.copy()
        df["variante"] = df.zone.map(nom)
        df["resolution"] = ident
        acc.setdefault(k, []).append(df.drop(columns="zone"))


def compacter(acc: dict) -> list[dict]:
    """Une entrée par variante : ses paramètres, ses séries 2025-2050, ses routes, ses investissements."""
    var = pd.concat(acc["variantes"], ignore_index=True)
    series = pd.concat(acc["series"], ignore_index=True)
    routes = pd.concat(acc["routes"], ignore_index=True)
    inv = pd.concat(acc["investissements"], ignore_index=True)
    series, routes = series[series.annee.isin(ANNEES_PAGE)], routes[routes.annee.isin(ANNEES_PAGE)]
    idx = {a: i for i, a in enumerate(ANNEES_PAGE)}

    def vecteur(g) -> list:
        x = [0.0] * len(ANNEES_PAGE)
        for a, val in zip(g.annee, g.valeur):
            x[idx[a]] = round(float(val), 1)
        return x

    # consommations d'électricité (trois tarifs) et d'hydrogène rangées par secteur : des séries de plus
    conso = routes[routes.produit.str.startswith("conso_")].copy()
    conso["grandeur"] = ["h2_" if p == "conso_hydrogen" else "elec_" for p in conso.produit]
    conso["grandeur"] += conso.techno.map(M.secteur)
    conso = conso.groupby(["variante", "annee", "grandeur"], as_index=False).valeur.sum()
    series = pd.concat([series, conso], ignore_index=True)
    routes = routes[~routes.produit.str.startswith("conso_")]
    produits = [p for p in M.PRODUITS]  # noqa: C416

    out = []
    for r in var.itertuples(index=False):
        e = {k: v for k, v in r._asdict().items() if k not in ("zone", "variante")}
        s = series[series.variante == r.etiquette]
        e["series"] = {k: vecteur(g) for k, g in s.groupby("grandeur")}
        ro = routes[(routes.variante == r.etiquette) & routes.produit.isin(produits)]
        ro = ro.assign(route=ro.techno + [f":{m}" if m else "" for m in ro["mode"]])
        e["routes"] = {p: {rt: {"f": g.famille.iloc[0], "v": vecteur(g)} for rt, g in gp.groupby("route")}
                       for p, gp in ro.groupby("produit")}
        # investissements de 2020 à 2050 des procédés qui font un produit suivi : {techno: [[année, t/an], …]}
        iv = inv[(inv.variante == r.etiquette) & (inv.year_inv >= 2020)]
        iv = iv[iv.techno.isin(set(ro.techno))]
        e["investissements"] = {t: {"vie": float(g.life_span.iloc[0]), "f": M.famille(t), "s": M.secteur(t),
                                    "v": [[int(y), round(float(x))] for y, x in zip(g.year_inv, g.valeur)]}
                                for t, g in iv.groupby("techno")}
        out.append(e)
    return out


def main(rapide: bool = False, workers: int = 1) -> None:
    t0 = time.perf_counter()
    acc, solves = {}, []

    def collecter(resultats):
        for ident, tables, t in resultats:
            _empiler(acc, tables, ident)
            solves.append(t)
            par[ident] = tables
            print(f"{len(solves)} {ident} : {t['variantes']} variantes, {t['construction_s'] + t['resolution_s']:.0f} s",
                  flush=True)

    par: dict[str, dict] = {}
    if rapide:
        lots1 = [("rapide", [M.Variante(f"tyndp2026|co2_{p}", co2=float(p), famille="balayage") for p in (0, 100, 200)])]
        lots2 = []
    else:
        lots1 = [l for j in M.JEUX for l in balayage(j)] + aviation() + electricite()
    with ProcessPoolExecutor(max_workers=workers) as ex:
        collecter(ex.map(_resoudre, lots1))
        if not rapide:
            tables_jeu = {}
            for jeu in JEUX_VERROU:
                morceaux = [par[f"balayage_{jeu}_a"], par[f"balayage_{jeu}_b"]]
                tables_jeu[jeu] = {k: pd.concat([m[k].assign(zone=m[k].zone + s) for m, s in zip(morceaux, "ab")],
                                                ignore_index=True) for k in ("variantes", "investissements")}
            lots2 = [verrouillage(j, tables_jeu[j]) for j in JEUX_VERROU]
            collecter(ex.map(_resoudre, lots2))
    variantes = compacter(acc)
    jeux = prices.price_sets()
    paquet = json.loads((M.DONNEES / "datapackage.json").read_text(encoding="utf-8"))
    out = M.ICI / ("results_rapide.json" if rapide else "results.json")
    write_results(out, {"variantes": variantes}, solves, solveur="HiGHS", rapide=rapide, annees=ANNEES_PAGE,
                  versions={p: version(p) for p in ("pommes", "linopy", "highspy")},
                  jeux={j: {"titre": jeux[j].meta.get("titre"), "licence": jeux[j].meta.get("licence"),
                            "attribution": jeux[j].meta.get("attribution"), "sha256": jeux[j].sha256[:12]}
                        for j in M.JEUX},
                  tarifs={j: M.tarifs_jeu(j).reset_index().to_dict("records") for j in M.JEUX},
                  extrait={"source": paquet["source"], "licence": paquet["licence"], "attribution": paquet["attribution"]},
                  empreintes={f: hashlib.sha256((M.ICI / f).read_bytes()).hexdigest()[:12]
                              for f in ("model.py", "grid.py", "hypotheses.yaml")})
    print(f"{out.name} : {len(solves)} résolutions, {len(variantes)} variantes, {time.perf_counter() - t0:.0f} s")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--rapide", action="store_true", help="TYNDP 2026, CO₂ 0, 100 et 200 (contrôle d'installation)")
    ap.add_argument("--workers", type=int, default=1, help="résolutions en parallèle (un cœur et ≈ 2 Go chacune)")
    a = ap.parse_args()
    sys.exit(main(a.rapide, a.workers))
