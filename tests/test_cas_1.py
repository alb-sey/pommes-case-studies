"""Tests du cas 1 (le contrat qui fait construire le solaire et l'éolien) : coûts, annuités et TRI sur des cas dont
on connaît la réponse, formes du contrat, et nombres du README égaux à ceux de results.json.

    python tests/test_cas_1.py          # ou : pytest tests/ ; ≈ 10 s
"""

from __future__ import annotations

import importlib.util
import json
import math
import sys
from pathlib import Path

import numpy as np

REPO = Path(__file__).resolve().parent.parent
CAS = REPO / "01_contrat"
sys.path.insert(0, str(REPO))


def _analyse():
    spec = importlib.util.spec_from_file_location("analyse_1", CAS / "analyse.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = mod  # les dataclasses du module le cherchent là
    spec.loader.exec_module(mod)
    return mod


A = _analyse()


def proche(a: float, b: float, tol: float = 0.05) -> bool:
    return math.isclose(a, b, abs_tol=tol)


def test_couts_redonnent_la_note_financer():
    """Coûts de 2024 et facteurs de charge normatifs de RTE : les LCOE à 4 et 8 % du § 4 de la note « Financer la
    transition » (Thematic_analysis), au dixième."""
    attendu = {"pv": (0.145, 58.1, 78.5), "eolien_terrestre": (0.28, 60.8, 82.7), "eolien_mer": (0.39, 104.1, 141.8)}
    for f, (fc, l4, l8) in attendu.items():
        c = A.couts(f, 2024, "rte_2024")
        assert proche(A.lcoe(c, 0.04, 8.76 * fc), l4) and proche(A.lcoe(c, 0.08, 8.76 * fc), l8), f


def test_interpolation_des_couts():
    """Éolien terrestre : matériel 1 367 €/kW à −50 % en 2050, 306 €/kW d'autres CAPEX → 1 252,4 €/kW en 2040."""
    assert proche(A.couts("eolien_terrestre", 2040).capex, 1367 * (1 - 0.5 * 16 / 26) + 306, 1e-9)
    assert A.couts("pv", 2024).capex == A.couts("pv", 2030, "rte_2024").capex == 808


def test_tri_d_un_revenu_egal_a_l_annuite():
    """Un revenu constant égal à l'annuité à r donne un TRI de r."""
    c = A.couts("eolien_terrestre", 2030)
    for r in (0.02, 0.04, 0.08):
        assert proche(A.tri(c, np.full(c.duree, A.annuite(c, r))), r, 1e-9)


def test_valeur_d_un_profil_plat():
    p = np.random.default_rng(0).uniform(0, 100, 8760)
    v = A.valeur(p, np.full(8760, 0.5))
    assert proche(v["facteur_valeur"], 1.0, 1e-12) and proche(v["revenu_kw"], p.sum() * 0.5 / 1000, 1e-9)


def test_formes_du_contrat():
    """Au prix d'exercice, le contrat ne paie rien ; une référence égale à la production réelle redonne le paiement
    sur la production réelle ; sans heure à prix nul, les deux premières règles coïncident."""
    rng = np.random.default_rng(1)
    q = rng.uniform(0, 1, 8760)
    p = rng.uniform(1, 90, 8760)
    k = 50.0
    R = A.REGLES
    assert np.allclose(R["production_reelle"](np.full(8760, k), q, q, k), 0)
    assert np.allclose(R["financier_reference_fixe"](p, q, q, k), R["production_reelle"](p, q, q, k))
    assert np.allclose(R["sans_prix_nul"](p, q, q, k), R["production_reelle"](p, q, q, k))


def test_cout_attendu_egal_annuite_moins_revenu():
    """Avec le prix d'exercice calé sur la production lissée, le coût attendu pour l'État vaut l'annuité moins le
    revenu lissé, à l'écart de production près (production moyenne des 90 profils contre celle du futur)."""
    v = A.verdict("eolien_terrestre", 2030, "tyndp2026")
    assert abs(v["cout_etat"] - (v["annuite_contrat"] - v["revenu_lisse"])) < 0.05 * v["annuite_contrat"]
    assert v["camp"] == ("assurance" if v["cout_etat"] < v["economie_financement"] else "subvention")


def _fr(x: float, d: int) -> str:
    return f"{x:,.{d}f}".replace(",", " ").replace(".", ",").replace("-", "−")


def test_readme_egal_results():
    """Chaque nombre de résultat cité par le README est celui de results.json (format français)."""
    r = json.loads((CAS / "results.json").read_text(encoding="utf-8"))
    t = r["tables"]
    readme = (CAS / "README.md").read_text(encoding="utf-8")
    ver = {(v["filiere"], v["annee_service"], v["futur"], v["couts"]): v for v in t["verdicts"]}
    pond = {(v["annee"], v["filiere"]): v for v in t["valeur_tyndp2026"] if v["meteo"] == "pondéré"}
    croise = {(v["annee"], v["filiere"]): v for v in t["meteo_croisee"]}
    attendus = []
    for a in (2030, 2040):
        for f in A.FILIERES:
            attendus.append(_fr(pond[(a, f)]["facteur_valeur"], 3))
    for a, f in ((2030, "eolien_terrestre"), (2040, "eolien_terrestre"), (2030, "pv")):
        attendus += [_fr(croise[(a, f)]["fv_meme_meteo"], 3), _fr(croise[(a, f)]["fv_meteos_croisees"], 3)]
    for f in A.FILIERES:
        v = ver[(f, 2030, "tyndp2026", "rte")]
        attendus += [_fr(v["capex"], 0), _fr(v["annuite_contrat"], 1), _fr(v["annuite_marche"], 1),
                     _fr(v["economie_financement"], 1), _fr(v["prix_exercice"], 1), _fr(100 * v["tri"], 1) + " %"]
        for fu in A.FUTURS:
            attendus.append(_fr(ver[(f, 2030, fu, "rte")]["cout_etat"], 1))
    v40 = ver[("eolien_terrestre", 2040, "tyndp2026", "rte")]
    attendus += [_fr(v40["capex"], 0), _fr(v40["cout_etat"], 1), _fr(v40["economie_financement"], 1)]
    for f in ("pv", "eolien_terrestre"):
        attendus.append(_fr(100 * ver[(f, 2030, "tyndp2026", "cas_d")]["tri"], 1) + " %")
    attendus.append(_fr(100 * ver[("eolien_terrestre", 2030, "tyndp2026", "rte_2024")]["tri"], 1) + " %")
    s = ver[("eolien_terrestre", 2030, "tyndp2026", "rte")]
    attendus += [_fr(100 * s["tri"], 2) + " %", _fr(100 * s["tri_moins"], 2), _fr(100 * s["tri_plus"], 2) + " %"]
    am = [x for x in t["annees_meteo"] if x["filiere"] == "eolien_terrestre"]
    attendus += [_fr(min(x["paiement_etat"] for x in am), 1), _fr(max(x["paiement_etat"] for x in am), 1),
                 _fr(min(x["recette_producteur"] for x in am), 1), _fr(max(x["recette_producteur"] for x in am), 1),
                 _fr(am[0]["annuite_contrat"], 1)]
    fc = {x["regle"]: x for x in t["formes_contrat"] if x["filiere"] == "eolien_terrestre"}
    attendus += [_fr(fc[k]["etat_moyen"], 1) for k in A.REGLES]
    attendus += [_fr(fc["financier_reference_fixe"]["producteur_min"], 1), _fr(fc["financier_reference_fixe"]["producteur_max"], 1)]
    tp = t["temoin_pointe"][0]
    attendus += [_fr(tp["rente_mw"], 0) + " €/MW/an", f"{tp['heures_au_dessus']} heures", _fr(tp["annuite_mw"], 0)]
    cap = {c["annee"]: c for c in t["capacites"]}
    attendus += [f"{cap[2030]['heures_sous_5_min']}–{cap[2030]['heures_sous_5_max']}",
                 f"{cap[2040]['heures_sous_5_min']}–{cap[2040]['heures_sous_5_max']}"]
    manquants = [a for a in attendus if a not in readme]
    assert not manquants, f"nombres de results.json absents du README : {manquants}"
    assert len(t["verdicts"]) == 112 and "112 verdicts" in readme


def test_readme_egal_etage2():
    """Les nombres du second étage cités par le README sont ceux de etage2.json."""
    p = CAS / "etage2.json"
    if not p.exists():
        return
    e = json.loads(p.read_text(encoding="utf-8"))
    readme = (CAS / "README.md").read_text(encoding="utf-8")
    lignes = {(r["filiere"], r["ajout_gw"]): r for r in e["tables"]["etage2"]}
    attendus = []
    for f in A.FILIERES:
        attendus.append(_fr(lignes[(f, 0.0)]["prix_exercice"], 1))
        for a in (0.0, 10.0, 20.0, 40.0):
            attendus += [_fr(lignes[(f, a)]["facteur_valeur"], 3), _fr(lignes[(f, a)]["paiement_kw"], 1)]
        hausse = lignes[(f, 40.0)]["paiement_kw"] / lignes[(f, 0.0)]["paiement_kw"] - 1
        attendus += [f"{round(100 * hausse)} %", _fr(lignes[(f, 40.0)]["prix_moyen"], 1)]
    pub = next(r for r in e["tables"]["base"] if r["prix"].startswith("publié"))
    attendus += [_fr(lignes[("pv", 0.0)]["prix_moyen"], 1), _fr(pub["prix_moyen"], 1),
                 f"{lignes[('pv', 0.0)]['heures_sous_5']} heures", f"contre {pub['heures_sous_5']}"]
    assert e["meta"]["n_resolutions"] == 10 and "Dix résolutions" in readme
    manquants = [a for a in attendus if a not in readme]
    assert not manquants, f"nombres de etage2.json absents du README : {manquants}"


if __name__ == "__main__":
    for nom, f in list(globals().items()):
        if nom.startswith("test_") and callable(f):
            f()
            print("ok", nom)
