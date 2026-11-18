"""Cas E — construit ``page.html``, la page « jouer » : un fichier autonome (JS pur, données embarquées, FR/EN
par ``?lang=en``) qui s'ouvre hors ligne. Les boutons ne recalculent rien : ils lisent ``results.json`` (``grid.py``).
Le pied de page reprend les versions de pommes et de pommes_craft qui ont calculé la grille (``meta.versions``).

    python E_vapeur/build_page.py            # results.json → page.html
    python E_vapeur/build_page.py --rapide   # results_rapide.json → page_rapide.html (contrôle)
"""

from __future__ import annotations

import sys

import model as M
from pommes_cases.page import meta, render_page
from pommes_cases.results import read_results

COLONNES = ("jeu", "scenario", "annee", "meteo", "config", "groupe", "famille", "central", "gaz", "co2", "cout_vapeur",
            "cout_keur", "gaz_mw", "elec_mw", "stockage_mwh", "part_electrique", "emissions_t", "reseau",
            "reseau_taxes_keur")


def main(rapide: bool = False) -> None:
    res = read_results(M.ICI / ("results_rapide.json" if rapide else "results.json"))
    data = {
        "meta": {**res["meta"], **meta(M.ICI)} | {"commit_grille": res["meta"]["commit"]},
        "perimetre": M.H.perimetre,
        "hyp": M.H.table(),
        # valeurs que les textes de la page citent, lues dans hypotheses.yaml (€/kWh pour le stockage)
        "vals": {"co2_ets2": M.V("co2_ets2"), "sto_invest": round(M.V("sto_invest") / 1e3),
                 "sto_invest_bas": round(M.V("sto_invest_bas") / 1e3)},
        "tables": {"sites": [{k: r.get(k) for k in COLONNES} for r in res["tables"]["sites"]]},
    }
    out = M.ICI / ("page_rapide.html" if rapide else "page.html")
    size = render_page(M.ICI / "page_modele.html", data, out)
    print(f"{out.name} : {size / 1e3:.0f} ko")


if __name__ == "__main__":
    main("--rapide" in sys.argv)
