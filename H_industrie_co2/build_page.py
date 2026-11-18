"""Cas H — construit ``page.html``, la page « jouer » : un fichier autonome (JS pur, données embarquées, FR/EN
par ``?lang=en``) qui s'ouvre hors ligne. Les boutons ne recalculent rien : ils lisent ``results.json`` (``grid.py``)
et ``economie_routes.json`` (``economie_routes.py``).

    python H_industrie_co2/build_page.py            # results.json → page.html
    python H_industrie_co2/build_page.py --rapide   # results_rapide.json → page_rapide.html (contrôle)
"""

from __future__ import annotations

import json
import sys

import numpy as np

import model as M
from pommes_cases.card import load_card
from pommes_cases.page import meta, render_page
from pommes_cases.results import read_results

sys.path.insert(0, str(M.REPO / "boucle_HL"))
import boucle as B  # noqa: E402  (léger : les modèles des cas H et L y sont chargés paresseusement)

SEUIL_ENTREE, SEUIL_MAJORITE = 0.10, 0.50


def part(v: dict, produit: str, technos: list[str], i: int) -> float:
    """Part de la production de ``produit`` faite par ``technos`` (``techno`` ou ``techno:mode``) l'année d'indice i."""
    routes = v["routes"].get(produit, {})
    tot = sum(r["v"][i] for r in routes.values())
    if tot <= 0:
        return 0.0
    pris = sum(r["v"][i] for k, r in routes.items() if k in technos or k.split(":")[0] in technos)
    return pris / tot


def comparaison(variantes: list[dict], annees: list[int], er: dict) -> list[dict]:
    """Pour chaque route de l'outil : son prix de bascule (usine seule) et le prix du CO₂ du balayage à partir duquel
    la route fait 10 %, puis 50 %, de la production du parc (jeu, année)."""
    out = []
    bal = [v for v in variantes if v["famille"] == "balayage" and v["co2_num"] is not None]
    for r in er["routes"]:
        if r["tarif"] != "electricity":
            continue
        r50 = next(x for x in er["routes"] if x["tarif"] == "electricity_50%_LF" and x["jeu"] == r["jeu"]
                   and x["annee"] == r["annee"] and x["route"] == r["route"])
        i = annees.index(r["annee"])
        vs = sorted((v for v in bal if v["jeu"] == r["jeu"]), key=lambda v: v["co2_num"])
        parts = [(v["co2_num"], part(v, r["produit"], r["technos"], i)) for v in vs]
        entree = next((c for c, p in parts if p >= SEUIL_ENTREE), None)
        majorite = next((c for c, p in parts if p >= SEUIL_MAJORITE), None)
        out.append({"jeu": r["jeu"], "annee": r["annee"], "produit": r["produit"], "route": r["route"],
                    "libelle_fr": r["libelle_fr"], "libelle_en": r["libelle_en"], "technos": r["technos"],
                    "bascule": r["bascule"], "bascule_50": r50["bascule"], "elec": r["elec"], "elec_50": r50["elec"],
                    "gaz": r["gaz"], "parc_entree": entree, "parc_majorite": majorite,
                    "parts": [round(p, 3) for _, p in parts]})
    return out


def construit(v: dict, debut: int, fin: int) -> dict[str, float]:
    """Capacité construite de ``debut`` à ``fin`` inclus, par procédé (t/an)."""
    return {t: float(sum(c for y, c in d["v"] if debut <= y <= fin)) for t, d in v["investissements"].items()}


def verrouillage(variantes: list[dict], annees: list[int]) -> list[dict]:
    """Surprise contre prévu, pour chaque jeu et chaque prix annoncé : émissions et coûts cumulés de 2026 à 2050, et
    les procédés construits de 2026 à 2034 où les deux diffèrent le plus."""
    an_saut, an_co2 = int(M.V("annee_saut")), int(M.V("annee_co2"))
    j0 = annees.index(an_co2)
    tous = {v["etiquette"]: v for v in variantes}
    out = []
    for v in variantes:
        if v["famille"] != "verrouillage" or v.get("cas") != "surprise":
            continue
        jeu, a = v["jeu"], v["annonce"]
        p = tous[f"{jeu}|prevu_{a:g}"]
        cst = tous[f"{jeu}|co2_{M.V('co2_saut'):g}"]

        def cumul(x, k):
            return float(np.sum(x["series"].get(k, [0] * len(annees))[j0:]))

        cs, cp = construit(v, an_co2, an_saut - 1), construit(p, an_co2, an_saut - 1)
        ecarts = sorted(((t, cp.get(t, 0.0), cs.get(t, 0.0)) for t in set(cs) | set(cp)),
                        key=lambda x: -abs(x[2] - x[1]))
        out.append({
            "jeu": jeu, "annonce": a, "saut": M.V("co2_saut"), "annee_saut": an_saut, "annee_co2": an_co2,
            "emissions_surprise_Mt": cumul(v, "emissions_t") / 1e6, "emissions_prevu_Mt": cumul(p, "emissions_t") / 1e6,
            "emissions_constant_Mt": cumul(cst, "emissions_t") / 1e6,
            "cout_surprise_Md": cumul(v, "totex_eur") / 1e9, "cout_prevu_Md": cumul(p, "totex_eur") / 1e9,
            "cout_hors_co2_surprise_Md": (cumul(v, "totex_eur") - cumul(v, "cout_co2_eur")) / 1e9,
            "cout_hors_co2_prevu_Md": (cumul(p, "totex_eur") - cumul(p, "cout_co2_eur")) / 1e9,
            "construits": [{"techno": t, "famille": M.famille(t), "secteur": M.secteur(t), "prevu": x, "surprise": y}
                           for t, x, y in ecarts[:6] if abs(y - x) > 5e4],
            "emissions_surprise": v["series"]["emissions_t"], "emissions_prevu": p["series"]["emissions_t"],
            "emissions_constant": cst["series"]["emissions_t"],
        })
    return out


def main(rapide: bool = False) -> None:
    res = read_results(M.ICI / ("results_rapide.json" if rapide else "results.json"))
    er = json.loads((M.ICI / "economie_routes.json").read_text(encoding="utf-8"))
    carte = load_card(M.ICI / "card.yaml")
    annees = res["meta"]["annees"]
    variantes = res["tables"]["variantes"]
    data = {
        "meta": {**res["meta"], **meta(M.ICI)} | {"commit_grille": res["meta"]["commit"], "economie_routes": er["meta"],
                                                  "annee_saut": M.V("annee_saut"), "co2_saut": M.V("co2_saut")},
        "perimetre": M.H.perimetre,
        "hyp": M.H.table(),
        "pistes": carte["pistes_mini_projet"],
        "produits": M.PRODUITS,
        "secteurs": M.SECTEURS,
        "variantes": variantes,
        "comparaison": comparaison(variantes, annees, er) if not rapide else [],
        "verrou": verrouillage(variantes, annees) if not rapide else [],
        "boucle": B.lire_resultats(rapide),
    }
    out = M.ICI / ("page_rapide.html" if rapide else "page.html")
    size = render_page(M.ICI / "page_modele.html", data, out)
    print(f"{out.name} : {size / 1e3:.0f} ko")


if __name__ == "__main__":
    main("--rapide" in sys.argv)
