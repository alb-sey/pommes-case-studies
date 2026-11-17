"""Cas K — construit ``page.html``, la page « jouer » : un fichier autonome (JS pur, données embarquées, FR/EN
par ``?lang=en``) qui s'ouvre hors ligne. Les boutons ne recalculent rien : ils lisent ``results.json`` (``grid.py``).

    python K_acierie_dri/build_page.py            # results.json → page.html
    python K_acierie_dri/build_page.py --rapide   # results_rapide.json → page_rapide.html (contrôle)
"""

from __future__ import annotations

import sys

import model as M
from pommes_cases.card import load_card
from pommes_cases.page import meta, render_page
from pommes_cases.results import read_results

COLONNES = ("jeu", "scenario", "annee", "meteo", "config", "electrolyseur", "rampe", "reservoir", "famille", "central",
            "gaz", "co2", "seuil_h2", "cout_t", "valeur_flex", "electrolyseur_mw_e", "reservoir_mwh", "reservoir_h",
            "part_h2", "part_gaz", "part_captage", "facteur_charge", "prix_paye_h2", "prix_moyen", "heures_tout_h2",
            "heures_sans_h2", "heures_mixtes", "heures_sous_seuil", "bascules", "emissions_t", "h2_par_decile",
            "fenetre_debut", "fenetre_prix", "fenetre_h2", "fenetre_captage", "fenetre_electrolyseur")


def main(rapide: bool = False) -> None:
    res = read_results(M.ICI / ("results_rapide.json" if rapide else "results.json"))
    carte = load_card(M.ICI / "card.yaml")
    data = {
        "meta": {**res["meta"], **meta(M.ICI)} | {"commit_grille": res["meta"]["commit"],
                                                  "co2_variantes": list(M.H.value("co2_variantes"))},
        "perimetre": M.H.perimetre,
        "hyp": M.H.table(),
        "pistes": carte["pistes_mini_projet"],
        "tables": {"sites": [{k: r.get(k) for k in COLONNES if k in r} for r in res["tables"]["sites"]]},
    }
    out = M.ICI / ("page_rapide.html" if rapide else "page.html")
    size = render_page(M.ICI / "page_modele.html", data, out)
    print(f"{out.name} : {size / 1e3:.0f} ko")


if __name__ == "__main__":
    main("--rapide" in sys.argv)
