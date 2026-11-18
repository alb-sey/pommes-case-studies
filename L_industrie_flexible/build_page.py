"""Cas L — construit ``page.html``, la page « jouer » : un fichier autonome (JS pur, données embarquées, FR/EN
par ``?lang=en``) qui s'ouvre hors ligne. Les boutons ne recalculent rien : ils lisent ``results.json`` (``grid.py``).
Le pied de page reprend les versions de pommes et de pommes_craft qui ont calculé la grille (``meta.versions``).

La page embarque aussi, pour comparaison, la valeur du pilotage des VE par MWh dans le même système (cas B,
``B_ve_pilotes/results.json``, référence « profil Fixed du TYNDP », pente calée).

    python L_industrie_flexible/build_page.py            # results.json → page.html
    python L_industrie_flexible/build_page.py --rapide   # results_rapide.json → page_rapide.html (contrôle)
"""

from __future__ import annotations

import sys

import pandas as pd

import model as M
from pommes_cases.page import meta, render_page
from pommes_cases.results import read_results

sys.path.insert(0, str(M.REPO / "boucle_HL"))
import boucle as B  # noqa: E402  (léger : les modèles des cas H et L y sont chargés paresseusement)

FRANCE = ("config", "gw", "pente", "ws", "cout_objectif_meur", "prix_moyen", "prix_pondere", "heures_prix_bas",
          "heures_sous_20", "heures_au_dessus_100", "prix_p10", "prix_p50", "prix_p90", "prix_ecart_type",
          "prix_1000h_moins_cheres", "ecretement_twh", "defaillance_gwh", "pointe_totale_gw", "ind_pointe_gw", "ind_twh",
          "prix_paye_ind", "heures_ind_arret", "gaz_chaudiere_twh", "co2_mt", "co2_chaudiere_mt", "co2_total_mt",
          "export_twh", "import_twh", "electrolyse_twh", "gaz_fioul_twh", "tampon_gwh_h2", "monotone",
          "facture_ind_eur_mwh", "gain_meur", "gain_eur_mwh", "gain_eur_kw", "cout_flex_meur", "cout_flex_eur_mwh",
          "net_meur", "economie_facture_eur_mwh", "delta_prix_moyen", "delta_heures_bas", "delta_co2_mt",
          "delta_electrolyse_tyndp_twh")


def comparaison_b() -> list[dict]:
    """Le pilotage des VE dans la même France de 2035 (cas B) : valeur pour le système par MWh rechargé, contre le
    profil « Fixed » du TYNDP, pente calée, moyenne des trois années météo. Vide si le cas B n'a pas de grille."""
    f = M.REPO / "B_ve_pilotes" / "results.json"
    if not f.exists():
        return []
    b = pd.DataFrame(read_results(f)["tables"]["france"])
    b = b[(b.recharge == "pilotee") & (b.pente == M.PENTE)]
    g = b.groupby("millions")[["recharge_twh", "gain_eur_mwh_tyndp"]].mean().reset_index()
    return [{"millions": float(r.millions), "twh": float(r.recharge_twh), "gain_eur_mwh": float(r.gain_eur_mwh_tyndp)}
            for r in g.itertuples()]


def main(rapide: bool = False) -> None:
    res = read_results(M.ICI / ("results_rapide.json" if rapide else "results.json"))
    t = res["tables"]
    parc = M.S.parc(M.ANNEE)
    data = {
        "meta": {**res["meta"], **meta(M.ICI)} | {"commit_grille": res["meta"]["commit"], "date_grille": res["meta"]["date"]},
        "perimetre": M.H.perimetre,
        "hyp": M.H.table(),
        "tables": {"france": [{k: r.get(k) for k in FRANCE} for r in t["france"]], "prix": t["prix"]},
        "b": comparaison_b(),
        "boucle": B.lire_resultats(rapide),
        "params": {"k": M.K, "reservoir_h": M.V("reservoir_heures"), "stockage_h": M.V("stockage_heures"),
                   "elec_conso": M.V("elec_conso"), "prix_gaz": parc["prix_gaz"], "prix_co2": parc["prix_co2"],
                   "vapeur_gaz": M.cout_vapeur_gaz(), "bascule_elec": M.cout_vapeur_gaz() * M.V("chaud_rendement"),
                   "valeur_h2": M.V("valeur_h2"), "seuil_h2": M.V("valeur_h2") * parc["rendement_electrolyse"],
                   "electrolyse_tyndp_gw": parc["capacite_electrolyse"] / 1000, "prix_bas": M.PRIX_BAS,
                   "pente": M.PENTE, "pente_forte": M.PENTE_FORTE, "taux": M.V("taux")},
    }
    out = M.ICI / ("page_rapide.html" if rapide else "page.html")
    size = render_page(M.ICI / "page_modele.html", data, out)
    print(f"{out.name} : {size / 1e3:.0f} ko")


if __name__ == "__main__":
    main("--rapide" in sys.argv)
