"""Cas A — Batteries : que rapporte l'arbitrage au n-ième GW ? Le modèle.

Une flotte de batteries en France, face au prix horaire d'un jeu de prix (``data/prix/``) : elle achète
quand le prix est bas et revend quand il est haut. Périmètre : **l'énergie seule** (arbitrage sur le prix
horaire du jeu), sans services système (FCR, aFRR), sans mécanisme de capacité, sans tarif de réseau ni usure
des cellules.

Deux usages :

- :func:`arbitrage` — revenu par kW d'une flotte de taille donnée, sur une ou plusieurs séries de prix à la
  fois (chacune est une année d'exploitation de pommes, indépendante des autres) et pour plusieurs durées.
  ``depth = 0`` : preneuse de prix, le revenu par kW ne dépend pas de la taille de la flotte.
  ``depth > 0`` : la flotte déplace le prix (:func:`pommes_cases.blocks.price_depth_hook`) ; le revenu par kW
  ne dépend alors que de ``σ = depth × taille``, la baisse du prix quand toute la flotte décharge à pleine
  puissance.
- :func:`optimal_fleet` — pommes choisit lui-même la taille de la flotte, à coût d'investissement donné, sur un
  marché de profondeur donnée (contrôle de la courbe « revenu du n-ième GW »).

Le revenu est compté au **prix d'équilibre** ``p_t − s·x_t`` (``x_t`` : injection nette de la flotte) : c'est
ce que touche chaque propriétaire d'une flotte concurrentielle.
"""

from __future__ import annotations

import sys
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd

ICI = Path(__file__).resolve().parent
REPO = ICI.parent
sys.path.insert(0, str(REPO))
from pommes_cases import prices  # noqa: E402
from pommes_cases.blocks import ZONE, price_depth_hook, price_zone_model  # noqa: E402
from pommes_cases.hypotheses import load_hypotheses  # noqa: E402
from pommes_cases.solve import solve_with_extra_constraints  # noqa: E402
from pommes_craft import StorageTechnology  # noqa: E402

H = load_hypotheses(ICI / "hypotheses.yaml")
ETA_OUT = float(H.value("rendement"))  # rendement aller-retour : 1 MWh soutiré rend ETA_OUT MWh
N_BLOCKS = int(H.value("paliers"))
PLAFOND = float(H.value("plafond"))  # €/MWh : une heure à ce prix ou plus est « au plafond » (défaillance)


# --------------------------------------------------------------------------- prix


@dataclass(frozen=True)
class Serie:
    """Une série de prix français d'un jeu : ``jeu, scenario, annee, meteo`` (comme ``load_prices``)."""

    jeu: str
    scenario: str
    annee: int
    meteo: str | None = None

    @property
    def label(self) -> str:
        return f"{self.jeu}|{self.scenario}|{self.annee}|{self.meteo}"

    def prix(self) -> np.ndarray:
        return prices.load_prices(self.jeu, self.scenario, "FR", self.annee, self.meteo)["import_price"].to_numpy()


def sans_plafond(p: np.ndarray) -> np.ndarray:
    """Les heures au plafond (≥ ``PLAFOND``, défaillance) ramenées au plus haut prix hors plafond de l'année."""
    p = np.asarray(p, dtype=float)
    hors = p[p < PLAFOND]
    return np.where(p >= PLAFOND, hors.max() if hors.size else PLAFOND, p)


# --------------------------------------------------------------------------- coûts


def annuite(taux: float, duree: float) -> float:
    """Facteur d'annuité : coût annuel d'un euro investi, remboursé sur ``duree`` ans au taux ``taux``."""
    return taux / (1 - (1 + taux) ** -duree) if taux else 1 / duree


COUTS = ("tyndp2024", "nrel_2030", "bnef_europe", "bnef_chine")  # les variantes de la page
PENTE = float(H.value("profondeur"))  # €/MWh par GW, calibrée (calibration.py)
_V = lambda k: float(H.value(k))  # noqa: E731


def facteur_cout(variante: str) -> float:
    """Facteur appliqué aux deux composantes (puissance, énergie) de l'investissement du TYNDP : le prix d'un système
    de 4 h de la variante (converti en €/kW), rapporté à celui du TYNDP pour 4 h (``cout_puissance + 4 × cout_energie``)."""
    ref_4h = _V("cout_puissance") + 4 * _V("cout_energie")  # €/kW
    usd = {"nrel_2030": ("nrel_2030_usd", "change_2024"), "bnef_europe": ("bnef_europe_usd", "change"),
           "bnef_chine": ("bnef_chine_usd", "change")}
    if variante == "tyndp2024":
        return 1.0
    if variante == "tyndp2024_doc":
        return _V("tyndp2024_doc_capex_4h") / 1000 / ref_4h
    prix, change = usd[variante]
    return _V(prix) * 4 / _V(change) / ref_4h


def cout_annuel(duree_h: float, variante: str = "tyndp2024", taux: float | None = None,
                duree_vie: float | None = None) -> float:
    """Coût annuel d'une batterie, en €/kW/an : annuité de l'investissement (puissance + énergie) + coût fixe.

    ``variante`` : ``tyndp2024`` (millésime 2030 du TYNDP 2024, repris par pommes-tyndp), ``nrel_2030`` (projection
    moyenne 2030 du NREL, source ouverte), ``bnef_europe`` ou ``bnef_chine`` (prix observés en 2025, 4 h clés en
    main), mis à l'échelle sur la décomposition puissance/énergie du TYNDP, au taux, à la durée de vie et au coût fixe
    du TYNDP ; ``tyndp2024_doc`` : les valeurs du document du TYNDP 2024 (investissement de 4 h, 30 ans, exploitation
    en part de l'investissement). ``taux``, ``duree_vie`` : sensibilités (défaut : celles de ``hypotheses.yaml``).
    """
    cp, ce = _V("cout_puissance"), _V("cout_energie")  # €/kW, €/kWh
    inv = facteur_cout(variante) * (cp + ce * duree_h)
    taux = _V("taux") if taux is None else taux
    if variante == "tyndp2024_doc":
        vie = _V("tyndp2024_doc_duree") if duree_vie is None else duree_vie
        return annuite(taux, vie) * inv + _V("tyndp2024_doc_om") / _V("tyndp2024_doc_capex_4h") * inv
    vie = _V("duree_vie") if duree_vie is None else duree_vie
    return annuite(taux, vie) * inv + _V("cout_fixe") / 1000


# --------------------------------------------------------------------------- modèle


def _batterie(nom: str, duree_h: float, puissance_mw: float | None, cout: str | None = None,
              puissance_max_mw: float | None = None) -> StorageTechnology:
    """Une batterie : puissance fixée (``puissance_mw``), ou choisie par pommes jusqu'à ``puissance_max_mw``."""
    commun = dict(factor_in={"electricity": -1.0}, factor_out={"electricity": ETA_OUT}, factor_keep={"electricity": 0.0},
                  dissipation=0.0, energy_to_power_ratio=float(duree_h))
    if puissance_mw is not None:  # taille imposée : l'investissement n'entre pas dans l'objectif
        return StorageTechnology(name=nom, invest_cost_power=0.0, invest_cost_energy=0.0, life_span=1000.0,
                                 power_capacity_investment_min=puissance_mw, power_capacity_investment_max=puissance_mw,
                                 **commun)
    k = facteur_cout(cout)
    return StorageTechnology(name=nom, invest_cost_power=k * float(H.value("cout_puissance")) * 1000,
                             invest_cost_energy=k * float(H.value("cout_energie")) * 1000,
                             fixed_cost_power=float(H.value("cout_fixe")), finance_rate=float(H.value("taux")),
                             life_span=float(H.value("duree_vie")), power_capacity_investment_min=0.0,
                             power_capacity_investment_max=puissance_max_mw, **commun)


def _revenus(lp, techs: dict[str, float], labels: dict[int, str], p: dict[int, np.ndarray], depth: float,
             puissance_mw: dict[str, float]) -> pd.DataFrame:
    """Revenus par kW et par an de chaque batterie, au prix du jeu et au prix d'équilibre."""
    gen = lp.solution["operation_storage_net_generation"].sel(area=ZONE, resource="electricity")
    rows = []
    for y, label in labels.items():
        x_tech = {t: gen.sel(storage_tech=t, year_op=y).values for t in techs}  # MW injectés (> 0) ou soutirés (< 0)
        x = sum(x_tech.values())
        p_eq = p[y] - depth * x  # prix d'équilibre de chaque heure
        haut = p[y] >= PLAFOND
        for t, duree in techs.items():
            kw = puissance_mw[t] * 1000
            if kw <= 0:
                rows.append({"serie": label, "duree_h": duree, "puissance_gw": 0.0})
                continue
            xt = x_tech[t]
            rows.append({
                "serie": label, "duree_h": duree, "puissance_gw": puissance_mw[t] / 1000,
                "revenu": float((p_eq * xt).sum() / kw),  # €/kW/an
                "revenu_prix_jeu": float((p[y] * xt).sum() / kw),  # au prix du jeu, sans l'effet de la flotte
                "revenu_heures_plafond": float((p_eq * xt)[haut].sum() / kw),
                "cycles": float(np.clip(xt, 0, None).sum() / (kw / 1000 * duree * ETA_OUT)),
                "h_plafond": int(haut.sum()),
            })
    return pd.DataFrame(rows)


def arbitrage(series: dict[str, np.ndarray], durees=(1, 2, 4), puissance_gw: float = 1.0, sigma: float = 0.0,
              n_blocks: int = N_BLOCKS) -> tuple[pd.DataFrame, dict]:
    """Revenu par kW d'une flotte de ``puissance_gw`` GW sur chaque série de ``series`` (``{étiquette: prix}``).

    ``sigma`` (€/MWh) : baisse du prix quand toute la flotte injecte à pleine puissance (pente
    ``s = sigma / puissance``, en ``n_blocks`` paliers). Avec ``sigma > 0``, une seule durée à la fois : les
    batteries de durées différentes se partageraient le même marché. Renvoie le tableau des revenus et les
    temps de construction et de résolution.
    """
    if sigma and len(durees) != 1:
        raise ValueError("sigma > 0 : une seule durée à la fois")
    labels = dict(enumerate(series, start=1))
    p = {y: np.asarray(series[lab], dtype=float) for y, lab in labels.items()}
    model, area = price_zone_model("cas_A", p)
    mw = puissance_gw * 1000
    techs = {f"batterie_{d:g}h": float(d) for d in durees}
    with model.context():
        for t, d in techs.items():
            area.add_component(_batterie(t, d, mw))
    depth = sigma / mw if sigma else 0.0
    lp = solve_with_extra_constraints(model, price_depth_hook(depth, mw / n_blocks, n_blocks))
    df = _revenus(lp, techs, labels, p, depth, {t: mw for t in techs})
    df["sigma"], df["s_par_gw"] = sigma, sigma / puissance_gw
    return df, {**model.solve_times, "variables": int(lp.nvars), "contraintes": int(lp.ncons)}


def optimal_fleet(prix: np.ndarray, s_par_gw: float, duree_h: float = 2.0, cout: str = "tyndp2024",
                  max_gw: float = 30.0, palier_gw: float = 0.25) -> dict:
    """Taille de flotte choisie par pommes, à coût ``cout``, sur un marché de pente ``s_par_gw`` (€/MWh par GW).

    Les paliers ont une largeur fixe (``palier_gw``) : la flotte n'est pas connue d'avance. La taille trouvée
    est celle où le revenu du dernier kW, au prix d'équilibre, égale son coût annuel.
    """
    model, area = price_zone_model("cas_A_invest", {2030: np.asarray(prix, dtype=float)}, year_dec=2030 + int(H.value("duree_vie")))
    with model.context():
        area.add_component(_batterie("batterie", duree_h, None, cout=cout, puissance_max_mw=max_gw * 1000))
    n = int(np.ceil(max_gw / palier_gw)) + 1
    lp = solve_with_extra_constraints(model, price_depth_hook(s_par_gw / 1000, palier_gw * 1000, n))
    mw = float(lp.solution["planning_storage_power_capacity"].sum().values)
    df = _revenus(lp, {"batterie": duree_h}, {2030: "invest"}, {2030: np.asarray(prix, dtype=float)}, s_par_gw / 1000,
                  {"batterie": mw})
    return {"puissance_gw": mw / 1000, "revenu": float(df.revenu.iloc[0]) if mw > 0 else None,
            "cout": cout_annuel(duree_h, cout), **model.solve_times}


if __name__ == "__main__":  # un point : TYNDP 2026 NT+, 2030, preneuse de prix
    s = Serie("tyndp2026", "NT+", 2030)
    df, t = arbitrage({s.label: s.prix()})
    print(df.round(2).to_string(index=False))
    print({k: round(v, 1) if isinstance(v, float) else v for k, v in t.items()})
    print({d: round(cout_annuel(d), 1) for d in (1, 2, 4)}, "€/kW/an (TYNDP 2024, millésime 2030)")
