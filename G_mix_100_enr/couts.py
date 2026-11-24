"""Cas G — le coût annuel des points de la grille fer-air, calculé hors du modèle (le cas est un dispatch à parc fixé).

Pour chaque point (multiplicateur des EnR, GW de stockage de 100 h, GW de turbine de secours), le coût annuel au-dessus
du parc ~100 % EnR du cas est la somme de :

- l'annuité des **EnR ajoutées** : (multiplicateur − 1) × le parc éolien et solaire du cas, aux coûts RTE 2026 de
  mise en service 2040 lus dans le cas 01 (``01_contrat/analyse.couts`` ; solaire en toiture au coût du solaire au
  sol, plus bas, donc défavorable au stockage), sans facteur de chantier ;
- l'annuité du **stockage de 100 h** : coût d'un kWh de capacité, puissance comprise (``$/kW / durée + $/kWh``, en
  euros au taux ``change``), × capacité, × (facteur d'annuité sur ``duree_vie_fer_air`` + ``exploitation_fer_air``) ;
- l'annuité de la **turbine** (``pointe_invest``, ``pointe_duree`` du cas 01) et son **combustible**
  (``valeur_h2`` / ``rendement_h2_secours`` par MWh produit) ;
- l'**énergie non servie** au coût de la défaillance (3 000 €/MWh).

C'est le calcul de bord de ``Note_Batteries_fer_air.md`` (§ 6.2, ``cas_g_fer_air.py``) appliqué aux délestages du
modèle du cours au lieu de ceux de la bulle : les deux se comparent terme à terme.

    python G_mix_100_enr/couts.py          # results.json → coûts et meilleur point par jeu de coût, à 4 % et 7 %
"""

from __future__ import annotations

import importlib.util
import sys

import pandas as pd

import model as M

JEUX = ("cout_fer_air_form", "cout_fer_air_doe_2030", "cout_fer_air_doe_bas", "cout_fer_air_doe",
        "cout_fer_air_doe_haut", "cout_fer_air_xcel")


def _cas_01():
    """``01_contrat/analyse.py``, chargé sous un nom propre (comme dans les tests)."""
    spec = importlib.util.spec_from_file_location("analyse_01", M.REPO / "01_contrat" / "analyse.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = mod  # les dataclasses du module le cherchent là
    spec.loader.exec_module(mod)
    return mod


A = _cas_01()


def crf(r: float, n: float) -> float:
    return r / (1 - (1 + r) ** -n)


def cout_kwh(jeu: str) -> float:
    """€/kWh de capacité, puissance comprise, d'un jeu de coût de ``hypotheses.yaml`` (``[$/kW, $/kWh]``)."""
    usd_kw, usd_kwh = M.H.value(jeu)
    return (usd_kw / M.V("duree_fer_air") + usd_kwh) / M.V("change")


def annuite_enr(taux: float) -> float:
    """€/an d'un parc éolien et solaire égal à celui du cas (multiplicateur + 1), sur les quatre pays."""
    tot = 0.0
    for z in M.ZONES_G:
        caps = M.capacites(z)
        for t in M.E.VRE:
            mw = caps.get(f"capacite_{t}", 0.0)
            if mw > 0:
                c = A.couts("pv" if t == "pv_toiture" else t, M.ANNEE)
                tot += mw * 1e3 * (c.capex * crf(taux, c.duree) + c.opex)
    return tot


def points(fer_air: list[dict]) -> pd.DataFrame:
    """Les points de la famille fer-air de ``results.json``, moyennés sur les 3 WS publiés (poids du TYNDP), en TWh."""
    df = pd.DataFrame(fer_air)
    cols = ["defaillance_gwh", "turbine_twh", "fer_air_charge_twh", "fer_air_decharge_twh"] + \
        [c for c in df.columns if c.startswith("fer_air_decharge_") and c != "fer_air_decharge_twh"]
    g = df.assign(**{c: df[c] * df.poids for c in cols}).groupby(["vre", "fer_air_gw", "turbine_gw"])[cols].sum()
    g["delestage_twh"] = g.pop("defaillance_gwh") / 1e3
    return g.reset_index()


def cout_annuel(p: pd.DataFrame, c_kwh: float, taux: float, _enr: dict = {}) -> pd.Series:  # noqa: B006
    """Md€/an au-dessus du parc du cas pour chaque ligne de ``p`` (:func:`points`), au coût de stockage ``c_kwh``."""
    if taux not in _enr:
        _enr[taux] = annuite_enr(taux)
    fa_kwh = p.fer_air_gw * 1e6 * M.V("duree_fer_air")
    tu_kw = p.turbine_gw * 1e6
    a = ((p.vre - 1) * _enr[taux]
         + fa_kwh * c_kwh * (crf(taux, M.V("duree_vie_fer_air")) + M.V("exploitation_fer_air"))
         + tu_kw * A.V("pointe_invest") * crf(taux, A.V("pointe_duree"))
         + p.turbine_twh * 1e6 * M.V("valeur_h2") / M.V("rendement_h2_secours")
         + p.delestage_twh * 1e6 * M.V("defaillance"))
    return a / 1e9


def meilleur(p: pd.DataFrame, c_kwh: float | None, taux: float, turbine: bool) -> pd.Series:
    """Le point le moins coûteux de la grille ; ``c_kwh`` None : sans stockage de 100 h ; ``turbine`` False : sans."""
    q = p if turbine else p[p.turbine_gw == 0]
    if c_kwh is None:
        q = q[q.fer_air_gw == 0]
    c = cout_annuel(q, c_kwh or 0.0, taux)
    return q.assign(cout_md_eur=c).loc[c.idxmin()]


def seuil(p: pd.DataFrame, taux: float, turbine: bool) -> float:
    """Plus grand coût (€/kWh, puissance comprise) pour lequel le meilleur point garde du stockage de 100 h (la
    grille est grossière : 50 GW au moins)."""
    if meilleur(p, 0.0, taux, turbine).fer_air_gw == 0:
        return 0.0
    lo, hi = 0.0, 500.0
    for _ in range(30):
        m = (lo + hi) / 2
        lo, hi = (m, hi) if meilleur(p, m, taux, turbine).fer_air_gw > 0 else (lo, m)
    return lo


def tableau(fer_air: list[dict], taux: float) -> pd.DataFrame:
    """Par jeu de coût (et « sans stockage de 100 h ») : le meilleur point sans turbine et avec turbine."""
    p = points(fer_air)
    rows = []
    for jeu in (None,) + JEUX:
        c = None if jeu is None else cout_kwh(jeu)
        for tu in (False, True):
            b = meilleur(p, c, taux, tu)
            rows.append({"jeu": jeu or "sans", "eur_kwh": c, "turbine_permise": tu, "cout_md_eur": b.cout_md_eur,
                         "vre": b.vre, "fer_air_gw": b.fer_air_gw, "turbine_gw": b.turbine_gw,
                         "delestage_twh": b.delestage_twh, "turbine_twh": b.turbine_twh})
    return pd.DataFrame(rows)


if __name__ == "__main__":
    import logging

    from pommes_cases.results import read_results

    logging.disable(logging.WARNING)
    res = read_results(M.ICI / "results.json")
    p = points(res["tables"]["fer_air"])
    pd.set_option("display.width", 160)
    print(p.round(2).to_string(index=False))
    for taux in M.H.value("taux"):
        print(f"\ntaux {taux:.0%}")
        print(tableau(res["tables"]["fer_air"], taux).round(2).to_string(index=False))
        print({f"seuil, turbine {tu}": round(seuil(p, taux, tu), 1) for tu in (False, True)})
