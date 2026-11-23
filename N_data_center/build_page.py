"""Cas N — construit ``page.html``, la page « jouer » : un fichier autonome (JS pur, données embarquées, FR/EN par
``?lang=en``) qui s'ouvre hors ligne. Les boutons ne recalculent rien : ils lisent ``results.json`` (``grid.py``).

    python N_data_center/build_page.py            # results.json → page.html
    python N_data_center/build_page.py --rapide   # results_rapide.json → page_rapide.html (contrôle)
"""

from __future__ import annotations

import sys

import pandas as pd

import model as M
from pommes_cases.card import load_card
from pommes_cases.page import meta, render_page
from pommes_cases.results import _clean, read_results

LEVIERS_PAGE = ("groupes", "onduleurs", "batterie", "deplacable", "bridage", "arret")


def merite(rows: list[dict]) -> list[dict]:
    out = []
    for r in rows:
        d = {k: r.get(k) for k in ("serie", "config", "gain_eur", "co2_t", "charge_mw", "plafond_h", "calcul_perdu",
                                   "groupes_cout", "h_plafond", "sans_plafond", "cyclage_eur")}
        for lev in LEVIERS_PAGE:
            if f"{lev}_mwh" in r and r[f"{lev}_mwh"] is not None:
                d[lev] = {k: r.get(f"{lev}_{k}") for k in ("mwh", "heures", "prix_declenchement", "prix_moyen")}
        out.append(d)
    return out


def raccordement(rows: list[dict]) -> list[dict]:
    """Une ligne par configuration limitée ou de référence. Surcoût : face au même site sans limitation (même série,
    même variante ; la couche « demander juste » face aux leviers existants). Écart couvert par levier : énergie du
    levier pendant les heures limitées, moins celle du site sans limitation pendant les mêmes heures (ce qu'il fait de
    toute façon pour le prix)."""
    df = pd.DataFrame(rows)
    df["variante"] = df.config.str.rsplit("_c", n=1).str[0]
    df["ref"] = df.variante.replace({"juste": "base"})
    refs = {(r["serie"], r["variante"]): r for r in df[df.raccordement == 1.0].to_dict("records")}
    out = []
    for r in df.to_dict("records"):
        f = refs[(r["serie"], r["ref"])]
        n = int(r["limitation_h"])
        d = {"serie": r["serie"], "variante": r["variante"], "c": round(100 * r["raccordement"]), "n": n,
             "charge_mw": r["charge_mw"], "surcout_eur": r["cout_total_eur"] - f["cout_total_eur"], "co2_t": r["co2_t"],
             "co2_sup_t": r["co2_t"] - f["co2_t"], "ecart_mwh": r.get("ecart_mwh") or 0.0,
             "mw_juste": r.get("mw_juste"), "mw_flex": r.get("mw_flex"),
             "couverture_turpe": r.get("couverture_pointe_turpe"), "economie_turpe_eur": r.get("economie_turpe_eur") or 0.0,
             "groupes_heures_pleine": r.get("groupes_heures_pleine"), "groupes_cout": r.get("groupes_cout"), "couvert": {}}
        if n:
            for lev in LEVIERS_PAGE:
                v, v0 = r.get(f"{lev}_mwh_lim{n}"), f.get(f"{lev}_mwh_lim{n}")
                if v is not None and v == v:
                    d["couvert"][lev] = v - (v0 if v0 is not None and v0 == v0 else 0.0)
            d["import_reduit_mwh"] = f[f"import_mwh_lim{n}"] - r[f"import_mwh_lim{n}"]
        out.append(d)
    return out


def systeme(rows: list[dict]) -> dict:
    df = pd.DataFrame(rows)
    num = ["cout_objectif_meur", "prix_moyen", "heures_rarete", "heures_defaillance", "defaillance_gwh",
           "defaillance_max_gw", "profondeur_max", "heures_profondeur_90", "baisse_max", "heures_baisse_90", "retire_gwh",
           "co2_total_mt", "export_twh", "effacement_gwh", "prix_max", "pointe_gw", "import_part", "ntc_import_gw",
           "delestage_au_dela_gw"]
    for c in ("groupes_dc_gwh", "groupes_dc_heures", "bridage_dc_gwh", "bridage_dc_heures", "deplacable_dc_gwh"):
        if c in df:
            num.append(c)
    df[num] = df[num].fillna(0.0)
    ws = df[["id", "config", "gw", "plafond_h", "ws", "marge_gw", *num]].to_dict("records")
    moy = df.groupby(["id", "config", "gw", "plafond_h"], as_index=False)[num].mean()
    for c in ("profondeur_max", "baisse_max", "heures_profondeur_90", "pointe_gw", "delestage_au_dela_gw", "defaillance_max_gw"):
        moy[c] = df.groupby("id")[c].max().reindex(moy.id).values
    moy["marge_gw"] = df.groupby("id").marge_gw.min().reindex(moy.id).values
    rig = moy[(moy.config == "rigide") & (moy.import_part == 1.0)].sort_values("gw")
    marg = [{"de": float(a.gw), "a": float(b.gw),
             "eur_mwh": (b.cout_objectif_meur - a.cout_objectif_meur) * 1e6 / ((b.gw - a.gw) * 1000 * 8760)}
            for a, b in zip(rig.itertuples(), rig.iloc[1:].itertuples())]
    base = rig.set_index("gw").cout_objectif_meur
    flex = moy[(moy.config != "rigide") & (moy.import_part == 1.0)]
    valeur = [{"id": r.id, "config": r.config, "gw": r.gw, "plafond_h": r.plafond_h,
               "meur_an": float(base[r.gw] - r.cout_objectif_meur),
               "keur_mw_an": float(base[r.gw] - r.cout_objectif_meur) * 1e3 / (r.gw * 1000)}
              for r in flex.sort_values(["config", "gw"]).itertuples()]
    return {"ws": ws, "moyenne": moy.to_dict("records"), "marginal": marg, "valeur_flex": valeur}


def main(rapide: bool = False) -> None:
    res = read_results(M.ICI / ("results_rapide.json" if rapide else "results.json"))
    carte = load_card(M.ICI / "card.yaml")
    t = res["tables"]
    data = {
        "meta": {**res["meta"], **meta(M.ICI)} | {"commit_grille": res["meta"]["commit"]},
        "perimetre": M.H.perimetre,
        "hyp": M.H.table(),
        "pistes": carte["pistes_mini_projet"],
        "params": {**{k: M.V(k) for k in ("puissance_mw", "facteur_charge", "groupes_co2", "calcul_perdu",
                                          "capacite_eur_mw", "interruptibilite_eur_mw", "fcr_eur_mw", "batterie_part",
                                          "bridage_part", "seuil_rarete", "groupes_heures_ue", "groupes_heures_us",
                                          "renforcement_eur_mw", "part_capacitaire_eur_mw_an", "taux",
                                          "duree_vie_reseau_ans", "turpe_economie_pointe", "profondeur_epri",
                                          "import_part_reduit", "onduleurs_cyclage")},
                   "renforcement_variantes": M.H.value("renforcement_variantes"),
                   "part_capacitaire_variantes": M.H.value("part_capacitaire_variantes"),
                   "groupes_cout": res["meta"].get("groupes_cout", {})},
        "merite": merite(t["merite"]),
        "raccordement": raccordement(t["raccordement"]),
        "systeme": systeme(t["systeme"]),
    }
    out = M.ICI / ("page_rapide.html" if rapide else "page.html")
    size = render_page(M.ICI / "page_modele.html", _clean(data), out)  # NaN des tables pandas → null
    print(f"{out.name} : {size / 1e3:.0f} ko")


if __name__ == "__main__":
    main("--rapide" in sys.argv)
