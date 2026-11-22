"""Cas F — Que vaut une interconnexion France-Espagne ou France-Allemagne ? Le modèle.

Deux façons de répondre, comparées sur le même système (TYNDP 2026 NT+, 2035, :mod:`pommes_cases.europe`) :

1. **Multi-nœuds** (:func:`resoudre` avec ``"europe"``) — la France et ses six voisins sont modélisés ; on ajoute ou
   retire de la capacité sur une frontière et on relance : la valeur de la ligne est la baisse du coût d'exploitation
   du système. Les prix des deux côtés bougent : c'est l'**effet en retour**.
2. **France seule, voisins au prix exogène** — la France est modélisée, ses voisins sont résumés par leur prix horaire
   (``"france_tyndp"`` : les prix publiés du TYNDP 2026 NT+ ; ``"france_miroir"`` : les prix que le multi-nœuds a
   calculés, pour isoler l'effet en retour : au départ, les deux modèles ont exactement le même prix français). Et la
   forme la plus courte, sans aucune résolution (:func:`rentes_jeux`) : la **rente de congestion** de l'analyse coûts-bénéfices du TYNDP, lue
   sur les prix publiés, ``Σ_t (p_X − p_FR)⁺ C_FR→X + (p_FR − p_X)⁺ C_X→FR``, dont la dérivée par MW est
   ``Σ_t |p_X − p_FR|``.

Le lien entre les deux : le coût d'exploitation optimal ``V(C)`` est convexe en la capacité ``C`` ; sa pente est la
rente par MW. Pour un ajout ``ΔC``, ``ΔC × rente par MW`` (le premier ordre) majore le gain exact ; pour un retrait,
il minore la perte. L'écart grandit avec ``ΔC`` et avec la sensibilité des prix voisins aux flux — ce que le prix
exogène ne voit pas.

**Rente ≠ gain.** La rente de congestion est un transfert entre acteurs ; le gain du système est la baisse du coût
d'exploitation. Dans le multi-nœuds, ``−Δcoût = Δrente − Δ(paiements des consommateurs) + Δ(surplus des producteurs)``
(multiplier le bilan de chaque zone par son prix) : :func:`resoudre` donne la rente sur toutes les frontières
modélisées et ce que paient les consommateurs de chaque zone (demande, VE, PAC au prix horaire) ; le surplus des
producteurs (et des stockages, électrolyseurs, productions fatales et échanges imposés) s'en déduit par différence.
"""

from __future__ import annotations

import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

ICI = Path(__file__).resolve().parent
REPO = ICI.parent
sys.path.insert(0, str(REPO))
from pommes_cases import europe as E  # noqa: E402
from pommes_cases import prices  # noqa: E402
from pommes_cases.hypotheses import load_hypotheses  # noqa: E402
from pommes_cases.solve import solve_with_extra_constraints  # noqa: E402

H = load_hypotheses(ICI / "hypotheses.yaml")
V = lambda k: float(H.value(k))  # noqa: E731
liste = lambda k: tuple(float(x) for x in str(H.value(k)).split(","))  # noqa: E731
raretes = lambda k: tuple(tuple(float(y) for y in x.split(":")) for x in str(H.value(k)).split(","))  # noqa: E731
ANNEE = int(V("annee"))
FRONTIERES = ("ES", "DE")
RETRAIT = -V("gascogne_mw") / 1000                                     # GW : la frontière sans le golfe de Gascogne
DELTAS = (RETRAIT, *liste("deltas"))                                   # GW
GAZ_VARIANTES = liste("gaz_variantes")                                 # €/MWh PCI (combustibles.py)
CONFIGS = {
    "europe": "les sept zones modélisées",
    "france_tyndp": "France seule, voisins aux prix publiés du TYNDP 2026 NT+",
    "france_miroir": "France seule, voisins aux prix du multi-nœuds de référence",
    "trois_zones": "France, Espagne, Allemagne modélisées ; autres voisins aux prix publiés",
    "france_pommes": "France seule, voisins aux prix du jeu POMMES / TYNDP 2026 au même gaz (combustibles.py)",
}


def cout_annuel_mw(taux: float | None = None, duree: float | None = None) -> float:
    """Coût annualisé d'un MW de ligne (€/MW/an), depuis le golfe de Gascogne : annuité au ``taux`` sur ``duree`` ans
    plus l'exploitation (défaut : hypotheses.yaml). La page refait le même calcul avec ses curseurs."""
    t = V("taux") if taux is None else taux
    n = V("duree") if duree is None else duree
    a = t / (1 - (1 + t) ** -n)
    return V("gascogne_cout") * 1e6 * (a + V("om")) / V("gascogne_mw")


def statuts(config: str) -> dict[str, str] | None:
    return {"europe": None, "france_tyndp": E.statuts("FR"), "france_miroir": E.statuts("FR"),
            "france_pommes": E.statuts("FR"), "trois_zones": E.statuts("FR", "ES", "DE")}[config]


def ntc_base(annee: int = ANNEE) -> dict:
    """Capacités d'échange de référence : celles du TYNDP, FR↔ES et FR↔DE lues dans hypotheses.yaml en 2035."""
    base = E.ntc_tyndp(annee)
    if annee == ANNEE:
        for x in FRONTIERES:
            base[("FR", x)] = base[(x, "FR")] = V(f"ntc_fr_{x.lower()}")
    return base


def ntc(frontiere: str | None, delta_gw: float, annee: int = ANNEE) -> dict:
    """Les capacités de référence, FR↔``frontiere`` augmentées de ``delta_gw`` dans chaque sens (bornées à 0)."""
    base = ntc_base(annee)
    if frontiere is not None:
        for k in (("FR", frontiere), (frontiere, "FR")):
            base[k] = max(base[k] + delta_gw * 1000, 0.0)
    return base


def controle_donnees() -> dict[str, tuple[float, float]]:
    """Les hypothèses « lu dans data/europe » face à ``data/europe/eu_parc`` (2035) : ``{id: (hypothèse, données)}``."""
    eu = E.parc(ANNEE, "EU")
    return {"ntc_fr_es": (V("ntc_fr_es"), eu["ntc_FR_ES"]), "ntc_fr_es_retour": (V("ntc_fr_es"), eu["ntc_ES_FR"]),
            "ntc_fr_de": (V("ntc_fr_de"), eu["ntc_FR_DE"]), "ntc_fr_de_retour": (V("ntc_fr_de"), eu["ntc_DE_FR"]),
            "prix_gaz": (V("prix_gaz"), eu["prix_gaz"]), "prix_co2": (V("prix_co2"), eu["prix_co2"]),
            "cout_nucleaire": (V("cout_nucleaire"),
                               eu["prix_nucleaire"] / eu["rendement_nucleaire"] + eu["variable_nucleaire"])}


def _pondere(d: dict[int, float], poids: dict[int, float]) -> float:
    return float(sum(poids[y] * v for y, v in d.items()))


def monotone(p: np.ndarray, n: int = 101) -> list[float]:
    """Monotone de prix en ``n`` points (du plus cher au moins cher), pour les figures."""
    return [round(float(x), 2) for x in np.quantile(p, np.linspace(1, 0, n))]


def paiements_consommateurs(m, pr: dict) -> dict[str, dict[int, float]]:
    """Ce que paient les consommateurs de chaque zone modélisée (€ par année d'exploitation) : demande, recharge des VE
    et pompes à chaleur du TYNDP, au prix horaire de la zone."""
    out = {}
    for z in m.meta["entrees"]:
        out[z] = {}
        for y, w in m.meta["ws"].items():
            h = E.horaire(m.meta["annee"], w, z)
            out[z][y] = float((pr[z][y] * (h.demande + h.ve + h.pac).to_numpy(float)).sum())
    return out


def resoudre(config: str, frontiere: str | None = None, delta_gw: float = 0.0, ws: list[str] | None = None,
             prix_miroir: dict | None = None, annee: int = ANNEE, garder_prix: bool = False,
             prix_gaz: float | None = None) -> dict:
    """Une résolution : ``config`` (voir :data:`CONFIGS`), ``delta_gw`` ajoutés sur FR↔``frontiere``.

    ``ws`` : années météo empilées (défaut : les trois publiées, pondérées comme le TYNDP). ``prix_miroir`` : prix des
    voisins pour ``"france_miroir"`` (``{zone: {year_op: 8 760 prix}}``, sortis d'une résolution ``"europe"``) ou pour
    ``"france_pommes"`` (prix d'un autre jeu). ``prix_gaz`` : remplace le gaz de hypotheses.yaml (€/MWh PCI ; CO₂
    inchangé). Renvoie un dict : coût pondéré (€/an), prix moyens, rentes par MW sur FR-ES et FR-DE, flux, rente sur
    toutes les frontières modélisées et paiements des consommateurs de chaque zone modélisée (€/an), temps ; avec
    ``garder_prix``, les prix horaires (``"prix"``) en plus.
    """
    ws = list(ws or E.ws_publies(annee))
    t0 = time.perf_counter()
    kw = {}
    if config in ("france_miroir", "france_pommes"):
        if prix_miroir is None:
            raise ValueError(f"{config} : passer prix_miroir (prix des voisins)")
        kw["prix"] = {z: prix_miroir[z] for z in E.ZONES if z != "FR"}
    if annee == ANNEE:  # combustibles lus dans hypotheses.yaml ; les autres années (calage) gardent ceux du TYNDP
        kw |= {"prix_gaz": V("prix_gaz") if prix_gaz is None else prix_gaz, "prix_co2": V("prix_co2")}
    elif prix_gaz is not None:
        kw["prix_gaz"] = prix_gaz
    if annee >= 2040:  # heures de rareté du TYNDP 2040 : tranches de rareté sur les turbines H₂ (pas de rareté H₂ en 2030/2035)
        kw["raretes_h2"] = raretes("tranches_h2_rarete")
    m = E.modele(f"cas_F_{config}", annee, ws, statuts=statuts(config), ntc=ntc(frontiere, delta_gw, annee),
                 valeur_h2=V("valeur_h2"), defaillance=V("defaillance"), rendement_step=V("rendement_step"),
                 rendement_batterie=V("rendement_batterie"), hurdle=V("hurdle"), **kw)
    lp = solve_with_extra_constraints(m, E.hooks(m))
    poids = m.meta["poids"]
    pr = E.prix_zones(m, lp)
    fl = E.flux(m, lp)
    out = {"config": config, "frontiere": frontiere or "", "delta_gw": delta_gw, "ws": "+".join(ws),
           "cout_pondere": _pondere(E.couts_par_annee(m, lp), poids)}
    for z in ("FR", "ES", "DE"):
        out[f"prix_{z}"] = _pondere({y: p.mean() for y, p in pr[z].items()}, poids)
    for x in FRONTIERES:
        r = {y: E.rente_par_mw(pr["FR"][y], pr[x][y]) for y in poids}
        out[f"rente_mw_FR{x}"] = _pondere({y: sum(v) for y, v in r.items()}, poids)        # €/MW/an, deux sens
        out[f"rente_mw_FR{x}_export"] = _pondere({y: v[0] for y, v in r.items()}, poids)   # FR → X
        f = fl.get(tuple(sorted(("FR", x))))
        if f is not None:  # > 0 : la France exporte
            sens = 1 if sorted(("FR", x))[0] == "FR" else -1
            out[f"flux_FR{x}_twh"] = _pondere({y: sens * v.sum() / 1e6 for y, v in f.items()}, poids)
            out[f"rente_realisee_FR{x}"] = _pondere(
                {y: float((sens * v * (pr[x][y] - pr["FR"][y])).sum()) for y, v in f.items()}, poids)  # €/an
    # rente sur toutes les frontières modélisées (un transfert) et paiements des consommateurs de chaque zone modélisée
    out["rente_totale"] = _pondere({y: sum(float((x[y] * (pr[b][y] - pr[a][y])).sum()) for (a, b), x in fl.items())
                                    for y in poids}, poids)
    for z, v in paiements_consommateurs(m, pr).items():
        out[f"conso_{z}"] = _pondere(v, poids)
    out["prix_max_FR"] = float(max(p.max() for p in pr["FR"].values()))
    out["defaillance_mwh"] = _pondere({y: float(lp.solution["operation_load_shedding_power"].sel(
        resource=E.ELEC, year_op=y).sum()) for y in poids}, poids)
    out["temps"] = {**m.solve_times, "variables": int(lp.nvars), "contraintes": int(lp.ncons),
                    "total_s": time.perf_counter() - t0}
    if garder_prix:
        out["prix"] = pr
        out["poids"] = poids
        out["bilan"] = E.bilan_zones(m, lp)
    return out


# --------------------------------------------------------------------------- la formule sur les prix publiés

JEUX = ("tyndp2024", "tyndp2026", "etage1_tyndp2026")


def rentes_jeux(annees=(2030, 2035, 2040), jeux=JEUX, frontieres=FRONTIERES) -> pd.DataFrame:
    """La rente par MW ``Σ_t |p_X − p_FR|`` (et chaque sens) sous chaque série publiée qui a FR et X au même
    scénario, à la même année météo : aucune résolution, la formule de l'analyse coûts-bénéfices du TYNDP, lue sur les prix."""
    rows = []
    for jeu in jeux:
        df = prices.read_set(jeu)
        c = prices.CENTRAL[jeu]
        for annee in annees:
            d = df[df.annee == annee]
            cle = d[["scenario", "meteo"]].drop_duplicates()
            for sc, me in cle.itertuples(index=False):
                zs = set(d[(d.scenario == sc) & (d.meteo == me)].zone)
                if "FR" not in zs:
                    continue
                pfr = prices.load_prices(jeu, sc, "FR", annee, me)["import_price"].to_numpy().astype(float)
                cc = c.get(annee) if isinstance(c, dict) else c
                for x in frontieres:
                    if x not in zs:
                        continue
                    px = prices.load_prices(jeu, sc, x, annee, me)["import_price"].to_numpy().astype(float)
                    r1, r2 = E.rente_par_mw(pfr, px)
                    rows.append({"jeu": jeu, "scenario": sc, "annee": annee, "meteo": me, "frontiere": x,
                                 "central": cc is not None and cc[0] == sc,
                                 "prix_FR": float(pfr.mean()), "prix_X": float(px.mean()),
                                 "rente_mw": r1 + r2, "rente_mw_export": r1, "rente_mw_import": r2,
                                 "heures_ecart": int((np.abs(px - pfr) > 1).sum())})
    return pd.DataFrame(rows)


if __name__ == "__main__":  # un point de chaque méthode, une année météo
    import logging

    logging.disable(logging.WARNING)
    ws = ["WS037"]
    b = resoudre("europe", ws=ws, garder_prix=True)
    print(b["bilan"].round(1).to_string(index=False))
    r = resoudre("europe", "ES", 1.0, ws=ws)
    mi = resoudre("france_miroir", ws=ws, prix_miroir=b["prix"])
    mr = resoudre("france_miroir", "ES", 1.0, ws=ws, prix_miroir=b["prix"])
    print(f"+1 GW FR-ES : multi-nœuds {(b['cout_pondere'] - r['cout_pondere']) / 1e6:.0f} M€/an, "
          f"France seule au prix du multi-nœuds {(mi['cout_pondere'] - mr['cout_pondere']) / 1e6:.0f} M€/an, "
          f"premier ordre {b['rente_mw_FRES'] * 1000 / 1e6:.0f} M€/an ; coût annualisé {cout_annuel_mw() * 1000 / 1e6:.0f} M€/an")
    print({k: round(v, 1) for k, v in b["temps"].items()})
