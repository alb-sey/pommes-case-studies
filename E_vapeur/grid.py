"""Cas E — la grille : toutes les résolutions dont la page et le notebook ont besoin → ``results.json``.

Trois familles, 30 résolutions au plus (25 sites au plus par résolution) :

1. **Le verdict sous chaque jeu de prix**, 2030 et 2040. Série centrale de chaque jeu : les cinq configurations au
   CO₂ de l'ETS2 (le défaut du cas), au CO₂ du scénario (site au SEQE) et sans CO₂, et les deux configurations à
   stockage au coût bas du stockage. Autres séries françaises du jeu (années météo, variantes ; pas les 132 du jeu
   POMMES) : les cinq configurations au CO₂ de l'ETS2.
2. **Le prix du gaz** : jeu POMMES sur le TYNDP 2026, contextes « hypothèses du TYNDP, gaz XX €/MWh, demande 100 % »
   (XX de 15 à 65), année météo par défaut, 2030 et 2040, CO₂ de l'ETS2. Le gaz de la chaudière est celui du contexte :
   celui qui a produit les prix de l'électricité. Une sensibilité, pas des futurs.
3. **Réseau et taxes** : série centrale de chaque jeu, 2030 et 2040, CO₂ de l'ETS2 ; le site paie en plus le TURPE 7
   HTA (part énergie par plage, part puissance), le réseau du gaz et les taxes hors TVA (Eurostat 2025). Les
   configurations électriques sont calculées sous les deux options du TURPE (courte et longue utilisation).

    python E_vapeur/grid.py            # ≈ 12 min sur un portable récent (HiGHS)
    python E_vapeur/grid.py --rapide   # séries centrales 2030, une résolution, ≈ 30 s : contrôle d'installation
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
from pommes_cases import prices
from pommes_cases.results import write_results

JEUX = ["tyndp2024", "tyndp2026", "etage1_tyndp2026", "fos_sur_mer"]
ANNEES = (2030, 2040)
GAZ = (15, 20, 25, 30, 35, 40, 45, 50, 55, 60, 65)
MAX_SITES = 25


def autres_series(jeu: str, annee: int) -> list[M.Serie]:
    """Les séries françaises du jeu pour l'année, sauf la centrale (et sauf le jeu POMMES, traité à part)."""
    if jeu == "etage1_tyndp2026":
        return []
    c = M.central(jeu, annee)
    df = prices.read_set(jeu)
    sel = df[(df.zone == "FR") & (df.annee == annee)][["scenario", "meteo"]].drop_duplicates()
    return [M.Serie(jeu, sc, annee, m) for sc, m in sorted(sel.itertuples(index=False)) if (sc, m) != (c.scenario, c.meteo)]


def sites_verdict(jeu: str, annee: int) -> list[M.Site]:
    c, ets2 = M.central(jeu, annee), M.V("co2_ets2")
    sites = M.sites_configs(c, "central|", co2=ets2, famille="verdict")
    sites += M.sites_configs(c, "central_co2_scenario|", famille="verdict")
    sites += M.sites_configs(c, "central_co2_0|", co2=0.0, famille="verdict")
    sites += M.sites_configs(c, "central_stockage_bas|", ("electrique_stockage", "hybride_stockage"), co2=ets2,
                             stockage="bas", famille="verdict")
    for i, s in enumerate(autres_series(jeu, annee)):
        sites += M.sites_configs(s, f"autre{i}|", co2=ets2, famille="verdict")
    return sites


def sites_gaz(annee: int) -> list[M.Site]:
    meteo = prices.price_sets()["etage1_tyndp2026"].default_meteo(annee)
    return [site for g in GAZ for site in M.sites_configs(
        M.Serie("etage1_tyndp2026", f"tyndp_g{g}-d1000", annee, meteo), f"g{g}|", co2=M.V("co2_ets2"),
        famille="gaz")]


def sites_reseau(annee: int) -> list[M.Site]:
    """Série centrale de chaque jeu, CO₂ de l'ETS2, réseau et taxes : le gaz seul une fois (il n'a pas d'option
    du TURPE), les configurations électriques sous les deux options."""
    sites = []
    for jeu in JEUX:
        c = M.central(jeu, annee)
        for opt in ("CU", "LU"):
            configs = tuple(k for k in M.CONFIGS if opt == "CU" or k != "gaz")
            sites += M.sites_configs(c, "reseau|", configs, co2=M.V("co2_ets2"), famille="reseau", reseau=opt)
    return sites


def par_paquets(sites: list[M.Site]) -> list[list[M.Site]]:
    n = -(-len(sites) // MAX_SITES)
    k = -(-len(sites) // n)
    return [sites[i:i + k] for i in range(0, len(sites), k)]


def main(rapide: bool = False) -> None:
    logging.disable(logging.WARNING)  # pommes signale chaque paramètre laissé à sa valeur par défaut
    t0 = time.perf_counter()
    lots = []  # (identifiant, sites)
    if rapide:
        lots.append(("rapide_2030", [s for j in JEUX for s in M.sites_configs(
            M.central(j, 2030), f"{j}|", co2=M.V("co2_ets2"), famille="verdict")]))
    else:
        for jeu in JEUX:
            for annee in ANNEES:
                for i, p in enumerate(par_paquets(sites_verdict(jeu, annee)), start=1):
                    lots.append((f"verdict_{jeu}_{annee}_{i}", p))
        for annee in ANNEES:
            for i, p in enumerate(par_paquets(sites_gaz(annee)), start=1):
                lots.append((f"gaz_{annee}_{i}", p))
        for annee in ANNEES:
            for i, p in enumerate(par_paquets(sites_reseau(annee)), start=1):
                lots.append((f"reseau_{annee}_{i}", p))
    rows, solves = [], []
    for k, (ident, sites) in enumerate(lots, start=1):
        for s in sites:  # l'étiquette du site, sans la configuration : le groupe de comparaison
            s.infos["groupe"] = s.nom.rsplit("|", 1)[0]
            s.nom = f"{k:02d}|{s.nom}|{s.config}|{s.reseau or '-'}|{s.serie.scenario}|{s.serie.meteo}"
        df, t = M.resoudre(sites)
        rows.append(df)
        solves.append({"id": ident, "sites": len(sites), **t})
        print(f"{k}/{len(lots)} {ident} : {len(sites)} sites, {t['resolution_s']:.0f} s", flush=True)
    res = pd.concat(rows, ignore_index=True).drop(columns="site")
    central = {(j, a): (M.central(j, a).scenario, M.central(j, a).meteo) for j in JEUX for a in ANNEES}
    res["central"] = [central.get((r.jeu, r.annee)) == (r.scenario, r.meteo) for r in res.itertuples()]
    out = M.ICI / ("results_rapide.json" if rapide else "results.json")
    jeux = prices.price_sets()
    write_results(out, {"sites": res.to_dict("records")}, solves, solveur="HiGHS", rapide=rapide,
                  jeux={j: {"titre": jeux[j].meta.get("titre"), "licence": jeux[j].meta.get("licence"),
                            "attribution": jeux[j].meta.get("attribution"), "sha256": jeux[j].sha256[:12]} for j in JEUX},
                  demande_mwh=float(M.demande().sum()),
                  versions={"pommes": version("pommes"), "pommes_craft": version("pommes_craft"),
                            "linopy": version("linopy"), "highspy": version("highspy")},
                  empreintes={f: hashlib.sha256((M.ICI / f).read_bytes()).hexdigest()[:12]
                              for f in ("model.py", "grid.py", "hypotheses.yaml")})
    print(f"{out.name} : {len(solves)} résolutions, {len(res)} sites, {time.perf_counter() - t0:.0f} s")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--rapide", action="store_true", help="séries centrales 2030 seulement (contrôle d'installation)")
    sys.exit(main(ap.parse_args().rapide))
