"""Cas I — la grille : toutes les résolutions dont la page et le notebook ont besoin → ``results.json``.

Six familles, 22 résolutions (le plafond d'une grille est 30) :

1. **L'origine du CO₂** (``co2``) : 2030 et 2040, série centrale de chaque jeu, usine de base (ruban, sans règle) avec
   CO₂ biogénique acheté, CO₂ de cimenterie acheté, ou captage dans l'air (DAC) sur place avec un réservoir tampon.
2. **Les heures de fonctionnement** (``heures``) : 2030, série centrale de chaque jeu, livraison annuelle fixe et
   facteur de charge minimal imposé à la synthèse (libre, 75, 50, 25 % ; CO₂ de cimenterie, sans règle).
3. **La règle RFNBO** (``regle``) : 2030, série centrale de chaque jeu, corrélation mensuelle et horaire (code repris
   du cas D), CO₂ de cimenterie, usine en ruban. En 2040, la règle horaire seule.
4. **L'année météo** (``meteo``) : TYNDP 2026 NT+ 2030, ses deux autres scénarios météo publiés, base et horaire.

    python I_e_kerosene/grid.py --workers 6   # ≈ 20 min avec 6 cœurs (HiGHS est mono-cœur : un lot par cœur)
    python I_e_kerosene/grid.py --rapide      # TYNDP 2026 2030, quatre configurations : contrôle d'installation
"""

from __future__ import annotations

import argparse
import hashlib
import logging
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from importlib.metadata import version

import pandas as pd

import model as M
from pommes_cases import prices
from pommes_cases.results import write_results

JEUX = ["tyndp2024", "tyndp2026", "etage1_tyndp2026", "fos_sur_mer"]
HEURES = ("libre", "h75", "h50", "h25")


def lots(rapide: bool = False) -> list[tuple[str, list[M.Site]]]:
    if rapide:
        c = M.central("tyndp2026", 2030)
        return [("rapide", M.sites_configs(c, "central|", ("base", "libre", "h50", "rfnbo_horaire")) +
                 [M.Site("central|base|dac", "base", c, co2="dac")])]
    out = []
    for a in (2030, 2040):
        for jeu in JEUX:
            c = M.central(jeu, a)
            out.append((f"{a}_co2_{jeu}", [s for o in M.ORIGINES_CO2
                        for s in M.sites_configs(c, f"{o}|", ("base",), co2=o, famille="co2")]))
    for jeu in JEUX:
        c = M.central(jeu, 2030)
        out.append((f"2030_heures_{jeu}", M.sites_configs(c, "central|", HEURES, famille="heures")))
    for jeu in JEUX:
        c = M.central(jeu, 2030)
        out.append((f"2030_regle_{jeu}", M.sites_configs(c, "central|", ("rfnbo_mensuelle", "rfnbo_horaire"),
                                                           famille="regle")))
    for jeu in JEUX:
        c = M.central(jeu, 2040)
        out.append((f"2040_regle_{jeu}", M.sites_configs(c, "central|", ("rfnbo_horaire",), famille="regle")))
    c = M.central("tyndp2026", 2030)
    autres = [w for w in prices.price_sets()["tyndp2026"].meta["poids_meteo"]["2030"] if w != c.meteo]
    for w in autres:
        out.append((f"2030_meteo_{w}", M.sites_configs(
            M.Serie("tyndp2026", "NT+", 2030, w), f"meteo_{w}|", ("base", "rfnbo_horaire"), famille="meteo")))
    return out


def _poids(sites: list[M.Site]) -> int:
    """Durée attendue d'un lot (les sites à règle dominent) : les plus longs partent en premier."""
    return sum(10 if s.regle else 1 for s in sites)


def _un_lot(k: int, ident: str, sites: list[M.Site]) -> tuple[pd.DataFrame, dict]:
    logging.disable(logging.WARNING)  # pommes signale chaque paramètre laissé à sa valeur par défaut
    for s in sites:
        s.infos["groupe"] = s.nom.rsplit("|", 1)[0]
        s.nom = f"{k:02d}|{s.nom}|{s.config}|{s.co2}|{s.serie.jeu}|{s.serie.meteo}"
    df, t = M.resoudre(sites)
    return df, {"id": ident, "sites": len(sites), **t}


def main(rapide: bool = False, workers: int = 1) -> None:
    t0 = time.perf_counter()
    todo = lots(rapide)
    ordre = sorted(range(len(todo)), key=lambda i: -_poids(todo[i][1]))
    with ProcessPoolExecutor(workers) as ex:  # chaque résolution HiGHS est mono-cœur : les lots vont en parallèle
        futs = {i: ex.submit(_un_lot, i + 1, *todo[i]) for i in ordre}
        rows, solves = [], []
        for n, i in enumerate(range(len(todo)), start=1):  # résultats dans l'ordre de la grille
            df, info = futs[i].result()
            rows.append(df)
            solves.append(info)
            print(f"{n}/{len(todo)} {info['id']} : {info['sites']} sites, {info['resolution_s']:.0f} s "
                  f"({time.perf_counter() - t0:.0f} s en tout)", flush=True)
    res = pd.concat(rows, ignore_index=True).drop(columns="site")
    out = M.ICI / ("results_rapide.json" if rapide else "results.json")
    jeux = prices.price_sets()
    write_results(out, {"sites": res.to_dict("records")}, solves, solveur="HiGHS", rapide=rapide,
                  versions={"pommes": version("pommes"), "pommes_craft": version("pommes_craft"),
                            "linopy": version("linopy"), "highspy": version("highspy")},
                  jeux={j: {"titre": jeux[j].meta.get("titre"), "licence": jeux[j].meta.get("licence"),
                            "attribution": jeux[j].meta.get("attribution"), "sha256": jeux[j].sha256[:12]} for j in JEUX},
                  demande_kt=float(M.V("demande_kt")), demande_t_h=M.demande_t_h(),
                  h2_mwh_par_t=M.h2_mwh_par_t(), densite_kerosene=float(M.V("densite_kerosene")),
                  prix_co2={o: M.prix_co2(o) for o in M.ORIGINES_CO2},
                  empreintes={f: hashlib.sha256((M.ICI / f).read_bytes()).hexdigest()[:12]
                              for f in ("model.py", "grid.py", "hypotheses.yaml")})
    print(f"{out.name} : {len(solves)} résolutions, {len(res)} sites, {time.perf_counter() - t0:.0f} s")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--rapide", action="store_true", help="TYNDP 2026 2030, quatre configurations (contrôle d'installation)")
    ap.add_argument("--workers", type=int, default=4, help="résolutions menées en parallèle (une par cœur)")
    a = ap.parse_args()
    sys.exit(main(a.rapide, a.workers))
