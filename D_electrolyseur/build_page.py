"""Cas D — construit ``page.html``, la page « jouer » : un fichier autonome (JS pur, données embarquées, FR/EN
par ``?lang=en``) qui s'ouvre hors ligne. Les boutons ne recalculent rien : ils lisent ``results.json`` (``grid.py``),
dont le pied de page reprend aussi les versions de pommes et de pommes_craft qui ont calculé la grille.

    python D_electrolyseur/build_page.py            # results.json → page.html
    python D_electrolyseur/build_page.py --rapide   # results_rapide.json → page_rapide.html (contrôle)
"""

from __future__ import annotations

import sys

import model as M
from pommes_cases.page import meta, render_page
from pommes_cases.results import read_results

COLONNES = ("jeu", "scenario", "annee", "meteo", "config", "groupe", "famille", "capex", "regle", "cout_kg",
            "cout_meur",
            "electrolyseur_mw_e", "reformeur_mw", "reservoir_mwh", "cavite_mwh", "pv_mw", "eolien_mw",
            "part_electrolytique", "part_rfnbo", "part_exigee", "facteur_charge", "emissions_kt", "heures_prix_bas",
            "seuil_prix_bas", "ppa_max", "ppa_sur_conso", "heures_plafonnees")


def main(rapide: bool = False) -> None:
    res = read_results(M.ICI / ("results_rapide.json" if rapide else "results.json"))
    data = {
        "meta": {**res["meta"], **meta(M.ICI), "smr_fixe_mw_an": float(M.V("smr_fixe"))} | {"commit_grille": res["meta"]["commit"]},
        "perimetre": M.H.perimetre,
        "hyp": M.H.table(),
        "tables": {"sites": [{k: r.get(k) for k in COLONNES} for r in res["tables"]["sites"]]},
    }
    out = M.ICI / ("page_rapide.html" if rapide else "page.html")
    size = render_page(M.ICI / "page_modele.html", data, out)
    print(f"{out.name} : {size / 1e3:.0f} ko")


if __name__ == "__main__":
    main("--rapide" in sys.argv)
