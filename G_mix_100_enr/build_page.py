"""Cas G — construit ``page.html``, la page « jouer » : un fichier autonome (JS pur, données embarquées, FR/EN
par ``?lang=en``) qui s'ouvre hors ligne. Les listes et le graphique ne recalculent rien : ils lisent
``results.json`` (``grid.py``).

    python G_mix_100_enr/build_page.py            # results.json → page.html
    python G_mix_100_enr/build_page.py --rapide   # results_rapide.json → page_rapide.html (contrôle)
"""

from __future__ import annotations

import sys

import model as M
from pommes_cases.page import meta, render_page
from pommes_cases.results import read_results

COLONNES_SCAN = ("ws", "semaine_pire", "semaine_detectee", "residu_detecte_gwh", "semaine_pire_gwh",
                 "defaillance_gwh", "defaillance_max_gw", "prix_moyen_fr", "prix_max_fr", "cout_meur")


def agregat_variantes(res: dict) -> list[dict]:
    """Par levier : délestage pondéré sur les 3 WS publiés (GWh, max GW, coût Md€) et sur la pire année du scan."""
    import pandas as pd

    v = pd.DataFrame(res["tables"]["variantes"])
    p = pd.DataFrame(res["tables"]["variante_pire"]).set_index("variante")
    out = []
    for nom, g in v.groupby("variante"):
        r = {"variante": nom,
             "defaillance_gwh_3ws": float((g.defaillance_gwh * g.poids).sum()),
             "defaillance_max_gw_3ws": float(g.defaillance_max_gw.max()),
             "cout_meur_3ws": float((g.cout_meur * g.poids).sum())}
        if nom in p.index:
            r |= {"ws_pire": p.loc[nom, "ws"], "semaine_pire": int(p.loc[nom, "semaine_pire"]),
                  "defaillance_gwh_pire": float(p.loc[nom, "defaillance_gwh"]),
                  "defaillance_max_gw_pire": float(p.loc[nom, "defaillance_max_gw"]),
                  "semaine_pire_gwh": float(p.loc[nom, "semaine_pire_gwh"])}
        out.append(r)
    return out


def main(rapide: bool = False) -> None:
    res = read_results(M.ICI / ("results_rapide.json" if rapide else "results.json"))
    t = res["tables"]
    scan = sorted(t["scan"], key=lambda r: -r["semaine_pire_gwh"])
    data = {
        "meta": {**res["meta"], **meta(M.ICI)},
        "perimetre": M.H.perimetre,
        "hyp": M.H.table(),
        "tables": {
            "scan": [{k: r.get(k) for k in COLONNES_SCAN} for r in scan],
            "variantes": agregat_variantes(res),
            "extraits": t["extraits"],
            "mix": t["mix"],
        },
    }
    out = M.ICI / ("page_rapide.html" if rapide else "page.html")
    size = render_page(M.ICI / "page_modele.html", data, out)
    print(f"{out.name} : {size / 1e3:.0f} ko")


if __name__ == "__main__":
    main("--rapide" in sys.argv)
