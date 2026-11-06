"""Cas X — <question>. Le modèle.

Une installation face au prix horaire d'un jeu de prix (``data/prix/``), construite avec pommes_craft et résolue
par HiGHS. Le crochet de :func:`pommes_cases.solve.solve_with_extra_constraints` ajoute, avant le solve, ce que
pommes ne sait pas écrire (paliers de prix, corrélation horaire, quota…) ; ici, rien.
"""

from __future__ import annotations

import sys
from pathlib import Path

ICI = Path(__file__).resolve().parent
sys.path.insert(0, str(ICI.parent))
from pommes_cases.blocks import ZONE, price_zone_model  # noqa: E402
from pommes_cases.hypotheses import load_hypotheses  # noqa: E402
from pommes_cases.prices import load_prices  # noqa: E402
from pommes_cases.solve import solve_with_extra_constraints  # noqa: E402
from pommes_craft import StorageTechnology  # noqa: E402

H = load_hypotheses(ICI / "hypotheses.yaml")


def run(jeu: str = "tyndp2026", scenario: str = "NT+", annee: int = 2030, add_fn=None) -> dict:
    """Résout le cas sur une série de prix française ; renvoie les grandeurs que lisent la grille et la page."""
    p = load_prices(jeu, scenario, "FR", annee)["import_price"].to_numpy()
    model, area = price_zone_model("cas_X", {annee: p})
    mw = float(H.value("puissance"))
    with model.context():  # remplacer par l'installation du cas
        area.add_component(StorageTechnology(
            name="installation", factor_in={"electricity": -1.0}, factor_out={"electricity": float(H.value("rendement"))},
            factor_keep={"electricity": 0.0}, energy_to_power_ratio=2.0, invest_cost_power=0.0, invest_cost_energy=0.0,
            life_span=1000.0, power_capacity_investment_min=mw, power_capacity_investment_max=mw))
    lp = solve_with_extra_constraints(model, add_fn)
    x = lp.solution["operation_storage_net_generation"].sel(area=ZONE, resource="electricity").squeeze().values
    return {"jeu": jeu, "scenario": scenario, "annee": annee, "revenu_eur": float((p * x).sum()), **model.solve_times}


if __name__ == "__main__":
    print(run())
