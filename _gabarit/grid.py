"""Cas X — la grille (30 résolutions au plus) → ``results.json``.  ``python _gabarit/grid.py``"""

from __future__ import annotations

import logging

import model as M
from pommes_cases.results import write_results

POINTS = [("tyndp2026", "NT+", 2030), ("tyndp2024", "NT", 2030)]

if __name__ == "__main__":
    logging.disable(logging.WARNING)  # pommes signale chaque paramètre laissé à sa valeur par défaut
    rows = [M.run(*pt) for pt in POINTS]
    solves = [{"id": f"{r['jeu']}_{r['annee']}", **{k: r[k] for k in ("construction_s", "resolution_s")}} for r in rows]
    write_results(M.ICI / "results.json", {"points": rows}, solves, solveur="HiGHS")
    print(f"results.json : {len(solves)} résolutions")
