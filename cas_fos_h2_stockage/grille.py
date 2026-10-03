"""Grilles du modèle réduit (LP horaire, HiGHS) pour les figures et la page « jouer ».

* `stockage` — obligation de 100 % : valeur de la cavité selon le CAPEX de l'électrolyseur, le prix du gaz, le
  volume d'hydrogène demandé et le plafond de la cavité, pour chacune des 11 années climatiques ;
* `hybride` — coût du hub selon la part électrolytique imposée (0 → 100 %), avec et sans cavité, aux trois
  CAPEX que la modélisation pommes a résolus, pour chacune des 11 années et trois prix du gaz.

Reprend là où il s'est arrêté (les points déjà calculés sont relus). Environ 10 s par LP sous HiGHS, 3 s sous Gurobi.
Usage : `python grille.py [stockage|hybride] [--workers 12] [--solveur highs|gurobi]`.
"""
from __future__ import annotations

import argparse
import itertools
import os
import time
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path

import pandas as pd

import fos_case as fc

SORTIES = fc.ICI / "results"
CAPEX_BALAYAGE = (200.0, 400.0, 700.0, 1000.0, 1350.0, 1700.0, 2000.0)   # €/kW_e, rendement 0,68
DEMANDES_KT = (25.0, 50.0, round(fc.kt_par_an(fc.DEMANDE_FOS_MW), 2), 150.0,
               round(fc.kt_par_an(fc.DEMANDE_AVEC_ACIERIE_MW), 2))        # kt/an ; 83,49 = Fos ; 287,5 = avec aciérie
VOLUMES_GWH = (100.0, 200.0, 400.0)
#: Parts électrolytiques imposées ; 1 − 43/317,7 = 0,8647 : plus de reformeur, le chlore reste.
SANS_REFORMEUR = round(1 - fc.CHLORE_MW / fc.DEMANDE_FOS_MW, 4)
PARTS = (0.0, 0.15, 0.3, 0.45, 0.6, 0.7, 0.75, 0.8, SANS_REFORMEUR, 0.9, 0.95, 1.0)


def points(grille: str) -> list[dict]:
    if grille == "stockage":
        return [dict(capex=c, rendement=0.68, demande_kt=d, volume_max_gwh=v, gaz=g, annee=a)
                for c, d, v, g, a in itertools.product(CAPEX_BALAYAGE, DEMANDES_KT, VOLUMES_GWH, fc.GAZ, fc.ANNEES)]
    return [dict(niveau=n, part_min=f, avec_cavite=cav, gaz=g, annee=a)
            for n, f, cav, g, a in itertools.product(fc.NIVEAUX, PARTS, (False, True), fc.GAZ, fc.ANNEES)]


def cle(pt: dict) -> tuple:
    return tuple(sorted(pt.items()))


def calcule(grille: str, pt: dict, solveur: str = "highs") -> dict:
    """Un point de grille ; si le solveur échoue (HiGHS rend parfois un statut « inconnu »), le même LP sous l'autre."""
    os.environ.setdefault("GRB_LICENSE_FILE", str(Path.home() / "Documents/Gurobi/gurobi.lic"))
    try:
        return _calcule(grille, pt, solveur)
    except RuntimeError as e:
        autre = "gurobi" if solveur == "highs" else "highs"
        r = _calcule(grille, pt, autre)
        r["remarque"] = f"{solveur} : {str(e)[:80]}"
        return r


def _calcule(grille: str, pt: dict, solveur: str) -> dict:
    t0 = time.time()
    p = fc.prix(pt["annee"], pt["gaz"])
    if grille == "stockage":
        par = fc.parametres(pt["capex"], pt["rendement"], demande_mw=fc.mw_depuis_kt(pt["demande_kt"]),
                            volume_max_gwh=pt["volume_max_gwh"])
        r = fc.valeur_stockage(p, par, methode="lp", solveur=solveur)
        s = fc.valeur_stockage(p, par, methode="simplifie")
        out = {**r, "simplifie_eur_par_kg": s["valeur_eur_par_kg"], "simplifie_part_cout": s["part_cout"]}
    else:
        capex, eta = fc.NIVEAUX[pt["niveau"]]
        par = fc.parametres(capex, eta, part_min=pt["part_min"], gaz=pt["gaz"])
        s = fc.systeme(p, par, avec_cavite=pt["avec_cavite"], solveur=solveur)
        out = {"cout_meur_an": s.cout_meur_an, "cout_hors_taxe_meur_an": s.cout_hors_taxe_meur_an,
               "taxe_meur_an": s.taxe_meur_an, "emissions_kt": s.emissions_kt,
               "part_electrolytique": s.part_electrolytique, "electrolyseur_mw_e": s.electrolyseur_mw_e,
               "cavite_gwh": s.cavite_gwh}
    return {**pt, **out, "solveur": solveur, "temps_s": time.time() - t0}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("grille", choices=("stockage", "hybride"))
    ap.add_argument("--workers", type=int, default=12)
    ap.add_argument("--solveur", choices=("highs", "gurobi"), default="highs",
                    help="gurobi : ≈ 4 fois plus rapide, licence requise ; mêmes optima à 1e-6 près")
    a = ap.parse_args()
    SORTIES.mkdir(exist_ok=True)
    fichier = SORTIES / f"grille_{a.grille}.parquet"
    faits = pd.read_parquet(fichier).to_dict("records") if fichier.exists() else []
    for r in faits:
        r.setdefault("solveur", "highs")                 # points calculés avant l'option --solveur
    connus = {cle({k: r[k] for k in points(a.grille)[0]}) for r in faits}
    reste = [pt for pt in points(a.grille) if cle(pt) not in connus]
    print(f"{a.grille} : {len(faits)} faits, {len(reste)} à calculer", flush=True)
    t0, n = time.time(), 0
    with ProcessPoolExecutor(a.workers) as ex:
        futs = [ex.submit(calcule, a.grille, pt, a.solveur) for pt in reste]
        for f in as_completed(futs):
            try:
                faits.append(f.result())
            except Exception as e:                       # noté et sauté : la grille relancée le reprendra
                print(f"échec : {e}", flush=True)
            n += 1
            if n % 50 == 0 or n == len(reste):
                pd.DataFrame(faits).to_parquet(fichier, index=False)
                print(f"{n}/{len(reste)} en {time.time() - t0:.0f} s", flush=True)
    pd.DataFrame(faits).to_parquet(fichier, index=False)


if __name__ == "__main__":
    main()
