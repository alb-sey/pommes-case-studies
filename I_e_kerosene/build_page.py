"""Cas I — construit ``page.html``, la page « jouer » : un fichier autonome (JS pur, données embarquées, FR/EN
par ``?lang=en``) qui s'ouvre hors ligne. Les boutons ne recalculent rien : ils lisent ``results.json`` (``grid.py``),
dont le pied de page reprend aussi les versions de pommes et de pommes_craft qui ont calculé la grille.

    python I_e_kerosene/build_page.py            # results.json → page.html
    python I_e_kerosene/build_page.py --rapide   # results_rapide.json → page_rapide.html (contrôle)
"""

from __future__ import annotations

import sys

import model as M
from pommes_cases.card import load_card
from pommes_cases.page import meta, render_page
from pommes_cases.results import read_results

COLONNES = ("config", "co2", "famille", "groupe", "jeu", "scenario", "annee", "meteo", "regle", "part_exigee", "fc",
            "cout_t", "cout_l", "cout_meur", "electrolyseur_mw_h2", "electrolyseur_mw_e", "reservoir_mwh", "ft_t_h",
            "pv_mw", "eolien_mw", "dac_t_h", "stock_co2_t", "facteur_charge_ft", "facteur_charge_electrolyseur",
            "elec_mwh", "prix_moyen_paye", "prix_moyen", "h2_mwh", "co2_t", "part_rfnbo", "ppa_mwh", "ppa_sur_conso",
            "heures_prix_bas", "seuil_prix_bas", "co2_scenario", "prix_co2_achat",
            "achat_electricity_u", "achat_co2_u", "invest_electrolyseur_u", "exploit_electrolyseur_u",
            "invest_reservoir_u", "exploit_reservoir_u", "invest_ft_u", "exploit_ft_u", "invest_pv_u", "exploit_pv_u",
            "invest_eolien_u", "exploit_eolien_u", "invest_dac_u", "exploit_dac_u", "invest_stock_co2_u",
            "exploit_stock_co2_u")


def main(rapide: bool = False) -> None:
    res = read_results(M.ICI / ("results_rapide.json" if rapide else "results.json"))
    carte = load_card(M.ICI / "card.yaml")
    dens = M.V("densite_kerosene") / 1000.0  # €/L par €/t
    data = {
        "meta": {**res["meta"], **meta(M.ICI), "commit_grille": res["meta"]["commit"], "dens_l": dens,
                 "ref_fossile_l": 640.0 * dens, "ref_synth_l": 7520.0 * dens,
                 "jeux_ordre": ["tyndp2024", "tyndp2026", "etage1_tyndp2026", "fos_sur_mer"],
                 "jeux_noms": {"tyndp2024": "TYNDP 2024", "tyndp2026": "TYNDP 2026 NT+",
                               "etage1_tyndp2026": "POMMES (étage 1)", "fos_sur_mer": "fos-sur-mer"}},
        "perimetre": M.H.perimetre,
        "hyp": M.H.table(),
        "pistes": carte["pistes_mini_projet"],
        "tables": {"sites": [{k: r.get(k) for k in COLONNES} for r in res["tables"]["sites"]]},
    }
    out = M.ICI / ("page_rapide.html" if rapide else "page.html")
    size = render_page(M.ICI / "page_modele.html", data, out)
    print(f"{out.name} : {size / 1e3:.0f} ko")


if __name__ == "__main__":
    main("--rapide" in sys.argv)
