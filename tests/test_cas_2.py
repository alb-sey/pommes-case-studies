"""Tests du cas 2 (résoudre plus vite sans changer la décision) : hypothèses lues, identité des duales, relaxation
sous le vrai coût, platitude et coupes année par année, bande cohérente avec le monolithe, lacs à la semaine plus
chers, Benders maison, travaux et reprise de la grille, provenance de results.json et mesure de la mémoire.

    python tests/test_cas_2.py          # ou : pytest tests/ ; ≈ 1 min (petites résolutions HiGHS d'une année)
"""

from __future__ import annotations

import functools
import importlib.util
import json
import logging
import math
import sys
import tempfile
import time
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO))
logging.disable(logging.WARNING)


@functools.lru_cache(maxsize=1)
def _modele():
    spec = importlib.util.spec_from_file_location("model_2", REPO / "02_resoudre" / "model.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)
    return mod


def test_hypotheses_lues():
    M = _modele()
    assert M.ANNEE == 2035 and M.FUTURS == {"A": 3000.0, "B": 20000.0}
    assert math.isclose(M.cout_turbine(), M.H.value("tac_annuel"), abs_tol=1.0)
    assert math.isclose(M.cout_variable_turbine(), M.H.value("tac_variable"), abs_tol=0.05)
    cp, ce = M.couts_batteries()
    assert math.isclose((cp + 2 * ce) / 1000, 34.8, abs_tol=0.05)  # 2 h : la valeur du cas A
    assert M.annees_meteo(3) == ["WS032", "WS037", "WS059"] and len(M.annees_meteo()) == 30


def test_duales_egalent_le_cout_annuel():
    """Une année (WS032), coupure à 20 000 €/MWh : la turbine est construite (≈ 0,3 GW) ; la somme sur les heures de la
    valeur duale de sa capacité égale son coût annuel (à l'optimum, son coût réduit est nul)."""
    M = _modele()
    r = M.resoudre(["WS032"], "B")
    assert r["turbine_gw"] > 0.1
    assert math.isclose(r["duales_turbine"]["WS032"], M.cout_turbine(), rel_tol=1e-6)
    assert math.isclose(r["revenu_turbine"]["revenu_eur_mw_an"], M.cout_turbine(), rel_tol=1e-6)


def test_relaxation_sous_le_vrai_cout():
    M = _modele()
    vrai = M.resoudre(["WS032"], "B")["cout_meur"]
    for b in (3, 24):
        assert M.resoudre(["WS032"], "B", "blocs", bloc=b)["cout_meur"] <= vrai + 1e-6


def test_platitude_et_coupes_annee_par_annee():
    """Une année à la fois : la décision optimale rejouée redonne l'optimum ; tout écart à la turbine coûte plus ;
    la coupe tirée de la valeur duale (evaluer) passe sous le coût vrai de part et d'autre (convexité)."""
    M = _modele()
    w = ["WS032"]
    r = M.resoudre(w, "B")
    bat = (r["batteries_gw"], r["batteries_gwh"])
    assert math.isclose(M.cout_decision(w, "B", r["turbine_gw"], bat)["cout_rejoue_meur"], r["cout_meur"], rel_tol=1e-7)
    lp = M.sous_problemes(w, "B")["WS032"]
    x = {"turbine": r["turbine_gw"] * 1e3, "batteries_mw": bat[0] * 1e3, "batteries_mwh": bat[1] * 1e3}
    c0, pente = M.evaluer(lp, x)
    assert math.isclose(c0, r["cout_meur"], rel_tol=1e-7)
    for d in (-200.0, 200.0):
        c, _ = M.evaluer(lp, {**x, "turbine": x["turbine"] + d})
        assert c >= c0 - 1e-6                                   # l'optimum est un minimum
        assert c >= c0 + pente["turbine"] * d - 1e-6            # la coupe est valide


def test_bande_coherente_avec_le_monolithe():
    """Une année, futur B : imposer la turbine du monolithe et réoptimiser les batteries redonne l'optimum ; imposer
    0 GW (capacité nulle) coûte plus, sans rendre le problème infaisable (la coupure reste possible, à son coût)."""
    M = _modele()
    w = ["WS032"]
    r = M.resoudre(w, "B")
    au_point = M.point_bande(w, "B", r["turbine_gw"])
    assert math.isclose(au_point["cout_meur"], r["cout_meur"], rel_tol=1e-6)
    nulle = M.point_bande(w, "B", 0.0)
    assert nulle["turbine_gw"] == 0.0 and nulle["cout_meur"] >= r["cout_meur"] - 1e-6


def test_lacs_a_la_semaine_plus_chers():
    """Une année, futur A : la décision optimale rejouée avec le budget hebdomadaire des lacs coûte au moins autant
    qu'avec le budget annuel (une contrainte de plus), et ce n'est pas un modèle infaisable."""
    M = _modele()
    w = ["WS032"]
    r = M.resoudre(w, "A")
    bat = (r["batteries_gw"], r["batteries_gwh"])
    annee = M.cout_decision(w, "A", r["turbine_gw"], bat)["cout_rejoue_meur"]
    semaine = M.cout_decision(w, "A", r["turbine_gw"], bat, lacs="semaine")["cout_rejoue_meur"]
    assert math.isclose(annee, r["cout_meur"], rel_tol=1e-7) and semaine >= annee - 1e-6


def test_benders_maison_converge():
    spec = importlib.util.spec_from_file_location("benders_maison_2", REPO / "02_resoudre" / "benders_maison.py")
    bm = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(bm)
    M = _modele()
    r = bm.benders_maison(["WS032"], "B", tol=1e-3, verbeux=False)
    vrai = M.resoudre(["WS032"], "B")["cout_meur"]
    assert r["borne_inf_meur"] <= vrai * (1 + 1e-6) and r["borne_sup_meur"] <= vrai * (1 + 1.1e-3)
    # la décision rendue est le meilleur plan évalué : rejouée au pas horaire, elle coûte la borne supérieure
    rejeu = M.cout_decision(["WS032"], "B", r["turbine_gw"], (r["batteries_gw"], r["batteries_gwh"]))
    assert math.isclose(rejeu["cout_rejoue_meur"], r["borne_sup_meur"], rel_tol=1e-6)


def _grille():
    spec = importlib.util.spec_from_file_location("grid_2", REPO / "02_resoudre" / "grid.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_grille_bornee_et_reprise_sur_le_meme_commit():
    """30 travaux au plus (la limite de write_results), tous différents ; une relance ne relit que les résolutions du
    même commit, et jamais l'ancien format sans commit."""
    G = _grille()
    jobs = G.travaux()
    assert len(jobs) == 30 and len({G.cle(j) for j in jobs}) == 30
    # réglages lus dans hypotheses.yaml ; blocs décalés sous les deux futurs ; les lacs à la semaine après le monolithe
    assert {j["tol"] for j in jobs if "tol" in j} == {G.H.value("tol_fine")} and G.K == G.H.value("annees_coeur")
    assert {j["futur"] for j in jobs if j.get("decaler_h") == G.H.value("decalage_blocs")} == {"A", "B"}
    cle_mono = G.cle({"type": "resoudre", "futur": "A", "methode": "monolithe", "lancers": 3})
    assert [G.cle(j) for j in jobs].index(cle_mono) < next(i for i, j in enumerate(jobs) if j.get("lacs") == "semaine")
    faits = [{**j, "travail": j, "temps_s": 1.0} for j in jobs[:3]]
    with tempfile.TemporaryDirectory() as d:
        brut = Path(d) / "brut.json"
        G.ecrire_brut("abc", faits, brut)
        lu = G.lire_brut(brut)
        assert set(G.a_reprendre(jobs, lu, "abc")) == {G.cle(j) for j in jobs[:3]}
        assert G.a_reprendre(jobs, lu, "def") == {} and G.a_reprendre(jobs, lu, None) == {}
        brut.write_text(json.dumps(faits), encoding="utf-8")
        assert G.a_reprendre(jobs, G.lire_brut(brut), "abc") == {}
        assert G.lire_brut(Path(d) / "absent.json") == {}


def test_provenance():
    """Ce que results.json garde de la provenance : versions, empreinte de chaque fichier de FICHIERS, données sous
    licence CC BY 4.0 avec leur attribution."""
    G = _grille()
    p = G.provenance()
    assert set(p["empreintes"]) == set(G.FICHIERS) and all(len(h) == 12 for h in p["empreintes"].values())
    assert {"pommes", "pommes_craft", "linopy", "highspy"} <= set(p["versions"])
    assert {"fr_horaire", "fr_parc", "fr_ve_profils", "pecd2026"} <= set(p["donnees"])
    assert all(d["licence"] == "CC-BY-4.0" and d["attribution"] for d in p["donnees"].values())
    assert "Copernicus" in p["donnees"]["pecd2026"]["attribution"]


def test_pic_memoire_voit_une_allocation():
    import numpy as np
    M = _modele()
    with M.PicMemoire() as mem:
        a = np.ones(25_000_000)  # 200 Mo, touchés
        time.sleep(0.1)
        del a
    assert mem.pic - mem.depart > 0.15


if __name__ == "__main__":
    for nom, f in list(globals().items()):
        if nom.startswith("test_"):
            f()
            print("ok", nom)
