"""Cas C — construit ``page.html``, la page « jouer » : un fichier autonome (JS pur, données embarquées, FR/EN
par ``?lang=en``) qui s'ouvre hors ligne. Les boutons ne recalculent rien : ils lisent ``results.json`` (``grid.py``).

    python C_thermosensibilite/build_page.py            # results.json → page.html
    python C_thermosensibilite/build_page.py --rapide   # results_rapide.json → page_rapide.html (contrôle)
"""

from __future__ import annotations

import sys

import model as M
from pommes_cases.page import meta, render_page
from pommes_cases.results import read_results

COLONNES = ("ws", "part", "voisins", "pac_twh", "pac_pointe_gw", "pointe_demande_gw", "defaillance_gwh", "defaillance_max_gw",
            "heures_defaillance", "cout_pointe_meur", "cout_par_mwh_pac", "surcout_exploitation_meur", "pointe_manquante_gw",
            "prix_moyen", "prix_hiver", "prix_pac", "co2_mt", "gaz_fioul_twh", "import_twh", "t_min", "t_hiver", "h_sous_m5",
            "eolien_hiver")


def main(rapide: bool = False) -> None:
    res = read_results(M.ICI / ("results_rapide.json" if rapide else "results.json"))
    t = res["tables"]
    data = {
        "meta": {**res["meta"], **meta(M.ICI)} | {"commit_grille": res["meta"]["commit"]},
        "perimetre": M.H.perimetre,
        "hyp": M.H.table(),
        "tables": {"ws": [{k: r.get(k) for k in COLONNES} for r in t["ws"]], "extraits": t["extraits"],
                   "validation": t["validation"], "prix_reference": t["prix_reference"], "regression": t["regression"]},
    }
    out = M.ICI / ("page_rapide.html" if rapide else "page.html")
    size = render_page(M.ICI / "page_modele.html", data, out)
    print(f"{out.name} : {size / 1e3:.0f} ko")


if __name__ == "__main__":
    main("--rapide" in sys.argv)
