"""Cas J — la grille : toutes les résolutions dont la page et le notebook ont besoin → ``results.json``.

Six familles, 23 résolutions (30 au plus), quatre sites chacune :

1. **L'année météo** (``meteo``) : hydrogène, coût du capital de référence, PV + éolien + batteries ; une résolution
   par année météo 2015-2024. Les séries journalières de l'année de référence sont gardées pour la page.
2. **Le coût du capital** (``wacc``) : même configuration, année de référence, WACC de 4, 6, 10 et 12 % (8 % est
   dans la famille 1) ; une résolution par taux.
   **Le coût du capital observé** (``wacc_pays``) : chaque site à celui de son pays (IRENA 2023, PV au sol) ; une
   résolution.
3. **Ce que le site peut construire** (``techs``) : PV seul + batteries, éolien seul + batteries, PV + éolien sans
   batteries ; une résolution par variante.
4. **Le réseau local** (``reseau``) : le site peut acheter au réseau à 30, 60 ou 90 €/MWh ; une résolution par prix.
5. **Le fer** (``fer``) : le site livre du fer préréduit, four en ruban ou four modulable avec stock de fer ; une
   résolution par variante.

Le coût livré en Europe (transport par gazoduc, ammoniac, hydrogène liquide ou fer) est calculé après coup par
``model.livraison`` sur les lignes de ``results.json`` : il ne demande pas de résolution.

    python J_h2_ailleurs/grid.py --workers 4   # ≈ 30 min avec 4 cœurs (HiGHS est mono-cœur : une résolution par cœur)
    python J_h2_ailleurs/grid.py --rapide      # le Maroc, année de référence, hydrogène et fer : contrôle d'installation
"""

from __future__ import annotations

import argparse
import hashlib
import logging
import sys
import tempfile
import time
from concurrent.futures import ProcessPoolExecutor
from importlib.metadata import version
from pathlib import Path

import pandas as pd

import model as M
from pommes_cases.meteo import meteo_sets
from pommes_cases.results import write_results

VARIANTES_TECHS = {"pv_seul": ("pv", "batterie"), "eolien_seul": ("eolien", "batterie"), "sans_batterie": ("pv", "eolien")}


def _sites(famille: str, **kw) -> list[M.Site]:
    return [M.Site(f"{s}|{famille}", s, infos={"famille": famille}, **kw) for s in M.SITES]


def lots(rapide: bool = False) -> list[tuple[str, list[M.Site]]]:
    if rapide:
        return [("rapide", [M.Site("maroc|h2", "maroc", infos={"famille": "meteo"}),
                            M.Site("maroc|fer", "maroc", produit="fer", infos={"famille": "fer"})])]
    out = [(f"meteo_{a}", _sites("meteo", meteo=a, trace=a == M.ANNEE_REF)) for a in M.ANNEES_METEO]
    out += [(f"wacc_{w:.2f}", _sites("wacc", wacc=w)) for w in M.H.value("wacc_variantes")]
    out += [("wacc_pays", [M.Site(f"{s}|wacc_pays", s, wacc=M.V(f"wacc_{s}"), infos={"famille": "wacc_pays"})
                           for s in M.SITES])]
    out += [(f"techs_{k}", _sites("techs", techs=t)) for k, t in VARIANTES_TECHS.items()]
    out += [(f"reseau_{p}", _sites("reseau", reseau=p)) for p in M.H.value("reseau_prix")]
    out += [(f"fer_{f}", _sites("fer", produit="fer", four=f, trace=True)) for f in ("ruban", "stock")]
    return out


def _resoudre(arg):
    k, ident, sites = arg
    logging.disable(logging.WARNING)  # pommes signale chaque paramètre laissé à sa valeur par défaut
    for s in sites:  # noms uniques dans la résolution
        s.nom = f"{k:02d}|{s.nom}"
    df, t = M.resoudre(sites)
    df["lot"] = ident
    return df, {"id": ident, "sites": len(sites), **t}


def main(rapide: bool = False, workers: int = 1) -> None:
    t0 = time.perf_counter()
    todo = [(k, ident, sites) for k, (ident, sites) in enumerate(lots(rapide), start=1)]
    rows, solves = [], []
    with ProcessPoolExecutor(max_workers=workers) as ex:
        for df, t in ex.map(_resoudre, todo):
            rows.append(df)
            solves.append(t)
            print(f"{len(solves)}/{len(todo)} {t['id']} : {t['sites']} sites, {t['resolution_s']:.0f} s", flush=True)
    res = pd.concat(rows, ignore_index=True)
    out = M.ICI / ("results_rapide.json" if rapide else "results.json")
    era5 = meteo_sets()["sites_era5"]
    meta = dict(solveur="HiGHS", rapide=rapide,
                versions={p: version(p) for p in ("pommes", "pommes_craft", "linopy", "highspy")},
                meteo={"jeu": "sites_era5", "titre": era5.meta.get("titre"), "licence": era5.meta.get("licence"),
                       "attribution": era5.meta.get("attribution"), "sha256": era5.sha256[:12]},
                annee_ref=M.ANNEE_REF, annees_meteo=list(M.ANNEES_METEO), taux=M.V("taux"),
                demande_mw_h2=M.demande_h2(), fer_t_h=M.fer_horaire(),
                empreintes={f: hashlib.sha256((M.ICI / f).read_bytes()).hexdigest()[:12]
                            for f in ("model.py", "grid.py", "hypotheses.yaml")})
    tables = {"sites": res.to_dict("records")}
    # d'abord les résolutions, hors du dossier du cas (sinon le commit lu ensuite porterait « + modifs ») : un échec
    # de la suite ne les perd pas
    write_results(Path(tempfile.gettempdir()) / f"cas_J_{out.name}", tables, solves, **meta)
    livr = M.livraison(res)
    tables["livraison"] = livr.to_dict("records")
    if (res.produit == "fer").any() and not rapide:
        tables["fer_livre"] = M.fer_livre(res, livr).to_dict("records")
    write_results(out, tables, solves, **meta)
    print(f"{out.name} : {len(solves)} résolutions, {len(res)} sites, {time.perf_counter() - t0:.0f} s")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--rapide", action="store_true", help="le Maroc, hydrogène et fer (contrôle d'installation)")
    ap.add_argument("--workers", type=int, default=1, help="résolutions en parallèle (un cœur chacune)")
    a = ap.parse_args()
    sys.exit(main(a.rapide, a.workers))
