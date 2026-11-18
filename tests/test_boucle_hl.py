"""Tests de la boucle H ↔ L (``boucle_HL/``) : conventions, lecture des résultats du cas H, conversion GW, retour du
prix, une résolution du cas L à plat (analytique), et — s'il est là — le ``results.json`` de la boucle.

    python tests/test_boucle_hl.py          # ou : pytest tests/ ; ≈ 30 s (une résolution de la France de 2035)
"""

from __future__ import annotations

import importlib.util
import logging
import math
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(REPO / "boucle_HL"))
logging.disable(logging.WARNING)

import boucle as B  # noqa: E402  (import léger : les modèles des cas H et L sont chargés paresseusement)
from pommes_cases.results import read_results  # noqa: E402


def proche(a: float, b: float, rel: float = 1e-9) -> bool:
    return math.isclose(a, b, rel_tol=rel, abs_tol=1e-9)


def test_hypotheses_et_conventions():
    """Les deux conventions de la boucle sont écrites, avec un statut autorisé, et les paramètres sont cohérents."""
    ids = {h["id"] for _, h in B.H if isinstance(h, dict)}
    for requis in ("jeu", "annee", "co2_points", "configs", "config_retour", "iterations", "kwh_par_gw_an",
                   "convention_supplement", "convention_retour"):
        assert requis in ids, requis
    statuts = {h["statut"] for _, h in B.H if isinstance(h, dict)}
    assert statuts <= {"vérifié", "calculé", "lu sur figure", "repris", "choix du cas", "mémoire"}, statuts
    assert B.CONFIG_RETOUR in B.CONFIGS
    assert B.KWH_GW == 8760 / 1000
    assert B.ANNEE == 2035 and B.JEU == "tyndp2026"
    assert 0.0 in B.POINTS


def test_elec_resultats_du_cas_h():
    """La lecture des séries elec_<secteur> de H à 2035 retrouve les totaux du balayage (régression chiffrée)."""
    res = read_results(REPO / "H_industrie_co2" / "results.json")
    i = res["meta"]["annees"].index(B.ANNEE)
    var = {v["etiquette"]: v for v in res["tables"]["variantes"]}
    tot = {p: B.elec_totale(B.elec_resultats(var[f"{B.JEU}|co2_{p:g}"], i)) / 1e6 for p in (0, 100, 200)}
    assert proche(tot[0], 17.4, 5e-2), tot       # TWh, grille du 18/11/2026
    assert proche(tot[100], 31.2, 5e-2), tot
    assert proche(tot[200], 49.7, 5e-2), tot
    assert tot[200] > tot[100] > tot[0]


def test_supplement_et_conversion_gw():
    """Convention aller : supplément = écart à la variante à CO₂ nul ; GW = TWh ÷ 8,76, borné à zéro."""
    ref = {"elec_acier": 4.68e6, "elec_ciment": 2.62e6, "elec_verre": 2.37e6, "elec_hydrogene": 0.12e6,
           "elec_ammoniac": 0.79e6, "elec_methanol": 5.08e6, "elec_olefines": 1.72e6}
    co2_100 = dict(ref, elec_hydrogene=1.72e6, elec_olefines=6.44e6, elec_methanol=10.91e6, elec_ciment=4.31e6)
    assert B.supplement_gw(ref, ref) == 0.0                       # à CO₂ nul, rien n'est ajouté
    d = (B.elec_totale(co2_100) - B.elec_totale(ref)) / 1e6
    assert proche(B.supplement_gw(co2_100, ref), d / B.KWH_GW)
    assert B.supplement_gw({"elec_acier": 1e6}, {"elec_acier": 2e6}) == 0.0   # borné à zéro


def test_delta_retour():
    """Convention retour : delta_elec = prix payé dans L − (tarif du jeu + réseau)."""
    assert proche(B.delta_retour(60.0, 50.0, 6.0), 4.0)
    assert proche(B.delta_retour(42.0, 50.0, 6.0), -14.0)


def test_france_ruban_analytique():
    """Cas L, un point à plat : à 2 GW moyens en ruban, l'industrie paie le prix moyen (consommation constante) et
    tire 2 × 8,76 TWh. ≈ 15 s."""
    M = B.Ml()
    b, t = M.france("rigide", 2.0)
    assert len(b) == 3                                             # les trois années météo empilées
    for r in b.itertuples():
        assert proche(r.prix_paye_ind, r.prix_moyen, 1e-9), (r.ws, r.prix_paye_ind, r.prix_moyen)
        assert proche(r.ind_twh, 2.0 * B.KWH_GW, 1e-9)
    assert t["variables"] > 0


def test_results_de_la_boucle_si_present():
    """S'il est là, le results.json de la boucle est lisible, borné à 30 résolutions, et porte les deux tables."""
    f = REPO / "boucle_HL" / "results.json"
    if not f.exists():
        return
    r = read_results(f)
    assert r["meta"]["n_resolutions"] <= 30
    assert r["meta"]["iterations"] >= 1 and r["meta"]["annee"] == 2035
    aller, retour = r["tables"]["aller"], r["tables"]["retour"]
    assert aller and retour
    assert {row["iteration"] for row in aller} == set(range(1, r["meta"]["iterations"] + 1))
    assert any(row["iteration"] == 0 for row in retour)            # la référence (grille de H) est dedans
    for row in aller:
        assert row["gw"] >= 0 and row["config"] in r["meta"]["configs"]
    for row in retour:
        assert row["elec_h_twh"] >= 0 and set(row["familles_steel"]) <= {"fossile", "captage", "hydrogène",
                                                                         "électrique", "biomasse", "recyclage"}


if __name__ == "__main__":
    for name, f in list(globals().items()):
        if name.startswith("test_"):
            f()
            print("ok", name)
