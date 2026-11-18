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


def test_tarifs_equivalents():
    """Les trois équivalents des tarifs de H sur une courbe de prix : moyenne, 50 % et 25 % d'heures les moins chères."""
    import numpy as np
    p = np.arange(8, 0, -1, dtype=float)          # 8 heures : 8, 7, …, 1 €/MWh
    e = B.tarifs_equivalents(p)
    assert proche(e["tarif_moyen"], 4.5) and proche(e["tarif_50"], 2.5) and proche(e["tarif_25"], 1.5)


def test_deltas_retour():
    """Convention retour (18/11/2026) : un écart par tarif, celui que la demande ajoutée provoque dans L ; nul à 0 GW."""
    ref = {"tarif_moyen": 49.71, "tarif_50": 24.67, "tarif_25": 14.47}      # L à 0 GW, 2035 (préparation du 18/11)
    gw = {"tarif_moyen": 50.12, "tarif_50": 25.48, "tarif_25": 15.21}       # L à 1,58 GW (100 €/t, itération 1)
    assert B.deltas_retour(ref, ref) == dict.fromkeys(B.EQUIVALENTS, 0.0)
    d = B.deltas_retour(gw, ref)
    assert set(d) == set(B.EQUIVALENTS)
    assert proche(d["electricity"], 0.41, 1e-6) and proche(d["electricity_50%_LF"], 0.81, 1e-6)
    assert proche(d["electricity_25%_LF"], 0.74, 1e-6)
    t = B.ligne_deltas(d, {"electricity": 57.48, "electricity_50%_LF": 26.29, "electricity_25%_LF": 16.33})
    assert proche(t["tarif_h_25"], 16.33 + 0.74, 1e-6)


def test_prix_variante_un_ecart_par_tarif():
    """Cas H : un delta_elec en dict ajoute à chaque tarif son propre écart, réseau gardé ; un float, le même aux trois."""
    M = B.Mh()
    p24 = {r: 50.0 for r in M.TARIFS} | {"methane": 400.0}
    base = M.prix_variante(M.Variante("a"), p24)
    d = {"electricity": 1.0, "electricity_50%_LF": 2.0, "electricity_25%_LF": 3.0}
    q = M.prix_variante(M.Variante("b", delta_elec=d), p24)
    t = M.tarifs_jeu("tyndp2026").loc[B.ANNEE]
    for r in M.TARIFS:
        assert proche(base[r][B.ANNEE], float(t[r]) + M.V("reseau"))           # réseau compté
        assert proche(q[r][B.ANNEE] - base[r][B.ANNEE], d[r])
    f = M.prix_variante(M.Variante("c", delta_elec=2.0), p24)
    assert all(proche(f[r][B.ANNEE] - base[r][B.ANNEE], 2.0) for r in M.TARIFS)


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
    """S'il est là, le results.json de la boucle est lisible, borné à 50 résolutions, et porte ses trois tables ; écarts
    nuls à CO₂ nul et tarifs de H jamais sous le réseau."""
    f = REPO / "boucle_HL" / "results.json"
    if not f.exists():
        return
    r = read_results(f)
    assert r["meta"]["n_resolutions"] <= 50
    assert r["meta"]["iterations"] >= 3 and r["meta"]["annee"] == 2035
    aller, retour, conv = r["tables"]["aller"], r["tables"]["retour"], r["tables"]["convergence"]
    assert aller and retour and conv
    assert {row["iteration"] for row in conv} == set(range(1, r["meta"]["iterations"] + 1))
    for row in retour:
        if row["co2"] == 0:
            assert row["delta_elec"] == row["delta_elec_50"] == row["delta_elec_25"] == 0.0
        assert min(row["tarif_h"], row["tarif_h_50"], row["tarif_h_25"]) >= r["meta"]["reseau"]
    for row in aller:
        assert row["tarif_25"] <= row["tarif_50"] <= row["tarif_moyen"]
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
