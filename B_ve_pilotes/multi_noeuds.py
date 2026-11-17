"""Cas B, variante multi-nœuds : la flotte française face à des voisins modélisés → ``multi_noeuds.json``.

La grille du cas B met la flotte dans la France de 2035 avec ses voisins résumés par leur prix horaire et une pente
(``pommes_cases.systeme_fr``). Ici, les mêmes voitures (flotte du TYNDP 2026, naturelle ou pilotée) entrent dans le
multi-nœuds du cas F (``pommes_cases.europe`` : la France et ses six voisins modélisés, trois années météo de 2035) : la
recharge française du TYNDP est retirée de la demande et remplacée par la flotte. Les voisins réagissent cette fois par
leur propre parc. Cinq résolutions (0, 16,6 et 33 millions de voitures), ≈ 13 min ; hors de la grille du cas (ses
30 résolutions sont celles de ``grid.py``).

    python B_ve_pilotes/multi_noeuds.py
"""

from __future__ import annotations

import json
import logging
import time

import numpy as np

import model as M
from pommes_cases import europe as E
from pommes_cases.solve import solve_with_extra_constraints

MILLIONS = (0.0, 16.6, 33.0)


def main() -> None:
    logging.disable(logging.WARNING)
    ws = E.ws_publies(M.ANNEE)
    rows, t0 = [], time.perf_counter()
    for n in MILLIONS:
        for pil in ((False,) if n == 0 else (False, True)):
            fl = M.flotte(M.ANNEE, n * 1e6, pil)
            m = E.modele("cas_B_eu", M.ANNEE, ws, ve=(fl, M.ANNEE))  # 0 voiture : la recharge du TYNDP est retirée aussi
            lp = solve_with_extra_constraints(m, E.hooks(m))
            pr = E.prix_zones(m, lp)
            cout = E.couts_par_annee(m, lp)
            for y, w in m.meta["ws"].items():
                p = pr["FR"][y]
                rows.append({"millions": n, "pilotee": pil, "ws": w, "cout_meur": cout[y] / 1e6,
                             "prix_moyen": float(p.mean()), "heures_prix_bas": int((p < M.PRIX_BAS).sum()),
                             **{f"prix_{z}": float(pr[z][y].mean()) for z in ("DE", "ES", "BE", "IT")},
                             "resolution_s": m.solve_times["resolution_s"]})
            print(f"{n:g} M, {'pilotée' if pil else 'naturelle'} : {m.solve_times['resolution_s']:.0f} s", flush=True)
    ref = {(r["ws"], r["millions"]): r["cout_meur"] for r in rows if not r["pilotee"]}
    for r in rows:
        r["gain_vehicule"] = ((ref[(r["ws"], r["millions"])] - r["cout_meur"]) * 1e6 / (r["millions"] * 1e6)
                              if r["pilotee"] and r["millions"] else None)
    out = {"date": time.strftime("%Y-%m-%d"), "annee": M.ANNEE, "ws": ws, "temps_s": round(time.perf_counter() - t0),
           "lignes": rows}
    (M.ICI / "multi_noeuds.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    import pandas as pd
    d = pd.DataFrame(rows)
    print(d.groupby(["millions", "pilotee"])[["heures_prix_bas", "prix_moyen", "gain_vehicule", "prix_DE", "prix_ES"]]
          .mean().round(1).to_string())


if __name__ == "__main__":
    main()
