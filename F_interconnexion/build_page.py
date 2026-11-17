"""Cas F — construit ``page.html``, la page « jouer » : un fichier autonome (JS pur, données embarquées, FR/EN
par ``?lang=en``) qui s'ouvre hors ligne. Les boutons ne recalculent rien : ils lisent ``results.json`` (``grid.py``)
et ``calage.json`` (``calage.py``).

    python F_interconnexion/build_page.py            # results.json → page.html
    python F_interconnexion/build_page.py --rapide   # results_rapide.json → page_rapide.html (contrôle)
"""

from __future__ import annotations

import json
import sys

import model as M
from pommes_cases.page import meta, render_page
from pommes_cases.results import read_results

LIGNES = ("config", "frontiere", "delta_gw", "gain", "premier_ordre", "cout_ligne", "prix_FR", "prix_ES", "prix_DE",
          "rente_mw_FRES", "rente_mw_FRDE", "rente_realisee_FRES", "rente_realisee_FRDE", "flux_FRES_twh", "flux_FRDE_twh")
MONOTONES = ("monotone_FR", "monotone_ES", "monotone_DE")
JEUX = ("jeu", "scenario", "annee", "meteo", "frontiere", "central", "prix_FR", "prix_X", "rente_mw", "rente_mw_export",
        "rente_mw_import")


def main(rapide: bool = False) -> None:
    res = read_results(M.ICI / ("results_rapide.json" if rapide else "results.json"))
    t = res["tables"]
    # monotones : seulement pour les courbes de la section 3 (référence et +6 GW)
    lignes = [{k: r.get(k) for k in LIGNES} | ({k: r.get(k) for k in MONOTONES}
                                                if (not r["frontiere"] and r["config"] == "europe") or r["delta_gw"] == 6 else {})
              for r in t["lignes"]]
    cal = M.ICI / "calage.json"
    data = {
        "meta": {**res["meta"], **meta(M.ICI)} | {"commit_grille": res["meta"]["commit"]},
        "perimetre": M.H.perimetre,
        "hyp": M.H.table(),
        "tables": {"lignes": lignes, "jeux": [{k: r.get(k) for k in JEUX} for r in t["jeux"]]},
        "calage": json.loads(cal.read_text(encoding="utf-8")) if cal.exists() else None,
    }
    out = M.ICI / ("page_rapide.html" if rapide else "page.html")
    size = render_page(M.ICI / "page_modele.html", data, out)
    print(f"{out.name} : {size / 1e3:.0f} ko")


if __name__ == "__main__":
    main("--rapide" in sys.argv)
