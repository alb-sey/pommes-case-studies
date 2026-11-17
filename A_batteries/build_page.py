"""Cas A — construit ``page.html``, la page « jouer » : un fichier autonome (JS pur, données embarquées, FR/EN
par ``?lang=en``) qui s'ouvre hors ligne.

Les curseurs ne recalculent rien : ils lisent ``results.json`` (``grid.py``). Le revenu au n-ième GW est
interpolé linéairement en ``σ = s × taille`` entre les points de la grille. Le pied de page reprend les versions de
pommes et de pommes_craft qui ont calculé la grille (``meta.versions`` de ``results.json``).

    python A_batteries/build_page.py            # results.json → page.html
    python A_batteries/build_page.py --rapide   # results_rapide.json → page_rapide.html (contrôle)
"""

from __future__ import annotations

import json
import sys

import model as M
from pommes_cases.page import meta, render_page
from pommes_cases.results import read_results


ORDRE = ("multi", "france", "france_30ws")  # lignes du tableau de la calibration


def main(rapide: bool = False) -> None:
    res = read_results(M.ICI / ("results_rapide.json" if rapide else "results.json"))
    tables = res["tables"]
    cols = ("jeu", "scenario", "annee", "meteo", "sans_plafond", "central", "duree_h", "revenu", "revenu_heures_plafond",
            "h_plafond", "prix_moyen", "cycles")
    data = {
        "meta": {**res["meta"], **meta(M.ICI)} | {"commit_grille": res["meta"]["commit"]},
        "perimetre": M.H.perimetre,
        "hyp": M.H.table(),
        "tables": {"verdict": [{k: r[k] for k in cols} for r in tables["verdict"]], "nieme": tables["nieme"],
                   "couts": tables["couts"]},
    }
    cal_doc = json.loads((M.ICI / "calibration.json").read_text(encoding="utf-8"))
    cal = cal_doc["synthese"]["par_modele_annee"]
    multi = [v for k, v in cal.items() if k.startswith("multi|")]
    data["calibration"] = {"s": M.PENTE, "lo": min(v["min"] for v in multi), "hi": max(v["max"] for v in multi),
                           "commit": cal_doc["meta"]["commit"], "date": cal_doc["meta"]["date"],
                           "lignes": [{"modele": k.split("|")[0], "annee": int(k.split("|")[1]), **v}
                                      for k, v in sorted(cal.items(), key=lambda kv: (ORDRE.index(kv[0].split("|")[0]), kv[0]))]}
    data["sensibilites"] = {"taux": float(M.H.value("taux_sensibilite")), "duree": float(M.H.value("duree_sensibilite"))}
    out = M.ICI / ("page_rapide.html" if rapide else "page.html")
    size = render_page(M.ICI / "page_modele.html", data, out)
    print(f"{out.name} : {size / 1e3:.0f} ko")


if __name__ == "__main__":
    main("--rapide" in sys.argv)
