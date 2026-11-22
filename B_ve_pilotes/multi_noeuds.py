"""Cas B, variante multi-nœuds : la flotte française face à des voisins modélisés → ``multi_noeuds.json``.

La grille du cas B met la flotte dans la France de 2035 avec ses voisins résumés par leur prix horaire et une pente
(``pommes_cases.systeme_fr``). Ici, les mêmes voitures entrent dans le multi-nœuds du cas F (``pommes_cases.europe`` :
la France et ses six voisins modélisés) : la recharge française du TYNDP est retirée de la demande et remplacée par la
flotte. Les voisins réagissent cette fois par leur propre parc.

Comme la grille, la variante mesure le gain du pilotage **contre la recharge à l'arrivée** (mêmes voitures, mêmes
profils, même énergie) et sur le **coût = objectif complet** du solveur. Une année météo par résolution : l'objectif
valeur est alors exact par année (``E.cout_total(lp)``), sans le recouper.

Cinq configurations (0, 16,6 et 33 millions de voitures ; à 0 aucune flotte, avec la recharge du TYNDP retirée aussi),
une résolution par année météo publiée : 15 résolutions, ≈ 10 min. Le résultat est sur la page du cas
(``build_page.py`` lit ``multi_noeuds.json``).

    python B_ve_pilotes/multi_noeuds.py
"""

from __future__ import annotations

import json
import logging
import time
from importlib.metadata import version

import numpy as np

import model as M
from pommes_cases import europe as E
from pommes_cases.solve import solve_with_extra_constraints

MILLIONS = (0.0, 16.6, 33.0)
RECHARGES = ("arrivee", "pilotee")  # la référence non pilotée et la flotte pilotée ; à 0 voiture : « aucune »


def config(n: float, recharge: str):
    if n == 0:
        return M.flotte(M.ANNEE, 0.0, False)
    return M.flotte(M.ANNEE, n * 1e6, recharge == "pilotee", profil="arrivee" if recharge == "arrivee" else "tyndp")


def main() -> None:
    logging.disable(logging.WARNING)
    ws = E.ws_publies(M.ANNEE)
    rows, t0 = [], time.perf_counter()
    for n in MILLIONS:
        recharges = ("aucune",) if n == 0 else RECHARGES
        for rech in recharges:
            fl = config(n, rech)
            for w in ws:
                m = E.modele("cas_B_eu", M.ANNEE, [w], ve=(fl, M.ANNEE),
                             valeur_h2=M.V("valeur_h2"), defaillance=M.V("defaillance"))
                lp = solve_with_extra_constraints(m, E.hooks(m))
                pr = E.prix_zones(m, lp)
                p = pr["FR"][1]
                rows.append({"millions": n, "recharge": rech, "ws": w,
                             "cout_meur": E.cout_total(lp) / 1e6,
                             "prix_moyen": float(p.mean()), "heures_prix_bas": int((p < M.PRIX_BAS).sum()),
                             **{f"prix_{z}": float(pr[z][1].mean()) for z in ("DE", "ES", "BE", "IT")},
                             "resolution_s": m.solve_times["resolution_s"]})
                print(f"{n:g} M, {rech}, {w} : {m.solve_times['resolution_s']:.0f} s", flush=True)
    # gain du pilotage contre la recharge à l'arrivée, par année météo
    ref = {(r["millions"], r["ws"]): r["cout_meur"] for r in rows if r["recharge"] == "arrivee"}
    for r in rows:
        if r["recharge"] == "pilotee" and r["millions"]:
            r["gain_vehicule"] = (ref[(r["millions"], r["ws"])] - r["cout_meur"]) * 1e6 / (r["millions"] * 1e6)
        else:
            r["gain_vehicule"] = None
    out = {"date": time.strftime("%Y-%m-%d"), "annee": M.ANNEE, "ws": ws, "temps_s": round(time.perf_counter() - t0),
           "versions": {"pommes": version("pommes"), "pommes_craft": version("pommes_craft"),
                        "linopy": version("linopy"), "highspy": version("highspy")},
           "lignes": rows}
    (M.ICI / "multi_noeuds.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    import pandas as pd
    d = pd.DataFrame(rows)
    print(d.groupby(["millions", "recharge"])[["heures_prix_bas", "prix_moyen", "gain_vehicule", "prix_DE", "prix_ES"]]
          .mean().round(1).to_string())


if __name__ == "__main__":
    main()
