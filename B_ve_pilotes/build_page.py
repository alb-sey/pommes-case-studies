"""Cas B — construit ``page.html``, la page « jouer » : un fichier autonome (JS pur, données embarquées, FR/EN
par ``?lang=en``) qui s'ouvre hors ligne. Les boutons ne recalculent rien : ils lisent ``results.json`` (``grid.py``).
Le pied de page reprend les versions de pommes et de pommes_craft qui ont calculé la grille (``meta.versions``).

La page embarque aussi quelques statistiques calculées ici, depuis ``results.json`` et les séries de prix
(:func:`statistiques`) : corrélations du gain avec le niveau et la forme des prix, heures sous 10 €/MWh dans le
TYNDP lui-même.

    python B_ve_pilotes/build_page.py            # results.json → page.html
    python B_ve_pilotes/build_page.py --rapide   # results_rapide.json → page_rapide.html (contrôle)
"""

from __future__ import annotations

import json
import sys

import numpy as np
import pandas as pd

import model as M
from pommes_cases.page import meta, render_page
from pommes_cases.results import read_results

REF = M.REFERENCES
PRIX = ("jeu", "scenario", "annee", "meteo", "central", "prix_moyen", "prix_paye_pilotee", "heures_bas", "part_heures_bas",
        *[f"{k}_{r}" for r in REF for k in ("gain", "prix_paye")])
FRANCE = ("ws", "millions", "recharge", "pilotee", "pente", "cout_objectif_meur", "prix_moyen", "heures_prix_bas",
          "heures_sous_20", "prix_1000h_moins_cheres", "prix_paye_ve", "pointe_totale_gw", "recharge_pointe_gw",
          "defaillance_gwh", "export_twh", "import_twh", "electrolyse_twh",
          *[f"{k}_{r}" for r in REF for k in ("gain", "gain_eur_mwh", "economie_facture", "defaillance_evitee")])


def statistiques(prix: pd.DataFrame) -> dict:
    """Le gain d'une voiture preneuse de prix suit-il le niveau ou la forme des prix ? Corrélations sur toutes les
    séries (2030 et 2040) : gain et prix moyen, gain et heures sous 10 €/MWh, part de la facture économisée et
    coefficient de variation horaire du prix (sa « forme »). Plus les heures sous 10 €/MWh du TYNDP 2026 en 2035."""
    cv = [float(np.std(p) / np.mean(p)) for p in (M.serie(r.jeu, r.scenario, r.annee, r.meteo) for r in prix.itertuples())]
    out = {}
    for r in REF:
        part = 1 - prix.prix_paye_pilotee / prix[f"prix_paye_{r}"]
        out[r] = {"corr_gain_prix_moyen": float(np.corrcoef(prix[f"gain_{r}"], prix.prix_moyen)[0, 1]),
                  "corr_gain_heures_bas": float(np.corrcoef(prix[f"gain_{r}"], prix.heures_bas)[0, 1]),
                  "corr_part_cv": float(np.corrcoef(part, cv)[0, 1]), "corr_gain_cv": float(np.corrcoef(prix[f"gain_{r}"], cv)[0, 1]),
                  "part_mediane": float(part.median())}
    ws = M.S.ws_publies(M.ANNEE)
    out["heures_bas_tyndp"] = float(np.mean([(M.serie("tyndp2026", "NT+", M.ANNEE, w) < M.PRIX_BAS).sum() for w in ws]))
    # Recharge au travail : part des voitures branchées de 6 h à 15 h en semaine (profils du TYNDP)
    hd, we = M.S._calendrier()
    out["branchees_journee"] = float(M.S.profils_flotte(M.ANNEE)["branche"][~we & (hd >= 6) & (hd < 15)].mean())
    return out


def main(rapide: bool = False) -> None:
    res = read_results(M.ICI / ("results_rapide.json" if rapide else "results.json"))
    t = res["tables"]
    prix = pd.DataFrame(t["prix"])
    parc = M.S.parc(M.ANNEE)
    mn = M.ICI / "multi_noeuds.json"
    multi = [] if rapide or not mn.exists() else json.loads(mn.read_text(encoding="utf-8"))["lignes"]
    data = {
        "meta": {**res["meta"], **meta(M.ICI)} | {"commit_grille": res["meta"]["commit"]},
        "perimetre": M.H.perimetre,
        "hyp": M.H.table(),
        "tables": {"prix": [{k: r.get(k) for k in PRIX} for r in t["prix"]],
                   "france": [{k: r.get(k) for k in FRANCE} for r in t["france"]],
                   "n03": [{k: r.get(k) for k in FRANCE} for r in t["n03"]],
                   "multi": multi},
        "stats": statistiques(prix),
        "flotte": {"kwh": float(res["meta"]["flotte"]["energie_kwh"]), "km": float(M.H.value("km_vehicule")),
                   "part_pilotee_tyndp": float(parc["ve_part_flexible"]), "defaillance": M.V("defaillance")},
    }
    out = M.ICI / ("page_rapide.html" if rapide else "page.html")
    size = render_page(M.ICI / "page_modele.html", data, out)
    print(f"{out.name} : {size / 1e3:.0f} ko")


if __name__ == "__main__":
    main("--rapide" in sys.argv)
