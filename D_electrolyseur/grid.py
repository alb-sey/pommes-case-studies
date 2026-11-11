"""Cas D — la grille : toutes les résolutions dont la page et le notebook ont besoin → ``results.json``.

Quatre familles, 30 résolutions au plus (ici 22) :

1. **2030, série centrale de chaque jeu** : les douze configurations (hybridation et stockage sans règle ; règle
   RFNBO mensuelle, horaire, horaire sans la clause de prix bas, horaire avec cavité ; 42 % d'hydrogène renouvelable
   en mensuel et en horaire). Trois résolutions par jeu : les sites à règle sont les plus longs à résoudre.
2. **2040, série centrale de chaque jeu** : les six configurations sans règle, et la règle horaire (100 % et 42 %).
3. **Le coût de l'électrolyseur** : 2030, série centrale de chaque jeu, électrolyseur seul, avec réservoirs, avec
   cavité, au coût bas (millésime 2050 du TYNDP) : la valeur du stockage selon ce coût.
4. **L'année météo** : TYNDP 2026 NT+ 2030, ses deux autres scénarios météo, règle mensuelle et horaire.

    python D_electrolyseur/grid.py            # ≈ 30 min sur un portable récent, 4 résolutions en parallèle (HiGHS)
    python D_electrolyseur/grid.py --rapide   # TYNDP 2026 2030, six configurations, ≈ 3 min : contrôle d'installation
"""

from __future__ import annotations

import argparse
import hashlib
import logging
import sys
import time
from concurrent.futures import ProcessPoolExecutor

import pandas as pd

import model as M
from pommes_cases import prices
from pommes_cases.results import write_results

JEUX = ["tyndp2024", "tyndp2026", "etage1_tyndp2026", "fos_sur_mer"]
STOCKAGE = ("electrolyseur", "electrolyseur_reservoir", "electrolyseur_cavite")


def lots(rapide: bool = False) -> list[tuple[str, list[M.Site]]]:
    if rapide:
        c = M.central("tyndp2026", 2030)
        return [("rapide", M.sites_configs(c, "central|", ("reformeur", "electrolyseur", "hybride", "electrolyseur_cavite",
                                                              "rfnbo_mensuelle", "rfnbo_horaire"), famille="verdict"))]
    out = []
    for jeu in JEUX:
        c = M.central(jeu, 2030)
        out.append((f"2030_{jeu}_sans_regle", M.sites_configs(c, "central|", M.SANS_REGLE, famille="verdict")))
        regle = M.AVEC_REGLE  # deux lots de trois : le simplexe ralentit plus vite que le nombre de sites
        out.append((f"2030_{jeu}_regle_1", M.sites_configs(c, "central|", regle[:3], famille="verdict")))
        out.append((f"2030_{jeu}_regle_2", M.sites_configs(c, "central|", regle[3:], famille="verdict")))
    for jeu in JEUX:
        c = M.central(jeu, 2040)
        out.append((f"2040_{jeu}_sans_regle", M.sites_configs(c, "central|", M.SANS_REGLE, famille="verdict")))
        out.append((f"2040_{jeu}_regle", M.sites_configs(c, "central|", ("rfnbo_horaire", "rfnbo42_horaire"),
                                                         famille="verdict")))
    out.append(("2030_capex_bas", [s for j in JEUX for s in M.sites_configs(
        M.central(j, 2030), "capex_bas|", STOCKAGE, famille="capex", capex="bas")]))
    c = M.central("tyndp2026", 2030)
    autres = [w for w in prices.price_sets()["tyndp2026"].meta["poids_meteo"]["2030"] if w != c.meteo]
    out.append(("2030_meteo", [s for w in autres for s in M.sites_configs(
        M.Serie("tyndp2026", "NT+", 2030, w), f"meteo_{w}|", ("rfnbo_mensuelle", "rfnbo_horaire"), famille="meteo")]))
    return out


def _un_lot(k: int, ident: str, sites: list[M.Site]) -> tuple[pd.DataFrame, dict]:
    logging.disable(logging.WARNING)  # pommes signale chaque paramètre laissé à sa valeur par défaut
    for s in sites:
        s.infos["groupe"] = s.nom.rsplit("|", 1)[0]
        s.nom = f"{k:02d}|{s.nom}|{s.config}|{s.serie.jeu}|{s.serie.meteo}"
    df, t = M.resoudre(sites)
    return df, {"id": ident, "sites": len(sites), **t}


def main(rapide: bool = False, workers: int = 1) -> None:
    t0 = time.perf_counter()
    todo = lots(rapide)
    with ProcessPoolExecutor(workers) as ex:  # chaque résolution HiGHS est mono-cœur : les lots vont en parallèle
        futs = [ex.submit(_un_lot, k, ident, sites) for k, (ident, sites) in enumerate(todo, start=1)]
        rows, solves = [], []
        for k, f in enumerate(futs, start=1):
            df, info = f.result()
            rows.append(df)
            solves.append(info)
            print(f"{k}/{len(todo)} {info['id']} : {info['sites']} sites, {info['resolution_s']:.0f} s "
                  f"({time.perf_counter() - t0:.0f} s en tout)", flush=True)
    res = pd.concat(rows, ignore_index=True).drop(columns="site")
    out = M.ICI / ("results_rapide.json" if rapide else "results.json")
    jeux = prices.price_sets()
    write_results(out, {"sites": res.to_dict("records")}, solves, solveur="HiGHS", rapide=rapide,
                  jeux={j: {"titre": jeux[j].meta.get("titre"), "licence": jeux[j].meta.get("licence"),
                            "attribution": jeux[j].meta.get("attribution"), "sha256": jeux[j].sha256[:12]} for j in JEUX},
                  demande_mw=float(M.V("demande")), kg_par_mwh=float(M.V("kg_par_mwh")),
                  empreintes={f: hashlib.sha256((M.ICI / f).read_bytes()).hexdigest()[:12]
                              for f in ("model.py", "grid.py", "hypotheses.yaml")})
    print(f"{out.name} : {len(solves)} résolutions, {len(res)} sites, {time.perf_counter() - t0:.0f} s")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--rapide", action="store_true", help="TYNDP 2026 2030, six configurations (contrôle d'installation)")
    ap.add_argument("--workers", type=int, default=4, help="résolutions menées en parallèle (une par cœur)")
    a = ap.parse_args()
    sys.exit(main(a.rapide, a.workers))
