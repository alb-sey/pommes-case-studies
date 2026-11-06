"""Contrôles du gabarit et des cas : fichiers conformes, modèle juste sur un prix dont on connaît la réponse.

    python tests/test_cases.py          # ou : pytest tests/
"""

from __future__ import annotations

import json
import logging
import sys
from pathlib import Path

import numpy as np

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(REPO / "A_batteries"))
logging.disable(logging.WARNING)
from pommes_cases.card import all_cards, load_card  # noqa: E402
from pommes_cases.hypotheses import load_hypotheses  # noqa: E402
from pommes_cases.page import _REMOTE, MARKER  # noqa: E402
from pommes_cases.results import MAX_SOLVES  # noqa: E402

CASES = [p.parent for p in REPO.glob("*/card.yaml")]


def test_cartes_et_hypotheses():
    assert {c.name for c in CASES} >= {"_gabarit", "A_batteries"}
    for c in CASES:
        load_card(c / "card.yaml")
        load_hypotheses(c / "hypotheses.yaml")
    assert [c["id"] for c in all_cards()] == sorted(c["id"] for c in all_cards())  # le gabarit n'y est pas
    assert "X" not in [c["id"] for c in all_cards()]


def test_pages_autonomes_et_grilles_bornees():
    for c in CASES:
        modele = (c / "page_modele.html").read_text(encoding="utf-8")
        assert MARKER in modele and not _REMOTE.search(modele), c.name
        if (c / "page.html").exists():
            assert not _REMOTE.search((c / "page.html").read_text(encoding="utf-8")), c.name
        if (c / "results.json").exists():
            assert json.loads((c / "results.json").read_text())["meta"]["n_resolutions"] <= MAX_SOLVES, c.name


def test_arbitrage_valeur_analytique():
    """Prix à 0 €/MWh la nuit et 100 €/MWh le jour : une batterie de 2 h fait un cycle par jour.

    Elle soutire 2 MWh par MW à 0 €/MWh et en rend 2 × η à 100 €/MWh : 200 η €/MW/jour, soit 365 × 0,2 × η €/kW/an.
    """
    import model as M

    p = np.tile(np.r_[np.zeros(12), np.full(12, 100.0)], 365)
    rev, _ = M.arbitrage({"deux_niveaux": p}, durees=(2,))
    attendu = 365 * 200 * M.ETA_OUT / 1000
    assert abs(rev.revenu.iloc[0] - attendu) < 1e-6 * attendu, (rev.revenu.iloc[0], attendu)
    assert abs(rev.cycles.iloc[0] - 365) < 1e-6


def test_profondeur_ne_depend_que_de_sigma():
    """Le revenu par kW d'une flotte sur un marché de pente s ne dépend que de σ = s × taille."""
    import model as M

    p = 50 + 40 * np.sin(np.arange(8760) * 2 * np.pi / 24)
    r1, _ = M.arbitrage({"sinus": p}, durees=(2,), puissance_gw=2.0, sigma=10.0)
    r2, _ = M.arbitrage({"sinus": p}, durees=(2,), puissance_gw=10.0, sigma=10.0)
    r0, _ = M.arbitrage({"sinus": p}, durees=(2,), puissance_gw=10.0)
    assert abs(r1.revenu.iloc[0] - r2.revenu.iloc[0]) < 1e-4
    assert r1.revenu.iloc[0] < r0.revenu.iloc[0]  # la flotte creuse l'écart qui la paie


def test_cout_annuel():
    import model as M

    a = 0.04 / (1 - 1.04 ** -25)
    assert abs(M.cout_annuel(2) - (a * (192 + 2 * 171) + 0.65)) < 1e-9


if __name__ == "__main__":
    for name, f in list(globals().items()):
        if name.startswith("test_"):
            f()
            print("ok", name)
