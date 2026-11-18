"""Cas G — la grille : toutes les résolutions dont la page et le notebook ont besoin → ``results.json``.

Trois familles, 21 résolutions au plus :

1. **Le scan des 30 années météo** de 2040 (3 lots de 10, poids égaux) au parc ~100 % EnR de base : bilan par année,
   pire semaine détectée sur les profils PECD et pire semaine de délestage du modèle ;
2. **Les leviers** (:data:`model.VARIANTES`), chacun sur les 3 WS publiés de 2040 pondérés comme le TYNDP ;
3. **La pire année météo** du scan, résolue seule avec extraits horaires pour chaque levier (la page montre la pire
   semaine, heure par heure).

    python G_mix_100_enr/grid.py            # ≈ 20 min sur un portable récent (HiGHS)
    python G_mix_100_enr/grid.py --rapide   # 2 WS du scan + base, ≈ 2 min : contrôle d'installation
"""

from __future__ import annotations

import argparse
import hashlib
import logging
import sys
import time
from importlib.metadata import version

import pandas as pd

import model as M
from pommes_cases import europe as E
from pommes_cases.page import git_commit
from pommes_cases.results import write_results

PAR_RESOLUTION = 10  # WS par résolution dans le scan


def main(rapide: bool = False) -> None:
    logging.disable(logging.WARNING)  # pommes signale chaque paramètre laissé à sa valeur par défaut
    t0 = time.perf_counter()
    commit = git_commit(M.ICI)  # au départ : une autre session peut commiter pendant la grille
    ws3 = E.ws_publies(M.ANNEE)          # les 3 WS publiés, pondérés comme le TYNDP
    ws30 = M.tous_les_ws() if not rapide else M.tous_les_ws()[:2]
    variantes_noms = M.VARIANTES if not rapide else {"base": {}}

    # 1. scan des 30 WS, parc de base
    scan, solves = [], []
    lots = [ws30[k:k + PAR_RESOLUTION] for k in range(0, len(ws30), PAR_RESOLUTION)]
    for i, lot in enumerate(lots, 1):
        b, info, _ = M.resoudre(lot)
        scan.append(b)
        solves.append({"id": f"scan_{i}", **info})
        print(f"scan {lot[0]}…{lot[-1]} : {info['resolution_s']:.0f} s ({info['variables'] / 1e6:.1f} M variables)",
              flush=True)
    scan = pd.concat(scan, ignore_index=True)
    ws_pire = str(scan.loc[scan.semaine_pire_gwh.idxmax(), "ws"])
    sem_pire = int(scan.loc[scan.semaine_pire_gwh.idxmax(), "semaine_pire"])

    # 2. leviers sur les 3 WS publiés
    var_rows = []
    for nom, var in variantes_noms.items():
        b, info, _ = M.resoudre(ws3, var)
        b.insert(0, "variante", nom)
        var_rows.append(b)
        solves.append({"id": f"var3ws_{nom}", **info})
        print(f"levier {nom}, 3 WS : {info['resolution_s']:.0f} s, délestage pondéré "
              f"{float((b.defaillance_gwh * b.poids).sum()):.0f} GWh", flush=True)
    variantes = pd.concat(var_rows, ignore_index=True)

    # 3. la pire année météo, levier par levier, avec extraits
    ext, var_pire = {}, []
    for nom, var in variantes_noms.items():
        b, info, e = M.resoudre([ws_pire], var, extraits=(ws_pire,))
        b.insert(0, "variante", nom)
        var_pire.append(b)
        ext[nom] = e[ws_pire]
        solves.append({"id": f"var_pire_{nom}", **info})
        print(f"levier {nom}, {ws_pire} : {info['resolution_s']:.0f} s, délestage {b.defaillance_gwh.iloc[0]:.0f} GWh",
              flush=True)
    var_pire = pd.concat(var_pire, ignore_index=True)

    out = M.ICI / ("results_rapide.json" if rapide else "results.json")
    write_results(out, {"scan": scan.to_dict("records"), "variantes": variantes.to_dict("records"),
                        "variante_pire": var_pire.to_dict("records"), "extraits": [{"variante": k, **v} for k, v in ext.items()],
                        "mix": M.bilan_mix()},
                  solves, commit=commit, solveur="HiGHS", rapide=rapide, annee=M.ANNEE, zones=list(M.ZONES_G),
                  ws_pire=ws_pire, semaine_pire=sem_pire,
                  versions={"pommes": version("pommes"), "pommes_craft": version("pommes_craft"),
                            "linopy": version("linopy"), "highspy": version("highspy")},
                  empreintes={f: hashlib.sha256((M.REPO / f).read_bytes()).hexdigest()[:12]
                              for f in ("G_mix_100_enr/model.py", "G_mix_100_enr/grid.py", "G_mix_100_enr/hypotheses.yaml",
                                        "pommes_cases/europe.py", "data/meteo/pecd2026.parquet", "data/europe/eu_parc.parquet")})
    print(f"{out.name} : {len(solves)} résolutions, pire année {ws_pire} (semaine {sem_pire}), "
          f"{time.perf_counter() - t0:.0f} s")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--rapide", action="store_true", help="2 WS seulement (contrôle d'installation)")
    sys.exit(main("--rapide" in sys.argv))
