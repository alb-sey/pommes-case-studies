"""Tests du cas 3 (``03_simplifications/``) : hypothèses et carte, sondes sur des prix donnés à la main, crochets qui
mordent, la base et la référence de WS037, et — s'il est là — le ``results.json`` de la grille.

    python tests/test_cas_3.py          # ou : pytest tests/ ; ≈ 20 s (deux résolutions de la France de 2035, une année)
"""

from __future__ import annotations

import importlib.util
import json
import logging
import math
import sys
from pathlib import Path

import numpy as np

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO))
logging.disable(logging.WARNING)
from pommes_cases.card import load_card  # noqa: E402

ICI = REPO / "03_simplifications"
_spec = importlib.util.spec_from_file_location("model_03_simplifications", ICI / "model.py")
M = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = M
_spec.loader.exec_module(M)


def test_hypotheses_et_carte():
    """Les interrupteurs balayés sont ceux du Tranché du 23/11/2026, en « choix du cas » ; la carte est conforme."""
    assert load_card(ICI / "card.yaml")["id"] == "3"
    assert M.V("planchers") == [0.5, 0.7] and M.V("rampes") == [0.05, 0.2]
    for k in ("planchers", "rampes", "pentes", "defaillance"):
        assert M.H.get(k)["statut"] == "choix du cas", k
    assert M.WS == ["WS032", "WS037", "WS059"] and set(M.JEUX) == {"tyndp2026", "etage1"}
    assert math.isclose(M.seuil_electrolyseur(), 42.0, rel_tol=1e-9)
    assert math.isclose(M.couts_batterie()["tyndp2024"], 34.83, abs_tol=0.01)
    assert math.isclose(M.couts_batterie()["bnef_europe"], 25.10, abs_tol=0.01)


def test_sondes_analytiques():
    """Sondes sur un prix donné à la main : marge de l'électrolyseur, rente de la turbine, prix capté, part de l'écart."""
    cv = M.cout_variable_turbine()
    p = np.full(8760, 50.0)
    p[:100], p[100:110] = 2.0, cv + 30.0                     # 100 h à 2 €/MWh, 10 h à 30 €/MWh au-dessus de la turbine
    s = M.sondes(p, "WS037")
    assert s["heures_bas"] == 100 and s["electrolyseur_heures"] == 100
    assert math.isclose(s["electrolyseur_marge"], 100 * (42.0 - 2.0) / 1000, rel_tol=1e-9)
    assert math.isclose(s["turbine_rente"], 10 * 30.0 / 1000, rel_tol=1e-9)
    plat = M.sondes(np.full(8760, 40.0), "WS037")
    assert math.isclose(plat["solaire_prix_capte"], 40.0) and math.isclose(plat["solaire_facteur_valeur"], 1.0)
    assert M.part_ecart(15.0, 10.0, 20.0) == 0.5 and math.isnan(M.part_ecart(1.0, 2.0, 2.0))


def test_base_reference_et_crochets():
    """WS037, voisins au prix du TYNDP 2026 : la batterie gagne 18,64 €/kW/an sur le prix du modèle, 24,4 sur le prix
    publié ; la production minimale à 70 % et la rampe mordent ; les lacs à l'année turbinent leur budget."""
    vu = {}
    _, base, _ = M.resoudre(["WS037"])
    _, rig, _ = M.resoudre(["WS037"], plancher_nucleaire=0.7, rampe=0.05, lacs="annee",
                           crochet=lambda lp, params: vu.setdefault("lp", lp))
    bat, _ = M.sonde_batterie({"base": base["WS037"], "reference": M.reference("tyndp2026", "WS037")})
    r = dict(zip(bat.etiquette, bat.revenu))
    assert abs(r["base"] - 18.64) < 0.01, r
    assert abs(r["reference"] - 24.4) < 0.05, r
    sol = vu["lp"].solution
    nuc = sol["operation_conversion_power"].sel(area="FR", conversion_tech="nucleaire").values.ravel()
    an = M.annees(["WS037"])[1]
    cap = M.parc()["capacite_nucleaire"]
    assert (nuc >= 0.7 * cap * an.nucleaire_dispo - 1e-3).all()
    assert np.abs(np.diff(nuc)).max() <= 0.05 * cap + 1e-3
    lac = sol["operation_conversion_power"].sel(area="FR", conversion_tech="lac").values.ravel()
    assert lac.sum() <= an.lac_hebdo.sum() + 1e-3 and lac.sum() > 0.95 * an.lac_hebdo.sum()
    assert not np.allclose(rig["WS037"], base["WS037"])


def test_resultats_de_la_grille():
    """S'il est là, ``results.json`` : 24 résolutions de la France et 3 de la sonde, la base et la référence de WS037,
    une part de l'écart nulle pour la base."""
    f = ICI / "results.json"
    if not f.exists():
        return
    res = json.loads(f.read_text())
    ids = [s["id"] for s in res["resolutions"]]
    assert len(ids) <= 30 and sum(not i.startswith("batterie") for i in ids) == 24 and len(ids) == 27
    rows = {(r["jeu"], r["variante"], r["ws"]): r for r in res["tables"]["series"]}
    assert abs(rows[("tyndp2026", "base", "WS037")]["batterie_revenu"] - 18.64) < 0.01
    assert abs(rows[("tyndp2026", "reference", "WS037")]["batterie_revenu"] - 24.44) < 0.01
    assert all(r["part_batterie_revenu"] == 0 for r in rows.values() if r["variante"] == "base")
    assert {r["jeu"] for r in rows.values()} == {"tyndp2026", "etage1", "aucun"}


if __name__ == "__main__":
    for name, f in list(globals().items()):
        if name.startswith("test_"):
            f()
            print("ok", name)
