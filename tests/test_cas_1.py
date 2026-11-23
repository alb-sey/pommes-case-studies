"""Tests du cas 1 (le contrat qui fait construire le solaire et l'éolien) : coûts, annuités et TRI sur des cas dont
on connaît la réponse, effet de volume, taux d'équilibre et robustesse sur des séries synthétiques, formes du contrat,
classeur, carte, provenance de results.json et d'etage2.json, nombres du README égaux à ceux des résultats, et la
réponse de la première piste absente du README.

    python tests/test_cas_1.py                  # tous les tests (≈ 10 s ; les prix chargés prennent ≈ 2 Go)
    python tests/test_cas_1.py test_tri test_x  # seulement les tests dont le nom commence ainsi
"""

from __future__ import annotations

import hashlib
import importlib.util
import json
import math
import re
import sys
import zipfile
from pathlib import Path

import numpy as np
import yaml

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


def _results() -> dict:
    return json.loads((CAS / "results.json").read_text(encoding="utf-8"))


def _etage2() -> dict:
    return json.loads((CAS / "etage2.json").read_text(encoding="utf-8"))


def _hyp_d() -> dict:
    d = yaml.safe_load((REPO / "D_electrolyseur" / "hypotheses.yaml").read_text(encoding="utf-8"))
    return {h["id"]: h["valeur"] for b in d.values() if isinstance(b, list) for h in b}


# --------------------------------------------------------------------------- le cœur numérique

def test_lcoe_aux_facteurs_de_charge_normatifs_de_rte():
    """Coûts de 2024 et facteurs de charge normatifs de RTE (hypotheses.yaml) : coût complet à 4 et 8 %, au dixième.
    Valeurs de contrôle calculées à la main : (CAPEX × (1 + r)^0,5 × CRF(r, 25) + OPEX) / (8,76 × facteur de charge)."""
    attendu = {"pv": (0.145, 58.1, 78.5), "eolien_terrestre": (0.28, 60.8, 82.7), "eolien_mer": (0.39, 104.1, 141.8)}
    for f, (fc, l4, l8) in attendu.items():
        assert A.fc_normatif(f) == fc, f
        c = A.couts(f, 2024, "rte_2024")
        assert proche(A.lcoe(c, 0.04, 8.76 * fc), l4) and proche(A.lcoe(c, 0.08, 8.76 * fc), l8), f


def test_interpolation_des_couts():
    """Éolien terrestre : matériel 1 367 €/kW à −50 % en 2050, 306 €/kW d'autres CAPEX → 1 252,4 €/kW en 2040."""
    assert proche(A.couts("eolien_terrestre", 2040).capex, 1367 * (1 - 0.5 * 16 / 26) + 306, 1e-9)
    assert A.couts("pv", 2024).capex == A.couts("pv", 2030, "rte_2024").capex == 808


def test_couts_du_cas_d_lus_a_la_source():
    """Les coûts du cas D viennent de D_electrolyseur/hypotheses.yaml (€/MW → €/kW), pas d'une copie ; pas d'éolien
    en mer dans le cas D."""
    d = _hyp_d()
    for f, k in (("pv", "pv"), ("eolien_terrestre", "eol")):
        c = A.couts(f, 2030, "cas_d")
        assert (c.capex, c.opex, c.duree) == (d[f"{k}_invest"] / 1000, d[f"{k}_fixe"] / 1000, d[f"{k}_duree"]), f
    try:
        A.couts("eolien_mer", 2030, "cas_d")
    except KeyError:
        pass
    else:
        raise AssertionError("le cas D n'a pas d'éolien en mer")


def test_tri_d_un_revenu_egal_a_l_annuite():
    """Un revenu constant égal à l'annuité à r donne un TRI de r ; un revenu nul ne rembourse rien (NaN) ; à taux nul,
    le facteur d'annuité vaut 1/n."""
    c = A.couts("eolien_terrestre", 2030)
    for r in (0.02, 0.04, 0.08):
        assert proche(A.tri(c, np.full(c.duree, A.annuite(c, r))), r, 1e-9)
    assert math.isnan(A.tri(c, np.zeros(c.duree)))
    assert A.crf(0.0, 25) == 1 / 25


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


def test_taux_equilibre():
    """Le taux de marché où l'économie de financement égale le coût du contrat : retrouvé quand le coût est
    construit à 7 % ; le taux du contrat si le contrat ne coûte rien ; NaN si aucun taux sous 50 % ne suffit."""
    c = A.couts("eolien_terrestre", 2030)
    cout = A.annuite(c, 0.07) - A.annuite(c, A.V("taux_contrat"))
    assert proche(A.taux_equilibre(c, cout), 0.07, 1e-9)
    assert A.taux_equilibre(c, -5.0) == A.taux_equilibre(c, 0.0) == A.V("taux_contrat")
    assert math.isnan(A.taux_equilibre(c, 1e6))


class _FuturSynthetique:
    """Remplace, le temps d'un test, le revenu et la production d'un futur (constants sur la vie du parc) et la
    production moyenne des 90 profils."""

    def __init__(self, revenu: float, production: float, production_moyenne: float):
        self.d = {a: (revenu, production, 0.0) for a in (2030, 2040)}
        self.pm = production_moyenne

    def __enter__(self):
        self.old = A.annuel, A.production_moyenne, dict(A.FUTURS)
        A.FUTURS["synth"] = ("-", "-", (2030, 2040))
        A.annuel = lambda futur, filiere: self.d
        A.production_moyenne = lambda filiere: self.pm
        return self

    def __exit__(self, *exc):
        A.annuel, A.production_moyenne = self.old[0], self.old[1]
        A.FUTURS.clear()
        A.FUTURS.update(self.old[2])


def test_effet_volume():
    """À production égale à la moyenne, les deux coûts du contrat coïncident ; 10 % de production en moins au même
    prix capté pc donnent un effet de volume de (K − pc) × (−10 %) × production moyenne (constant, donc lissé tel
    quel)."""
    with _FuturSynthetique(revenu=100.0, production=2.5, production_moyenne=2.5):
        v = A.verdict("eolien_terrestre", 2030, "synth")
        assert proche(v["effet_volume"], 0.0, 1e-9) and v["camp"] == v["camp_production_moyenne"]
    pc = 40.0
    with _FuturSynthetique(revenu=pc * 2.25, production=2.25, production_moyenne=2.5):
        v = A.verdict("eolien_terrestre", 2030, "synth")
        assert proche(v["effet_volume"], (v["prix_exercice"] - pc) * (2.25 - 2.5), 1e-9)
        assert proche(v["cout_etat"], v["prix_exercice"] * 2.25 - pc * 2.25, 1e-9)


def test_facteur_de_charge_de_rte():
    """Si les profils produisaient déjà au facteur de charge normatif de RTE, le coût « fc_rte » est le coût ; avec
    une production moyenne plus haute que celle de RTE, il monte de (1 − s) × revenu lissé (s : rapport des
    productions)."""
    fc = A.fc_normatif("eolien_mer")
    with _FuturSynthetique(revenu=200.0, production=8.76 * fc, production_moyenne=8.76 * fc):
        v = A.verdict("eolien_mer", 2030, "synth")
        assert proche(v["cout_etat_fc_rte"], v["cout_etat"], 1e-9)
    with _FuturSynthetique(revenu=200.0, production=4.0, production_moyenne=4.0):
        v = A.verdict("eolien_mer", 2030, "synth")
        assert proche(v["cout_etat_fc_rte"] - v["cout_etat"], (1 - 8.76 * fc / 4.0) * 200.0, 1e-9)


def test_robustesse_compte_les_camps():
    """Une marge plus petite que 5 % du revenu lissé compte comme proche ; un camp change à 7 % si le taux
    d'équilibre est entre 7 et 8 %, à 9 % s'il est entre 8 et 9 % ; un taux d'équilibre absent (NaN) garde le camp
    « subvention »."""
    def v(marge, rev, te, camp):
        return {"filiere": "pv", "annee_service": 2030, "futur": "x", "marge": marge, "revenu_lisse": rev,
                "marge_revenu": marge / rev, "taux_equilibre": te, "camp": camp}
    r = A.robustesse([v(1.0, 100.0, 0.075, "assurance"), v(-10.0, 100.0, 0.085, "subvention"),
                      v(30.0, 100.0, 0.04, "assurance"), v(-50.0, 100.0, float("nan"), "subvention")])
    assert (r["n_verdicts"], r["n_proches"], r["changent_a_7"], r["changent_a_9"]) == (4, 1, 1, 1)
    assert A.robustesse([])["n_verdicts"] == 0


# --------------------------------------------------------------------------- les résultats

def test_cout_attendu_egal_annuite_moins_revenu():
    """Avec le prix d'exercice calé sur la production moyenne, le coût attendu pour l'État vaut l'annuité moins le
    revenu lissé, à l'effet de volume près (production moyenne des 90 profils contre celle du futur)."""
    v = A.verdict("eolien_terrestre", 2030, "tyndp2026")
    assert abs(v["cout_etat"] - (v["annuite_contrat"] - v["revenu_lisse"])) < 0.05 * v["annuite_contrat"]
    assert v["camp"] == ("assurance" if v["cout_etat"] < v["economie_financement"] else "subvention")


def test_verdicts_coherents():
    """Dans results.json : camp, marge et taux d'équilibre se tiennent (à l'arrondi du fichier près), en 2030 comme
    en 2040, et le camp au taux de marché est celui que donne le taux d'équilibre."""
    t = _results()["tables"]
    rte = [v for v in t["verdicts"] if v["couts"] == "rte"]
    assert len(rte) == 42 and {v["annee_service"] for v in rte} == {2030, 2040}
    for v in rte:
        eco = v["economie_financement"]
        assert v["camp"] == A.camp(v["cout_etat"], eco)
        assert v["camp_production_moyenne"] == A.camp(v["cout_etat_production_moyenne"], eco)
        assert proche(v["marge"], eco - v["cout_etat"], 1e-3)
        assert proche(v["effet_volume"], v["cout_etat"] - v["cout_etat_production_moyenne"], 1e-3)
        te = v["taux_equilibre"]
        assert (te is not None and te < A.V("taux_marche")) == (v["camp"] == "assurance"), v
        if te is not None and te > A.V("taux_contrat"):
            # le taux est rangé à 4 décimales : la tolérance est ce que ± 0,00005 de taux fait à l'annuité
            c = A.couts(v["filiere"], v["annee_service"])
            tol = A.annuite(c, te + 5e-5) - A.annuite(c, te - 5e-5) + 1e-3
            assert proche(A.annuite(c, te) - v["annuite_contrat"], v["cout_etat"], tol), v
    assert t["robustesse"][0]["n_verdicts"] == 42


def _empreinte(f: str) -> str:
    return hashlib.sha256((REPO / f).read_bytes()).hexdigest()[:12]


def test_results_provenance():
    """results.json vient d'un arbre commité (pas de « + modifs ») et des fichiers présents (mêmes empreintes)."""
    m = _results()["meta"]
    assert m["commit"] != "hors git" and "modifs" not in m["commit"], m["commit"]
    for f, h in m["empreintes"].items():
        assert _empreinte(f) == h, f"{f} a changé depuis results.json : relancer 01_contrat/grid.py"


def test_etage2_provenance():
    """etage2.json : dix résolutions ; chaque ligne porte le même commit (sans « + modifs ») et la même empreinte ;
    le modèle (etage2.py, cas F, brique europe) n'a pas changé depuis ; le prix d'exercice, l'année et l'année météo
    sont ceux d'analyse.py et d'hypotheses.yaml."""
    e = _etage2()
    m = e["meta"]
    assert m["n_resolutions"] == 10 == len(e["resolutions"])
    assert "modifs" not in m["commit"] and m["commit"] != "hors git", m["commit"]
    lignes = e["tables"]["etage2"] + e["tables"]["base"] + e["resolutions"]
    assert {(r["commit"], r["empreinte"]) for r in lignes} == {(m["commit"], m["empreinte"])}
    for f in ("01_contrat/etage2.py", "F_interconnexion/model.py", "F_interconnexion/hypotheses.yaml",
              "pommes_cases/europe.py"):
        assert _empreinte(f) == m["empreintes"][f], f"{f} a changé depuis etage2.json : relancer 01_contrat/etage2.py"
    assert (m["annee"], m["ws"]) == (A.V("etage2_annee"), A.V("etage2_meteo"))
    assert {(r["filiere"], r["ajout_gw"]) for r in e["tables"]["etage2"]} == {
        (f, float(a)) for f in A.V("etage2_filieres") for a in A.V("etage2_ajouts")}
    for r in e["tables"]["etage2"]:
        assert proche(r["prix_exercice"], A.prix_exercice(r["filiere"], m["annee"]), 1e-3)
        assert r["hausse_paiement"] is not None


def test_tableur():
    """Le classeur : ses feuilles, des cellules nommées pour les taux et les années, aucune constante de taux ou
    d'année dans une formule, les coûts du cas D égaux à ceux de D_electrolyseur/hypotheses.yaml, l'attribution C3S."""
    z = zipfile.ZipFile(CAS / "tableur.xlsx")
    wb = z.read("xl/workbook.xml").decode()
    noms = re.findall(r'<sheet name="([^"]+)"', wb)
    assert noms == ["Lisez-moi", "Paramètres", "Heures", "Coûts", "Coûts du cas D", "Contrat", "Trajectoire et TRI",
                    "Années météo", "Verdicts"]
    for n in ("taux_contrat", "taux_marche", "chantier", "annee_couts", "horizon", "annee_service"):
        assert f'<definedName name="{n}">' in wb, n
    feuilles = {n: z.read(f"xl/worksheets/sheet{i + 1}.xml").decode() for i, n in enumerate(noms)}
    for n, s in feuilles.items():
        for f in re.findall(r"<f>([^<]*)</f>", s):
            assert not re.search(r"(?<![\w$.])(0\.0[48]|1\.0[48]|2024|2050|26)(?![\w.])", f), (n, f)
    assert "Copernicus Climate Change Service (C3S)" in feuilles["Lisez-moi"]
    d = _hyp_d()
    for k in ("pv_invest", "pv_fixe", "eol_invest", "eol_fixe"):
        assert f"<v>{d[k]:.10g}</v>" in feuilles["Coûts du cas D"], k


def test_carte():
    from pommes_cases.card import check_card, load_card
    assert check_card(load_card(CAS / "card.yaml")) == []


# --------------------------------------------------------------------------- le README

def _fr(x: float, d: int) -> str:
    return f"{x:,.{d}f}".replace(",", " ").replace(".", ",").replace("-", "−")


def _variantes(x: float, d: int) -> set[str]:
    """Le nombre au format français ; si la valeur du fichier (arrondie à 4 décimales) tombe juste sur un « 5 »
    au-delà de la décimale demandée, l'arrondi est ambigu : les deux voisins sont acceptés."""
    out = {_fr(x, d)}
    if d < 4 and abs(abs(x) * 10 ** d % 1 - 0.5) < 1e-6:
        out |= {_fr(x - 0.5 * 10 ** -d, d), _fr(x + 0.5 * 10 ** -d, d)}
    return out


def _pct(x: float, d: int) -> set[str]:
    return {s + " %" for s in _variantes(100 * x, d)}


def _readme() -> str:
    """Le README, chaque retour à la ligne d'un paragraphe ramené à une espace (un nombre peut chevaucher deux
    lignes)."""
    return re.sub(r"[ ]*\n[ ]*(?=\S)", " ", (CAS / "README.md").read_text(encoding="utf-8"))


def _manquants(attendus: list, texte: str) -> list:
    return [a for a in attendus if not any(v in texte for v in (a if isinstance(a, set) else {a}))]


def test_readme_egal_results():
    """Chaque nombre de résultat cité par le README est celui de results.json (format français), mises en service
    2030 et 2040 ; les facteurs de valeur pondérés sont recalculés (pas de double arrondi)."""
    t = _results()["tables"]
    readme = _readme()
    ver = {(v["filiere"], v["annee_service"], v["futur"], v["couts"]): v for v in t["verdicts"]}
    pond = {(v["annee"], v["filiere"]): v for v in t["valeur_tyndp2026"] if v["meteo"] == "pondéré"}
    croise = {(v["annee"], v["filiere"]): v for v in t["meteo_croisee"]}
    F = _variantes
    attendus = []
    for a in (2030, 2040):
        for f in A.FILIERES:
            num = den = pm = 0.0
            for m, x in A._meteo.ws_poids(a).items():
                p, q = A.serie("tyndp2026", "NT+", a, m), A.profil(f, a, m)
                num, den, pm = num + x * (p * q).sum(), den + x * q.sum(), pm + x * p.mean()
            assert proche(num / den / pm, pond[(a, f)]["facteur_valeur"], 1e-4)
            attendus.append(_fr(num / den / pm, 3))
    for a, f in ((2030, "eolien_terrestre"), (2040, "eolien_terrestre"), (2030, "pv")):
        attendus += [F(croise[(a, f)]["fv_meme_meteo"], 3), F(croise[(a, f)]["fv_meteos_croisees"], 3)]
    for y in (2030, 2040):
        for f in A.FILIERES:
            v = ver[(f, y, "tyndp2026", "rte")]
            attendus += [F(v["capex"], 0), F(v["annuite_contrat"], 1), F(v["annuite_marche"], 1),
                         F(v["economie_financement"], 1), F(v["prix_exercice"], 1), _pct(v["tri"], 1)]
            for fu in A.FUTURS:
                w = ver[(f, y, fu, "rte")]
                attendus += [F(w["cout_etat"], 1), F(w["cout_etat_production_moyenne"], 1)]
    for f in ("pv", "eolien_terrestre"):
        attendus.append(_pct(ver[(f, 2030, "tyndp2026", "cas_d")]["tri"], 1))
    attendus.append(_pct(ver[("eolien_terrestre", 2030, "tyndp2026", "rte_2024")]["tri"], 1))
    s = ver[("eolien_terrestre", 2030, "tyndp2026", "rte")]
    attendus += [_pct(s["tri"], 2), F(100 * s["tri_moins"], 2), _pct(s["tri_plus"], 2)]
    # effet de volume en 2040 : production pondérée et année la plus calme, face à la moyenne des 90 profils
    pmoy = {x["filiere"]: x["mwh_kw"] for x in t["production_moyenne"]}
    ws40 = [v for v in t["valeur_tyndp2026"] if v["annee"] == 2040 and v["meteo"] != "pondéré"
            and v["filiere"] == "eolien_terrestre"]
    calme = min(ws40, key=lambda v: v["production_kwh_kw"])
    prod40 = sum(v["poids"] * v["production_kwh_kw"] / 1000 for v in ws40)
    attendus += [_pct(prod40 / pmoy["eolien_terrestre"] - 1, 0), calme["meteo"], _pct(calme["poids"], 0),
                 _pct(calme["production_kwh_kw"] / 1000 / pmoy["eolien_terrestre"] - 1, 0)]
    # robustesse : verdicts proches, camps qui changent à 7 et 9 %, taux d'équilibre des deux bascules citées
    rb = t["robustesse"][0]
    attendus += [f"{rb['n_proches']} verdicts sur {rb['n_verdicts']}", f"7 %, {rb['changent_a_7']} camps",
                 f"9 %, {rb['changent_a_9']} camps"]
    for f, fu in (("eolien_mer", "tyndp2026"), ("eolien_terrestre", "etage1_tyndp_g30")):
        attendus.append(_pct(ver[(f, 2030, fu, "rte")]["taux_equilibre"], 1))
    # facteur de charge de l'éolien en mer : PECD contre RTE, et le camp « assurance » de 2030 qui bascule
    mer = ver[("eolien_mer", 2030, "etage1_tyndp_g65", "rte")]
    attendus += [_pct(pmoy["eolien_mer"] / 8.76, 1), F(mer["cout_etat"], 1), F(mer["economie_financement"], 1),
                 F(mer["cout_etat_fc_rte"], 0)]
    # années météo, formes du contrat, témoin
    am = [x for x in t["annees_meteo"] if x["filiere"] == "eolien_terrestre"]
    attendus += [F(min(x["paiement_etat"] for x in am), 1), F(max(x["paiement_etat"] for x in am), 1),
                 F(min(x["recette_producteur"] for x in am), 1), F(max(x["recette_producteur"] for x in am), 1),
                 F(am[0]["annuite_contrat"], 1)]
    fc = {x["regle"]: x for x in t["formes_contrat"] if x["filiere"] == "eolien_terrestre"}
    attendus += [F(fc[k]["etat_moyen"], 1) for k in A.REGLES]
    fin, reel = fc["financier_reference_fixe"], fc["production_reelle"]
    attendus += [F(fin["producteur_min"], 1), F(fin["producteur_max"], 1), F(fin["producteur_moyen"], 1),
                 F(reel["producteur_moyen"], 1)]
    tp = t["temoin_pointe"][0]
    attendus += [{x + " €/MW/an" for x in F(tp["rente_mw"], 0)}, f"{tp['heures_au_dessus']} heures",
                 F(tp["annuite_mw"], 0), F(tp["annuite_mw_marche"], 0)]
    cap = {c["annee"]: c for c in t["capacites"]}
    attendus += [f"{cap[2030]['heures_sous_5_min']}–{cap[2030]['heures_sous_5_max']}",
                 f"{cap[2040]['heures_sous_5_min']}–{cap[2040]['heures_sous_5_max']}"]
    manquants = _manquants(attendus, readme)
    assert not manquants, f"nombres de results.json absents du README : {manquants}"
    assert len(t["verdicts"]) == 112 and "112 verdicts" in readme
    assert "pytest" not in readme and "Copernicus Climate Change Service (C3S)" in readme


def test_readme_egal_etage2_sans_la_reponse():
    """Le README cite du second étage ce qui sert à le lire (prix d'exercice de l'année, écart du multi-nœuds au prix
    publié, dix résolutions), pas sa réponse : ni les paiements ni les facteurs de valeur des parcs ajoutés, ni leurs
    hausses, qui restent dans etage2.json."""
    e = _etage2()
    readme = _readme()
    lignes = {(r["filiere"], r["ajout_gw"]): r for r in e["tables"]["etage2"]}
    pub = next(r for r in e["tables"]["base"] if r["prix"].startswith("publié"))
    attendus = [_variantes(lignes[(f, 0.0)]["prix_exercice"], 1) for f in A.FILIERES]
    attendus += [_variantes(lignes[("pv", 0.0)]["prix_moyen"], 1), _variantes(pub["prix_moyen"], 1),
                 f"{lignes[('pv', 0.0)]['heures_sous_5']} heures", f"contre {pub['heures_sous_5']}"]
    assert "Dix résolutions" in readme
    manquants = _manquants(attendus, readme)
    assert not manquants, f"nombres de etage2.json absents du README : {manquants}"
    # la section du second étage seule (le reste du README cite d'autres nombres, qui peuvent coïncider)
    section = readme[readme.index("## Le second étage"):readme.index("## Limites")]
    reponse = [f"{round(100 * r['hausse_paiement'])} %" for k, r in lignes.items() if k[1] > 0]
    reponse += [_fr(r["paiement_kw"], 1) for k, r in lignes.items() if k[1] > 0]
    reponse += [_fr(r["facteur_valeur"], 3) for k, r in lignes.items() if k[1] > 0]
    reponse += [_fr(r["prix_moyen"], 1) for k, r in lignes.items() if k[1] > 0]
    fuite = [x for x in reponse if re.search(rf"(?<![\d,]){re.escape(x)}(?![\d,])", section)]
    assert not fuite, f"la réponse de la première piste est dans le README : {fuite}"


if __name__ == "__main__":
    choisis = sys.argv[1:]
    for nom, f in list(globals().items()):
        if nom.startswith("test_") and callable(f) and (not choisis or any(nom.startswith(c) for c in choisis)):
            f()
            print("ok", nom)
