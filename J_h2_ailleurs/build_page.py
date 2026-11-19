"""Cas J — construit ``page.html``, la page « jouer » : un fichier autonome (JS pur, données embarquées, FR/EN
par ``?lang=en``) qui s'ouvre hors ligne. Les boutons ne recalculent rien : ils lisent ``results.json`` (``grid.py``).

    python J_h2_ailleurs/build_page.py            # results.json → page.html
    python J_h2_ailleurs/build_page.py --rapide   # results_rapide.json → page_rapide.html (contrôle)
"""

from __future__ import annotations

import sys

import model as M
from pommes_cases.card import load_card
from pommes_cases.page import meta, render_page
from pommes_cases.results import read_results

POSTES = ("electrolyseur", "pv", "eolien", "batterie", "reservoir", "four", "stock_fer")  # postes de coût
COLONNES = ("site", "meteo", "produit", "techs", "wacc", "reseau", "four", "famille", "cout",
            *(f"{a}_{p}_u" for a in ("invest", "exploit") for p in POSTES), "pv_mw", "eolien_mw",
            "electrolyseur_mw_e", "batterie_mw", "batterie_mwh", "reservoir_h", "reservoir_t", "stock_fer_j",
            "facteur_charge_electrolyseur", "ecretement", "part_reseau", "cout_elec", "j_pv", "j_eolien",
            "j_electrolyseur", "j_reservoir")


def main(rapide: bool = False) -> None:
    res = read_results(M.ICI / ("results_rapide.json" if rapide else "results.json"))
    carte = load_card(M.ICI / "card.yaml")
    data = {
        "meta": {**res["meta"], **meta(M.ICI)} | {"commit_grille": res["meta"]["commit"],
                                                  "reseau_prix": list(M.H.value("reseau_prix")),
                                                  "conso_elec": M.V("elec_conso"),
                                                  "kg_h2_par_t": M.V("h2_par_t_dri") * M.V("kg_par_mwh")},
        "perimetre": M.H.perimetre,
        "hyp": M.H.table(),
        "pistes": carte["pistes_mini_projet"],
        "tables": {"sites": [{k: r.get(k) for k in COLONNES if k in r} for r in res["tables"]["sites"]],
                   "livraison": res["tables"]["livraison"], "fer_livre": res["tables"].get("fer_livre", [])},
    }
    out = M.ICI / ("page_rapide.html" if rapide else "page.html")
    size = render_page(M.ICI / "page_modele.html", data, out)
    print(f"{out.name} : {size / 1e3:.0f} ko")


if __name__ == "__main__":
    main("--rapide" in sys.argv)
