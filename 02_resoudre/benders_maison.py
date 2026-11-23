"""Corrigé de l'ouverture : son propre Benders, en une trentaine de lignes (linopy et HiGHS).

Essayez d'abord de l'écrire vous-même : `model.sous_problemes` et `model.evaluer` sont fournis ; il reste le problème
maître et la boucle. Changer de critère (la pire année au lieu de la moyenne), c'est changer trois lignes du maître.

    python 02_resoudre/benders_maison.py 1 B          # une année météo, futur B (≈ 25 s)
    python 02_resoudre/benders_maison.py 3 A pire     # trois années, contre la pire
"""

import importlib.util
import logging
import sys
import time
from pathlib import Path

import linopy
import pandas as pd

logging.disable(logging.WARNING)


def _charger_modele():
    """Le model.py de ce dossier, chargé par son chemin (un autre cas peut avoir déjà importé un « model »)."""
    if "model_cas_2" not in sys.modules:
        spec = importlib.util.spec_from_file_location("model_cas_2", Path(__file__).resolve().parent / "model.py")
        mod = importlib.util.module_from_spec(spec)
        sys.modules["model_cas_2"] = mod
        spec.loader.exec_module(mod)
    return sys.modules["model_cas_2"]


M = _charger_modele()


def benders_maison(ws, futur="A", critere="moyenne", tol=1e-4, max_iter=100, verbeux=True):
    subs = M.sous_problemes(ws, futur)                       # un programme par année, capacités fixées
    maitre = linopy.Model()
    bornes = {"turbine": 30_000.0, "batteries_mw": 30_000.0, "batteries_mwh": 200_000.0}
    x = {k: maitre.add_variables(lower=0, upper=b, name=k) for k, b in bornes.items()}
    theta = maitre.add_variables(lower=0, coords=[pd.Index(ws, name="annee")], name="theta")   # coût de chaque année
    if critere == "pire":
        z = maitre.add_variables(name="z")
        maitre.add_constraints(z - theta >= 0, name="pire")
        maitre.add_objective(len(ws) * z)
    else:
        maitre.add_objective(theta.sum())
    xb = {k: 0.0 for k in bornes}                           # premier plan : rien de nouveau
    haut, meilleur, histo, t0 = float("inf"), xb, [], time.perf_counter()
    for it in range(1, max_iter + 1):
        vals = {w: M.evaluer(subs[w], xb) for w in ws}      # coût de chaque année et ses pentes au plan xb
        c = [v[0] for v in vals.values()]
        cout_xb = sum(c) if critere == "moyenne" else len(ws) * max(c)
        if cout_xb < haut:                                  # le meilleur plan évalué : la borne supérieure
            haut, meilleur = cout_xb, dict(xb)
        for w, (cout, pente) in vals.items():                # une coupe par année
            maitre.add_constraints(theta.sel(annee=w) - sum(pente[k] * x[k] for k in bornes)
                                   >= cout - sum(pente[k] * xb[k] for k in bornes), name=f"coupe_{w}_{it}")
        maitre.solve(solver_name="highs", output_flag=False)
        bas, xb = maitre.objective.value, {k: float(v.solution) for k, v in x.items()}
        histo.append({"iteration": it, "borne_inf_meur": bas, "borne_sup_meur": haut, **xb})
        if verbeux:
            print(f"{it:3d}  turbine {xb['turbine'] / 1e3:6.2f} GW  batteries {xb['batteries_mw'] / 1e3:5.2f} GW "
                  f"{xb['batteries_mwh'] / 1e3:6.2f} GWh   bornes {bas:10.1f} {haut:10.1f} M€")
        if haut - bas <= tol * haut:
            break
    # la décision rendue est le meilleur plan évalué (son coût est la borne supérieure), pas le dernier point du maître
    return {"iterations": it, "temps_s": time.perf_counter() - t0, "borne_inf_meur": bas, "borne_sup_meur": haut,
            "turbine_gw": meilleur["turbine"] / 1e3, "batteries_gw": meilleur["batteries_mw"] / 1e3,
            "batteries_gwh": meilleur["batteries_mwh"] / 1e3, "historique": histo}


if __name__ == "__main__":
    k = int(sys.argv[1]) if len(sys.argv) > 1 else 1
    futur = sys.argv[2] if len(sys.argv) > 2 else "A"
    critere = sys.argv[3] if len(sys.argv) > 3 else "moyenne"
    r = benders_maison(M.annees_meteo(k), futur, critere)
    print({c: v for c, v in r.items() if c != "historique"})
