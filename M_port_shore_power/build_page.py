"""Cas M — construit ``page.html``, la page « jouer » : un fichier autonome (JS pur, données embarquées, FR/EN par
``?lang=en``) qui s'ouvre hors ligne. Les boutons ne recalculent rien : ils lisent ``results.json`` (``grid.py``).

    python M_port_shore_power/build_page.py            # results.json → page.html
    python M_port_shore_power/build_page.py --rapide   # results_rapide.json → page_rapide.html (contrôle)
"""

from __future__ import annotations

import sys

import model as M
from pommes_cases.card import load_card
from pommes_cases.page import meta, render_page
from pommes_cases.results import read_results


def main(rapide: bool = False) -> None:
    res = read_results(M.ICI / ("results_rapide.json" if rapide else "results.json"))
    carte = load_card(M.ICI / "card.yaml")
    data = {
        "meta": {**res["meta"], **meta(M.ICI)} | {"commit_grille": res["meta"]["commit"],
                                                  "prix_co2_central": M.V("prix_co2_central")},
        "perimetre": M.H.perimetre,
        "hyp": M.H.table(),
        "pistes": carte["pistes_mini_projet"],
        "tables": res["tables"],
    }
    if rapide:  # un seul point par port : il tient lieu de point central
        for r in data["tables"]["points"]:
            r["id"] = f"{r['port']}_co2_{int(r['prix_co2'])}"
    out = M.ICI / ("page_rapide.html" if rapide else "page.html")
    size = render_page(M.ICI / "page_modele.html", data, out)
    print(f"{out.name} : {size / 1e3:.0f} ko")


if __name__ == "__main__":
    main("--rapide" in sys.argv)
