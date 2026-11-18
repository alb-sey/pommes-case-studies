"""Cas 0 — construit ``page.html``, la page « jouer » : un fichier autonome (JS pur, données embarquées, FR/EN
par ``?lang=en``) qui s'ouvre hors ligne. Pas d'optimisation : les chiffres sont ceux d'``analyse.py``
(indicateurs, séries centrales, artefacts, pour chaque zone des jeux publiés ; leviers et paliers de la section
« Pourquoi », pour la France).

    python 00_prix/build_page.py            # data/prix/ → page.html
"""

from __future__ import annotations

import json

import numpy as np
import yaml

import analyse as A
from pommes_cases import prices
from pommes_cases.page import meta, render_page
from pommes_cases.price_stats import LOW, SCARCITY

N_MONO = 201  # points de la monotone : un tous les 0,5 % des heures (m000 = maximum, comme historique_stats.csv)
INDICS = ["moyenne", "ecart_type", "h_bas", "h_negatif", "h_plafond", "min", "max"]


def monotone(v: np.ndarray) -> np.ndarray:
    """La monotone d'une série horaire en ``N_MONO`` points, du prix le plus haut au plus bas."""
    return np.quantile(np.asarray(v, float), np.linspace(1, 0, N_MONO))


def donnees(liste: list[str]) -> dict:
    zones = sorted({z for j in liste for z in prices.read_set(j).zone.unique()})
    series, monos, arts = [], {}, []
    for z in zones:
        ind = A.indicateurs(liste, zone=z)
        series += [{k: (round(float(r[k]), 2) if isinstance(r[k], float) else r[k])
                    for k in ("jeu", "scenario", "annee", "meteo", "central", *INDICS)} | {"zone": z}
                   for r in ind.to_dict("records")]
        for jeu in liste:
            df = prices.read_set(jeu)
            df = df[df.zone == z]
            for a, ga in df.groupby("annee"):
                m = np.array([monotone(g.sort_values("hour").price) for _, g in ga.groupby(["scenario", "meteo"])])
                c = A.central(jeu, int(a), z)
                vc = None if c is None else prices.load_prices(jeu, c[0], z, int(a), c[1])["import_price"].to_numpy()
                monos[f"{jeu}|{z}|{int(a)}"] = {"c": None if vc is None else np.round(monotone(vc), 1).tolist(),
                                                "lo": np.round(m.min(0), 1).tolist(),
                                                "hi": np.round(m.max(0), 1).tolist(), "n": len(m)}
        for r in A.table_artefacts(liste, zone=z).to_dict("records"):
            arts.append({"zone": z, "jeu": r["jeu"], "annee": r["annee"], "scenario": r["scenario"],
                         "meteo": r["meteo"], "valeurs_distinctes": r["valeurs_distinctes"],
                         "part_top": round(r["part_top"], 3), "h_zero": r["h_zero"], "h_au_max": r["h_au_max"],
                         "max": round(r["max"], 2), "paliers": [[k, v] for k, v in r["paliers"].items()]})
    hist = []
    for z in zones:
        st = A.historique_stats(zone=z)
        qcols = [c for c in st.columns if c.startswith("m") and c[1:].isdigit()]
        for r in st.to_dict("records"):
            hist.append({"zone": z, "annee": int(r["annee"]), **{k: round(float(r[k]), 2) for k in INDICS},
                         "m": [round(float(r[c]), 1) for c in qcols]})
    sets = prices.price_sets()
    jeux = {j: {k: sets[j].meta.get(k) for k in ("attribution", "licence")} for j in liste}
    pkg = json.loads((prices.PRICE_DIRS[0] / "datapackage.json").read_text(encoding="utf-8"))
    hmeta = next(r for r in pkg["resources"] if r["name"] == "historique_stats")
    carte = yaml.safe_load((A.REPO / "docs" / "cartes" / "0.yaml").read_text(encoding="utf-8"))
    arrondi = lambda df: [{k: (round(v, 3) if isinstance(v, float) else v) for k, v in r.items()
                           if not (isinstance(v, float) and np.isnan(v))} for r in df.to_dict("records")]
    return {
        "meta": {**meta(A.ICI), "jeux": jeux, "historique": hmeta["attribution"],
                 "bas": LOW, "plafond": SCARCITY, "zones": zones, "gaz_bas": A.H.value("gaz_bas"),
                 "gaz_haut": A.H.value("gaz_haut"), "nucleaire": A.H.value("cout_nucleaire")},
        "carte": {k: carte[k] for k in ("question", "perimetre")},
        "series": series, "monotones": monos, "artefacts": arts, "historique": hist,
        "pourquoi": arrondi(A.pourquoi()), "ponderees": arrondi(A.moyennes_ponderees()),
        "paliers": arrondi(A.paliers()), "ccgt": {str(k): round(v, 2) for k, v in A.couts_ccgt().items()},
        "hyp": A.H.table(),
    }


def main() -> None:
    data = donnees(A.jeux())
    out = A.ICI / "page.html"
    size = render_page(A.ICI / "page_modele.html", data, out)
    print(f"{out.name} : {size / 1e3:.0f} ko")


if __name__ == "__main__":
    main()
