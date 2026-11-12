"""Cas B — construit ``page.html``, la page « jouer » : un fichier autonome (JS pur, données embarquées, FR/EN
par ``?lang=en``) qui s'ouvre hors ligne. Les boutons ne recalculent rien : ils lisent ``results.json`` (``grid.py``).

    python B_ve_pilotes/build_page.py            # results.json → page.html
    python B_ve_pilotes/build_page.py --rapide   # results_rapide.json → page_rapide.html (contrôle)
"""

from __future__ import annotations

import sys

import model as M
from pommes_cases.page import meta, render_page
from pommes_cases.results import read_results

PRIX = ("jeu", "scenario", "annee", "meteo", "central", "prix_moyen", "gain", "prix_paye_naturelle", "prix_paye_pilotee",
        "heures_bas", "part_heures_bas")
FRANCE = ("ws", "millions", "pilotee", "pente", "gain_vehicule", "cout_systeme_meur", "prix_moyen", "heures_prix_bas",
          "heures_sous_20", "prix_1000h_moins_cheres", "prix_paye_ve", "pointe_totale_gw", "recharge_pointe_gw",
          "defaillance_gwh", "export_twh", "import_twh", "electrolyse_twh")


def main(rapide: bool = False) -> None:
    res = read_results(M.ICI / ("results_rapide.json" if rapide else "results.json"))
    t = res["tables"]
    data = {
        "meta": {**res["meta"], **meta(M.ICI)} | {"commit_grille": res["meta"]["commit"]},
        "perimetre": M.H.perimetre,
        "hyp": M.H.table(),
        "tables": {"prix": [{k: r.get(k) for k in PRIX} for r in t["prix"]],
                   "france": [{k: r.get(k) for k in FRANCE} for r in t["france"]],
                   "n03": [{k: r.get(k) for k in FRANCE} for r in t["n03"]]},
    }
    out = M.ICI / ("page_rapide.html" if rapide else "page.html")
    size = render_page(M.ICI / "page_modele.html", data, out)
    print(f"{out.name} : {size / 1e3:.0f} ko")


if __name__ == "__main__":
    main("--rapide" in sys.argv)
