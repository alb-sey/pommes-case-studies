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

# Plafonds levés par décision écrite dans la rubrique « Tranché » du README du cas
PLAFONDS = {"C_thermosensibilite": 63,  # 23/11/2026 : le levier S ajoute 36 résolutions
            "G_mix_100_enr": 45}        # 24/11/2026 : la grille fer-air ajoute 23 résolutions

CASES = [p.parent for p in REPO.glob("*/card.yaml")]


def _modele(dossier: str):
    """Le ``model.py`` d'un cas, chargé sous un nom propre (chaque cas a le sien)."""
    import importlib.util

    spec = importlib.util.spec_from_file_location(f"model_{dossier}", REPO / dossier / "model.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)
    return mod


class _SerieFixe:
    """Une série de prix donnée à la main, déguisée en série d'un jeu (pour son gaz et son CO₂)."""

    def __init__(self, base, prix):
        self.jeu, self.scenario, self.annee, self.meteo = base.jeu, base.scenario, base.annee, base.meteo
        self.label, self._p = f"fixe|{id(self)}", np.asarray(prix, dtype=float)
        self.plafond = None  # prix non écrêtés (cas D)

    def prix(self):
        return self._p

    def meteo_pecd(self):
        return "WS003"


def test_cartes_et_hypotheses():
    assert {c.name for c in CASES} >= {"_gabarit", "A_batteries", "D_electrolyseur", "E_vapeur"}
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
            assert json.loads((c / "results.json").read_text())["meta"]["n_resolutions"] <= PLAFONDS.get(c.name, MAX_SOLVES), c.name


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
    # NREL 2030 (279 $2024/kWh, 4 h) rapporté au coût du TYNDP pour 4 h, au change de 2024
    assert abs(M.facteur_cout("nrel_2030") - 279 * 4 / 1.0824 / (192 + 4 * 171)) < 1e-3
    # les facteurs sont calculés depuis les hypothèses ; la valeur écrite dans hypotheses.yaml doit les suivre
    for v in ("nrel_2030", "bnef_europe", "bnef_chine"):
        assert abs(M.facteur_cout(v) - float(M.H.value(f"facteur_{v}"))) < 1e-3, v
    assert abs(M.cout_annuel(2) - float(M.H.value("cout_annuel_2h"))) < 0.05
    assert abs(M.cout_annuel(2, "tyndp2024_doc") - float(M.H.value("cout_annuel_2h_doc"))) < 0.05
    from pommes_cases import systeme_fr as S
    from pommes_cases.price_stats import SCARCITY
    assert M.PLAFOND == SCARCITY
    # les trois entrées de la calibration (France seule) sont celles des cas B et C
    assert (float(M.H.value("cal_pente_echanges")), float(M.H.value("cal_valeur_h2"))) == (S.PENTE_CALEE, S.VALEUR_H2_CALEE)


def test_pente_calibree():
    """La pente retenue du cas A est la médiane, arrondie, de la calibration multi-nœuds, et dans sa fourchette."""
    import model as M

    cal = json.loads((REPO / "A_batteries" / "calibration.json").read_text(encoding="utf-8"))
    s = [p["s_rev"] for p in cal["points"] if p["modele"] == "multi" and p["duree_h"] == 2 and p["s_rev"] is not None]
    assert len(s) >= 30 and abs(M.PENTE - round(float(np.median(s)), 1)) < 1e-9, (M.PENTE, np.median(s))
    assert min(s) <= M.PENTE <= max(s)


def test_vapeur_valeur_analytique():
    """Cas E, électricité à 50 €/MWh toute l'année : coût de la vapeur des chaudières seules, calculé à la main.

    Une chaudière dimensionnée à la pointe (1,25 MW) : annuité + coût fixe par MW, plus l'énergie et le coût variable
    par MWh de vapeur. Gaz et CO₂ du TYNDP 2026 NT+ 2030 (33,2 €/MWh, 97,5 €/t).
    """
    M = _modele("E_vapeur")
    s = _SerieFixe(M.central("tyndp2026", 2030), np.full(8760, 50.0))
    df, _ = M.resoudre([M.Site(c, c, s) for c in ("gaz", "electrique", "hybride")])
    d = M.demande()
    a = 0.08 / (1 - 1.08 ** -25)
    gaz = (d.max() * (a * 90_000 + 2000) + d.sum() * ((33.2 + 97.5 * 0.202) / 0.94 + 1.23)) / d.sum()
    elec = (d.max() * (a * 220_000 + 1375) + d.sum() * (50 / 0.99 + 0.642)) / d.sum()
    r = df.set_index("config").cout_vapeur
    assert abs(r["gaz"] - gaz) < 1e-3 and abs(r["electrique"] - elec) < 1e-3, (r.to_dict(), gaz, elec)
    assert r["hybride"] <= min(gaz, elec) + 1e-6  # l'hybride ne peut pas faire pire que la meilleure des deux


def test_vapeur_reseau_et_taxes_analytique():
    """Cas E, variante « réseau et taxes », électricité à 50 €/MWh : la facture refaite à la main.

    Électricité : prix + taxes hors TVA + part énergie du TURPE de la plage de chaque heure ; part puissance b₁ sur la
    puissance électrique de la chaudière (1,25 MW de vapeur / 0,99) ; gaz : (réseau + taxes Eurostat, au PCS) × 1,11.
    """
    M = _modele("E_vapeur")
    H = M.H
    s = _SerieFixe(M.central("tyndp2026", 2030), np.full(8760, 50.0))
    df, _ = M.resoudre([M.Site(f"{c}|{o}", c, s, co2=45.0, reseau=o) for c in ("gaz", "electrique") for o in ("CU", "LU")])
    d = M.demande()
    a = 0.08 / (1 - 1.08 ** -25)
    pl = M.plages_turpe(2030)
    assert np.bincount(pl, minlength=5).tolist()[0] == 4 * sum(  # 4 h de pointe par jour de décembre à février, sauf dimanche
        1 for j in range(365) if M.date.fromordinal(M.date(2030, 1, 1).toordinal() + j).month in (12, 1, 2)
        and M.date.fromordinal(M.date(2030, 1, 1).toordinal() + j).weekday() != 6)
    r = df.set_index("site")
    for o in ("CU", "LU"):
        c = np.asarray(H.value(f"turpe_energie_{o.lower()}"))[pl]
        b = H.value(f"turpe_puissance_{o.lower()}") * 1000 / 0.99
        elec = (d.max() * (a * 220_000 + 1375 + b) + d @ (50 + 13.8 + c) / 0.99 + d.sum() * 0.642) / d.sum()
        gaz = (d.max() * (a * 90_000 + 2000) + d.sum() * ((33.2 + 45 * 0.202 + (9.7 + 11.5) * 1.11) / 0.94 + 1.23)) / d.sum()
        assert abs(r.loc[f"electrique|{o}", "cout_vapeur"] - elec) < 1e-3, (o, r.loc[f"electrique|{o}", "cout_vapeur"], elec)
        assert abs(r.loc[f"gaz|{o}", "cout_vapeur"] - gaz) < 1e-3, (o, r.loc[f"gaz|{o}", "cout_vapeur"], gaz)
        tot = r.loc[f"electrique|{o}", "reseau_taxes_keur"] * 1e3
        assert abs(tot - (d @ (13.8 + c) / 0.99 + d.max() * b)) < 1.0


def test_hydrogene_reformeur_et_regle():
    """Cas D : coût du reformeur gardé, calculé à la main ; et une règle plus stricte ne coûte jamais moins.

    Électricité à 50 €/MWh la nuit (20 h - 8 h) et 120 €/MWh le jour. Le reformeur existant ne coûte que son gaz, son
    CO₂ et son coût fixe. Avec un PPA, la règle horaire coûte au moins autant que la règle mensuelle. ≈ 3 min.
    """
    M = _modele("D_electrolyseur")
    h = np.arange(8760) % 24
    s = _SerieFixe(M.central("tyndp2026", 2030), np.where((h >= 8) & (h < 20), 120.0, 50.0))
    df, _ = M.resoudre([M.Site(c, c, s) for c in ("reformeur", "rfnbo_mensuelle", "rfnbo_horaire")])
    r = df.set_index("config").cout_kg
    smr = (100 * M.V("smr_fixe") + 100 * 8760 * M.V("smr_gaz") * (33.2 + 97.5 * M.V("facteur_co2_gaz"))) / (100 * 8760 * 30)
    assert abs(r["reformeur"] - smr) < 1e-6, (r["reformeur"], smr)
    assert r["rfnbo_mensuelle"] <= r["rfnbo_horaire"] + 1e-6, r.to_dict()
    regle = df[df.config.str.startswith("rfnbo")]
    assert (regle.part_rfnbo > 1 - 1e-6).all()
    # PPA imposé (must_run = 1) : le site achète toute l'énergie disponible, et le plafond porte sur elle
    assert ((regle.ppa_mwh - regle.ppa_dispo_mwh).abs() <= 1e-6 * regle.ppa_dispo_mwh + 1e-3).all(), regle.to_dict()
    assert (regle.ppa_sur_conso <= M.V("ppa_volume_max") + 1e-6).all(), regle.ppa_sur_conso.tolist()
    assert M.part_exigee("rfnbo_red3_horaire", 2030) == 0.42 and M.part_exigee("rfnbo_red3_horaire", 2040) == 0.60


def test_ve_pilotage_valeur_analytique():
    """Cas B : à prix constant, piloter ne rapporte rien ; à prix jour/nuit, la flotte pilotée paie moins, même énergie.

    Une voiture preneuse de prix : son énergie annuelle à la borne est celle du TYNDP, pilotée ou non. ≈ 10 s.
    """
    M = _modele("B_ve_pilotes")
    h = np.arange(8760) % 24
    df, _ = M.preneur_de_prix({"plat": np.full(8760, 50.0), "jour_nuit": np.where((h >= 8) & (h < 20), 120.0, 20.0)}, 2035)
    r = df.set_index("serie")
    e = M.flotte(2035, 1, True).energie_kwh
    for ref in M.REFERENCES:
        assert abs(r.loc["plat", f"gain_{ref}"]) < 1e-3, r.loc["plat"].to_dict()
        assert abs(r.loc["plat", f"cout_{ref}"] - 50 * e / 1000) < 1e-3
        assert r.loc["jour_nuit", f"gain_{ref}"] > 0
    assert (abs(r.kwh_vehicule - e) < 1e-3).all(), (r.kwh_vehicule.tolist(), e)
    assert r.loc["jour_nuit", "prix_paye_pilotee"] >= 20 - 1e-6
    # hypothèses du système lues : ce sont les constantes calées de la brique commune
    assert (M.PENTE, M.V("valeur_h2")) == (M.S.PENTE_CALEE, M.S.VALEUR_H2_CALEE)


def test_recharge_a_l_arrivee():
    """Cas B : la recharge à l'arrivée a l'énergie de la flotte pilotée, tient dans l'enveloppe de ses voitures
    branchées et dans sa fenêtre (c'est une solution admissible du pilotage) ; le profil Fixed du TYNDP n'y tient pas."""
    M = _modele("B_ve_pilotes")
    d = M.diagnostic_references(2035)
    fl = M.flotte(2035, 16.6e6, False, "arrivee")
    x = M.S.recharge_naturelle(fl, 2035)
    assert abs(x.sum() - fl.vehicules * fl.energie_kwh / 1000) < 1e-6 * x.sum()
    assert d["arrivee"]["heures_hors_enveloppe"] == 0 and d["arrivee"]["amplitude_soc_gwh"] < d["fenetre_gwh"]
    assert d["tyndp"]["heures_hors_enveloppe"] > 0 and d["tyndp"]["amplitude_soc_gwh"] > d["fenetre_gwh"]
    assert 16 <= d["arrivee"]["heure_pic"] <= 20 and d["tyndp"]["heure_pic"] == 13


def test_calendrier_tyndp():
    """Le calendrier de ``_calendrier`` est celui des données du TYNDP : pour chaque année et chaque WS publiés,
    la demande native découpée en 52 semaines de 7 jours a ses deux jours les plus bas aux indices 5 et 6 (samedi,
    dimanche) — l'année du TYNDP commence un lundi. Le profil « Fixed » des VE a son motif de week-end (ses deux jours
    les plus hauts) aux mêmes indices. Le ``jour0`` par défaut de ``_calendrier`` est le jour de départ déduit des
    données (:func:`systeme_fr._jour0_donnees`) : les week-ends de la conduite et des branchements des VE tombent
    alors sur ceux de la demande, des prix des voisins et du profil Fixed."""
    import inspect

    from pommes_cases import systeme_fr as S

    annees = sorted(set(S._lire("fr_horaire").annee.unique()))
    for annee in annees:
        for w in S.ws_publies(annee):
            d = S.horaire(annee, w)["demande_native"].to_numpy(float)
            by = [d[:364 * 24].reshape(52, 7, 24)[:, j].mean() for j in range(7)]
            assert set(sorted(range(7), key=lambda j: by[j])[:2]) == {5, 6}, (annee, w, by)
        nat = S.horaire(annee).groupby("hour")["ve_fixe"].mean().to_numpy(float)  # identique pour les 3 WS
        by = [nat[:364 * 24].reshape(52, 7, 24)[:, j].mean() for j in range(7)]
        assert set(sorted(range(7), key=lambda j: by[j])[-2:]) == {5, 6}, (annee, by)
    jours = np.arange(S.N_HOURS) // 24
    _, we = S._calendrier()
    assert (we == (jours % 7 >= 5)).all()  # le week-end du calendrier = celui de la demande native
    assert S._jour0_donnees() == 0
    assert inspect.signature(S._calendrier).parameters["jour0"].default == S._jour0_donnees()


def test_thermosensibilite_levier_s():
    """Cas C : la demande TYNDP 2035 a S ≈ 2,2 GW/°C (définition RTE) ; le facteur de la part chauffage redonne le S
    visé en médiane des 30 années météo ; la climatisation et la part fixe ne bougent pas."""
    M = _modele("C_thermosensibilite")
    dec = M.decomposition()
    ws = M.tous_les_ws()
    T = {w: M.temperature(M.ANNEE, w) for w in ws}
    s0 = np.median([M.thermosensibilite(M.demande(dec, T[w]), T[w]) for w in ws])
    assert abs(s0 - M.V("s_tyndp")) < 0.05, s0
    for s in (1.5, 5.0):
        d2 = M.a_l_echelle(dec, M.facteur_chauffage(dec, s))
        assert abs(np.median([M.thermosensibilite(M.demande(d2, T[w]), T[w]) for w in ws]) - s) < 1e-6
        t = T["WS037"]
        assert np.allclose(M.demande(d2, t) - d2.chauffage(t), M.demande(dec, t) - dec.chauffage(t))


def test_thermosensibilite_demande_reconstruite():
    """Cas C : la régression retrouve l'énergie annuelle des 3 années météo publiées à 1 TWh près ; le COP du TYNDP
    croît avec la température (2,50 à −10 °C) ; la chaleur à fournir vaut (113,6 + 56) × 0,93."""
    M = _modele("C_thermosensibilite")
    from pommes_cases import systeme_fr as S
    dec = M.decomposition()
    assert dec.r2 > 0.94
    for w in S.ws_publies(M.ANNEE):
        d = M.demande(dec, M.temperature(M.ANNEE, w)).sum() / 1e6
        ref = S.horaire(M.ANNEE, w)["demande_native"].sum() / 1e6
        assert abs(d - ref) < 1.0, (w, d, ref)
    # le COP croît avec la température, et reste au minimum de la cubique en dessous (≈ −12,3 °C en 2035)
    assert (np.diff(M.cop(np.linspace(-12, 20, 33))) > 0).all()
    assert (np.diff(M.cop(np.linspace(-20, -12.5, 16))) == 0).all()
    assert abs(M.cop(np.array([-10.0]))[0] - 2.505) < 0.01  # COP du TYNDP à −10 °C (FR00, 30 WS)
    assert abs(M.chaleur_fossile_twh() - (113.6 + 56) * 0.93) < 1e-9
    # le profil de chaleur : degrés-heures seuls (sans les pentes sous 5 et 0 °C), une année moyenne donne toute la chaleur
    norm = M.normalisation(dec)
    q = [M.chaleur(dec, norm, M.temperature(M.ANNEE, w), 1.0).sum() / 1e6 for w in M.tous_les_ws()]
    assert abs(np.mean(q) - M.chaleur_fossile_twh()) < 1e-6
    t = M.temperature(M.ANNEE, "WS060")
    assert np.allclose(dec.chauffage(t) - dec.chauffage_base(t),
                       dec.coef_chauffage[24] * np.maximum(0, 5 - M.lisse(t, 12)) + dec.coef_chauffage[25] * np.maximum(0, -M.lisse(t, 12)))
    # les hypothèses affichées sont celles que le modèle calcule ou lit
    assert M.V("echanges_pente") == S.PENTE_CALEE and M.V("valeur_h2") == S.VALEUR_H2_CALEE
    assert abs(M.cout_variable_tac() - M.V("tac_variable")) < 0.5 and abs(M.cout_tac() - M.V("tac_annuel")) < 0.05
    assert abs(M.chaleur_fossile_twh() - M.V("chaleur_fossile")) < 0.05
    twh, meur = M.combustible_evite_meur(1.0)
    assert abs(twh - M.V("combustible_evite")) < 0.05 and abs(meur / twh - M.V("prix_combustible_evite")) < 0.05
    # sensibilité du COP : 1,9 à −10 °C, inchangé au-dessus de 7 °C ; chaleur des autres sensibilités
    v = {"cop_m10": M.V("sens_cop_m10")}
    assert abs(M.cop(np.array([-10.0]), variante=v)[0] - 1.9) < 1e-9
    assert np.allclose(M.cop(np.array([7.0, 12.0]), variante=v), M.cop(np.array([7.0, 12.0])))
    assert abs(M.chaleur_fossile_twh({"rendement_chaudiere": 0.85}) - 169.6 * 0.85) < 1e-9


def test_thermosensibilite_puissance_manquante_unique():
    """Cas C : avec ``systeme_fr.peak_hook``, le délestage maximal d'un hiver froid est le même d'une résolution à
    l'autre (deux graines HiGHS, seul ou avec un autre hiver), coût et énergie délestée inchangés. ≈ 15 s."""
    M = _modele("C_thermosensibilite")
    dec = M.decomposition()
    norm = M.normalisation(dec)
    orig, r = M.solve_with_extra_constraints, []
    for lot, graine in ((["WS060"], 1), (["WS042", "WS060"], 7)):
        M.solve_with_extra_constraints = lambda m, f, g=graine: orig(m, f, random_seed=g)
        b, _, _ = M.resoudre(lot, 1.0, dec=dec, norm=norm)
        r.append(b.set_index("ws").loc["WS060"])
    M.solve_with_extra_constraints = orig
    a, b = r
    assert abs(a.defaillance_max_gw - b.defaillance_max_gw) < 1e-3, (a.defaillance_max_gw, b.defaillance_max_gw)
    assert abs(a.cout_systeme_meur - b.cout_systeme_meur) < 1e-2 and abs(a.defaillance_gwh - b.defaillance_gwh) < 1e-2


def test_systeme_lacs_hebdomadaires():
    """Brique systeme_fr : les lacs turbinent toute leur énergie de chaque semaine, pas plus (piège du groupby linopy)."""
    from pommes_cases import systeme_fr as S
    from pommes_cases.solve import solve_with_extra_constraints
    an = S.systeme(2035, "WS037")
    ech = S.Echanges.tyndp(2035, {1: S.prix_voisins(2035, "WS037")}, S.PENTE_CALEE)
    m = S.france_model("test_lacs", {1: an}, 2035, echanges=ech, valeur_h2=S.VALEUR_H2_CALEE)
    lp = solve_with_extra_constraints(m, S.hooks(S.exchange_hook(ech), S.lake_hook({1: an})))
    lac = lp.solution["operation_conversion_power"].sel(area=S.ZONE, conversion_tech="lac", year_op=1).values
    semaines = np.add.reduceat(lac, np.arange(0, 8760, 168))
    assert (semaines <= an.lac_hebdo + 1e-3).all()
    assert semaines.sum() > 0.95 * an.lac_hebdo.sum(), (semaines.sum(), an.lac_hebdo.sum())


def test_rente_par_mw_analytique():
    """Rente par MW : Σ (p_vers − p_de)⁺ et Σ (p_de − p_vers)⁺, sur trois heures données à la main."""
    from pommes_cases.europe import rente_par_mw
    assert rente_par_mw(np.array([10.0, 50.0, 30.0]), np.array([40.0, 20.0, 30.0])) == (30.0, 30.0)
    assert rente_par_mw(np.zeros(5), np.full(5, 7.0)) == (35.0, 0.0)


def test_europe_france_seule_au_prix_du_multi_noeuds():
    """Brique europe : la France seule, voisins au prix calculé par le multi-nœuds, retrouve le même prix français
    heure par heure (décomposition d'un LP) ; +1 GW sur FR-ES rapporte moins que le premier ordre (convexité), et moins
    dans le multi-nœuds que vu de la France seule (effet en retour sur le prix espagnol)."""
    from pommes_cases import europe as E
    from pommes_cases.solve import solve_with_extra_constraints

    def resout(**kw):
        m = E.modele("test_eu", 2030, ["WS003"], **kw)
        lp = solve_with_extra_constraints(m, E.hooks(m))
        return E.prix_zones(m, lp), E.cout_total(lp)

    pr, v0 = resout()
    voisins = {z: pr[z] for z in E.ZONES if z != "FR"}
    pm, w0 = resout(statuts=E.statuts("FR"), prix=voisins)
    assert np.abs(pm["FR"][1] - pr["FR"][1]).max() < 1e-6
    plus = {("FR", "ES"): E.ntc_tyndp(2030)[("FR", "ES")] + 1000, ("ES", "FR"): E.ntc_tyndp(2030)[("ES", "FR")] + 1000}
    _, v1 = resout(ntc=plus)
    _, w1 = resout(statuts=E.statuts("FR"), prix=voisins, ntc=plus)
    premier_ordre = 1000 * sum(E.rente_par_mw(pr["FR"][1], pr["ES"][1]))
    assert 0 < v0 - v1 <= w0 - w1 <= premier_ordre * (1 + 1e-6), (v0 - v1, w0 - w1, premier_ordre)


def test_europe_tranches_h2_rarete():
    """Brique europe : tranches de rareté des turbines H₂ (calage 2040 du cas F) — test analytique sur la fonction,
    et sur une résolution : l'Allemagne seule en 2040 (échanges imposés, statut « fixe ») plafonne au coût de la
    tranche de base sans rareté (60/0,42 + 1,6 ≈ 144 €/MWh) et atteint le coût de la tranche de rareté
    ((60 + 1600)/0,6 + 1,6 ≈ 2 768 €/MWh) avec. ≈ 1 min."""
    from pommes_cases import europe as E
    from pommes_cases.solve import solve_with_extra_constraints

    p = {"th:hydrogen_ccgt:mw": 1000.0, "th:hydrogen_ccgt:rendement": 0.6, "th:hydrogen_ccgt:variable": 1.6,
         "th:hydrogen_ccgt:co2": 0.0, "th:hydrogen_ccgt:combustible:hydrogene": 1.0,
         "th:gas_ccgt_new:mw": 500.0, "th:gas_ccgt_new:rendement": 0.6, "th:gas_ccgt_new:variable": 1.6,
         "th:gas_ccgt_new:co2": 0.205, "th:gas_ccgt_new:combustible:gaz": 1.0}
    rar = ((0.15, 200.0), (0.15, 450.0), (0.5, 1600.0))
    # une centrale au gaz n'est pas découpée ; sans tranches une seule ; avec, la base (1 − Σ part) + les tranches
    assert E.tranches_h2(p, "gas_ccgt_new", 500.0, 100.0, 60.0, rar) == [("gas_ccgt_new", 500.0, 100.0)]
    assert E.tranches_h2(p, "hydrogen_ccgt", 1000.0, 101.6, 60.0) == [("hydrogen_ccgt", 1000.0, 101.6)]
    tr = E.tranches_h2(p, "hydrogen_ccgt", 1000.0, 101.6, 60.0, rar)
    assert [t[0] for t in tr] == ["hydrogen_ccgt", "hydrogen_ccgt_rarete1", "hydrogen_ccgt_rarete2", "hydrogen_ccgt_rarete3"]
    assert [round(t[1], 9) for t in tr] == [200.0, 150.0, 150.0, 500.0]
    assert tr[0][2] == 101.6
    for (_, marge), (_, _, cout) in zip(rar, tr[1:]):
        assert abs(cout - (60.0 + marge) / 0.6 - 1.6) < 1e-9
    # résolution : Allemagne seule, échanges avec les six autres zones imposés
    st = E.statuts("DE", autres="fixe")

    def prix_de(raretes):
        m = E.modele("test_h2_rarete", 2040, ["WS065"], statuts=st, valeur_h2=60.0, raretes_h2=raretes)
        lp = solve_with_extra_constraints(m, E.hooks(m))
        return E.prix_zones(m, lp)["DE"][1]

    p0, p1 = prix_de(()), prix_de(rar)
    assert p0.max() < 150 and (p0 > 1000).sum() == 0     # sans rareté : plafond = coût des turbines H₂ de base
    assert p1.max() > 2700 and (p1 > 1000).sum() > 10     # avec : le prix atteint la tranche de rareté (≈ 2 768 €/MWh)


def test_interconnexion_hypotheses_lues():
    """Cas F : les hypothèses « lu dans data/europe » (capacités FR-ES et FR-DE, gaz, CO₂, nucléaire) valent encore ce
    que disent les données ; le coût d'un MW de ligne est l'annuité du golfe de Gascogne (85,3 k€/MW/an à 4 %, 40 ans,
    1 %), 104,3 k€ à 25 ans ; le retrait est la capacité du golfe de Gascogne ; les constantes de la brique europe
    sont celles du cas."""
    M = _modele("F_interconnexion")
    for k, (h, d) in M.controle_donnees().items():
        assert abs(h - d) <= 0.01 * max(1.0, abs(d)) / 10, (k, h, d)
    assert abs(M.cout_annuel_mw() / 1e3 - 85.28) < 0.01
    assert abs(M.cout_annuel_mw(duree=25) / 1e3 - 104.3) < 0.05
    assert M.DELTAS[0] == -2.2 and M.ntc("ES", M.DELTAS[0])[("FR", "ES")] == 2800
    E = M.E
    assert (M.V("rendement_step"), M.V("rendement_batterie"), M.V("hurdle"), M.V("valeur_h2"), M.V("defaillance")) == (
        E.RENDEMENT_STEP, E.RENDEMENT_BATTERIE, E.HURDLE, E.VALEUR_H2, E.DEFAILLANCE)



def test_acierie_flexibilite_analytique():
    """Cas K, électricité à 10 €/MWh douze heures par jour et 100 €/MWh les douze autres (gaz 33,2 €/MWh, CO₂ 97,5 €/t).

    Électrolyseur fixé : son seul coût marginal est l'électricité. À 10 €/MWh, l'hydrogène (4,6 MWh d'électrolyse par
    tonne) bat le captage ; à 100 €/MWh, le captage gagne. Four libre : moitié hydrogène, moitié captage, et la valeur
    de la flexibilité est la moitié de l'écart de coût aux heures creuses. Four figé : tenir une part d'hydrogène
    constante coûterait l'électricité au prix moyen (55 €/MWh), plus cher que le captage : il reste au captage. Une rampe
    d'un jour, sur des créneaux de 12 h, garde une partie de la valeur, pas toute.
    """
    M = _modele("K_acierie_dri")
    s = _SerieFixe(M.central("tyndp2026", 2030), np.tile(np.r_[np.full(12, 10.0), np.full(12, 100.0)], 365))
    df, _ = M.resoudre(M.sites_rampes(s, "", ("fige", 24, "libre")))
    df["v"] = M.valeur_flexibilite(df)
    r = df.set_index("rampe")
    V = M.V
    cap = V("gaz_par_t_captage") * 33.2 + V("co2_mode_captage") * 97.5 + V("co2_capte") * V("co2_transport_stockage")
    ecart = cap + V("elec_four_captage") * 10 - (V("h2_par_t") * V("elec_conso_2030") + V("elec_four")) * 10
    assert abs(r.loc["libre", "part_h2"] - 0.5) < 1e-6 and abs(r.loc["fige", "part_h2"]) < 1e-6, r.part_h2.to_dict()
    assert abs(r.loc["libre", "v"] - 0.5 * ecart) < 1e-3, (r.loc["libre", "v"], 0.5 * ecart)
    assert 0 < r.loc["24", "v"] < r.loc["libre", "v"]
    assert M.seuil_hydrogene(33.2, 97.5, 2030) > 10


def test_prix_pourquoi_hypotheses_lues():
    """Cas 0 : les valeurs de lecture de hypotheses.yaml suivent leurs sources (cas D, data/europe), et un levier se
    recalcule depuis les Parquet."""
    import pandas as pd

    H0 = load_hypotheses(REPO / "00_prix" / "hypotheses.yaml")
    HD = load_hypotheses(REPO / "D_electrolyseur" / "hypotheses.yaml")
    for k in ("gaz_tyndp2024_2030", "co2_tyndp2024_2030", "gaz_tyndp2026_2030", "co2_tyndp2026_2030",
              "gaz_tyndp2026_2040", "co2_tyndp2026_2040"):
        assert H0.value(k) == HD.value(k), k
    parc = pd.read_parquet(REPO / "data" / "europe" / "eu_parc.parquet").query("annee == 2030")
    v = lambda z, c: float(parc[(parc.zone == z) & (parc.cle == c)].valeur.iloc[0])  # noqa: E731
    assert sorted(H0.value("rendements_ccgt")) == sorted(
        round(v("FR", f"th:gas_ccgt_{n}:rendement"), 2) for n in ("present_1", "present_2", "new"))
    assert abs(H0.value("facteur_co2_gaz") - v("FR", "th:gas_ccgt_new:co2")) < 1e-4
    assert abs(H0.value("variable_ccgt") - v("FR", "th:gas_ccgt_new:variable")) < 1e-9
    nuc = v("EU", "prix_nucleaire") / v("EU", "rendement_nucleaire") + v("EU", "variable_nucleaire")
    assert abs(H0.value("cout_nucleaire") - nuc) < 0.01
    sys.path.insert(0, str(REPO / "00_prix"))
    import analyse

    p = analyse.pourquoi((2030,)).set_index("levier")
    assert abs(p.loc["meteo", "bas"] - 37.8) < 0.05 and abs(p.loc["meteo", "haut"] - 64.2) < 0.05
    assert abs(p.loc["modele", "haut"] - 57.5) < 0.05 and p.loc["defaillance", "n"] == 2


def test_industrie_flexible_analytique():
    """Cas L, blocs flexibles preneurs de prix (1 GW moyen) : à prix constant, la flexibilité ne rapporte rien ; à
    10 €/MWh douze heures par jour et 100 €/MWh les douze autres, l'électrolyseur à demande annuelle (deux fois le
    ruban) consomme tout aux heures creuses et gagne 45 €/MWh, la chaudière hybride passe au gaz aux heures chères et
    gagne (100 − 0,99 × coût de la vapeur au gaz) / 2 ; réservoir et stockage, qui perdent un peu d'énergie, gagnent
    moins que la demande annuelle. ≈ 10 s. Plus le crochet de la brique : ``france_model`` accepte des composants en plus."""
    M = _modele("L_industrie_flexible")
    h = np.arange(8760) % 24
    df, _ = M.preneur_de_prix({"plat": np.full(8760, 50.0), "jour_nuit": np.where(h < 12, 10.0, 100.0)})
    r = df.set_index("serie")
    for c in M.FLEXIBLES:  # à prix plat, rien à gagner ; réservoir et stockage ne servent pas (sinon ils perdraient)
        assert abs(r.loc["plat", f"gain_eur_mwh_{c}"]) < 1e-6, (c, r.loc["plat", f"gain_eur_mwh_{c}"])
    j = r.loc["jour_nuit"]
    assert abs(j["gain_eur_mwh_electrolyse_annuelle"] - 45.0) < 1e-3, j.to_dict()
    hyb = (100 - M.V("chaud_rendement") * M.cout_vapeur_gaz()) / 2
    assert abs(j["gain_eur_mwh_chaudiere_hybride"] - hyb) < 1e-3, (j["gain_eur_mwh_chaudiere_hybride"], hyb)
    for c in ("electrolyse_reservoir", "chaudiere_stockage"):
        assert 0 < j[f"gain_eur_mwh_{c}"] < 45.0, (c, j[f"gain_eur_mwh_{c}"])
    assert abs(M.cout_flexibilite("chaudiere_hybride", 1.0)["total"] * 1e6 -
               1000 * M.V("chaud_rendement") * (M.annuite(M.V("gaz_invest"), M.V("gaz_duree")) + M.V("gaz_fixe"))) < 1e-3


def test_mix_100_enr_echelle_detection_et_hypotheses():
    """Cas G : le facteur d'échelle couvre la demande annuelle moyenne + marge (WS central), le parc ~100 % EnR
    annule thermique, nucléaire et électrolyse, les hypothèses lues sont les constantes de la brique europe, et la
    détection de la pire semaine retrouve la bonne fenêtre sur un résidu synthétique."""
    M = _modele("G_mix_100_enr")
    E = M.E
    st = M.statuts()
    ws0 = M.ws_central()
    for z in M.ZONES_G:
        s = M.facteur_echelle(z)
        assert abs(s - float(M.H.value(f"echelle_{z.lower()}"))) < 1e-3, z
        ez = E.entrees(M.ANNEE, ws0, z, st)
        caps = M.capacites(z)
        enr = sum(caps[f"capacite_{t}"] * ez.cf[t].sum() for t in E.VRE if caps.get(f"capacite_{t}", 0) > 0)
        lac = float(np.mean([E.entrees(M.ANNEE, w, z, st).lac_hebdo.sum() for w in E.ws_publies(M.ANNEE)]))
        dem = float(np.mean([E.entrees(M.ANNEE, w, z, st).demande_nette.sum() for w in E.ws_publies(M.ANNEE)]))
        assert enr + lac >= (1 + M.V("marge")) * dem - 1e-6 * dem, z
        assert caps["capacite_nucleaire"] == 0 and caps["capacite_electrolyse"] == 0
        assert all(v == 0 for k, v in caps.items() if k.startswith("th:") and k.endswith(":mw"))
    r = np.zeros(8760)
    r[10 * 168:11 * 168] = 100.0
    k, v = M.pire_semaine(r)
    assert k == 10 and abs(v - 100 * 168) < 1e-6
    assert (M.V("rendement_step"), M.V("rendement_batterie"), M.V("hurdle"), M.V("valeur_h2"), M.V("defaillance")) == (
        E.RENDEMENT_STEP, E.RENDEMENT_BATTERIE, E.HURDLE, E.VALEUR_H2, E.DEFAILLANCE)
    assert (M.V("rendement_fer_air"), M.dissipation_horaire()) == (E.RENDEMENT_FER_AIR, E.DISSIPATION_FER_AIR)


def test_mix_100_enr_fer_air():
    """Cas G, stockage de 100 h : les parts par pays de hypotheses.yaml sont celles de la demande et somment à 1, la
    variante donne puissance × durée en énergie, l'autodécharge de 1 %/jour se convertit en perte horaire, et le coût
    annuel d'un point est refait à la main (EnR, fer-air, turbine, combustible, défaillance)."""
    import importlib.util

    import pandas as pd

    M = _modele("G_mix_100_enr")
    avant = sys.modules.get("model")
    sys.modules["model"] = M  # couts.py fait « import model as M » : le temps de le charger
    try:
        spec = importlib.util.spec_from_file_location("couts_G", REPO / "G_mix_100_enr" / "couts.py")
        C = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(C)
    finally:
        if avant is None:
            sys.modules.pop("model")
        else:
            sys.modules["model"] = avant

    parts = M.parts_fer_air()
    assert abs(sum(parts.values()) - 1) < 1e-12
    tot = 0.0
    for z in M.ZONES_G:
        assert abs(parts[z] - M.V(f"part_fer_air_{z.lower()}")) < 1e-4, z
        caps = M.capacites(z, M.VARIANTES["fer_air"])
        assert abs(caps["energie_fer_air"] - caps["capacite_fer_air"] * M.V("duree_fer_air")) < 1e-6
        tot += caps["capacite_fer_air"]
        assert "capacite_fer_air" not in M.capacites(z)
    assert abs(tot - M.V("fer_air_gw") * 1000) < 1.0  # parts arrondies à 1e-4
    M.H.get("autodecharge_fer_air")["valeur"] = 1  # 1 %/jour : la perte horaire, composée sur 24 h, rend 1 %
    try:
        assert abs((1 - M.dissipation_horaire()) ** 24 - 0.99) < 1e-12
    finally:
        M.H.get("autodecharge_fer_air")["valeur"] = 0
    # un point : EnR ×1,2, 50 GW de fer-air, 20 GW de turbine, 2 TWh délestés, 3 TWh de turbine, à 4 %
    p = pd.DataFrame([{"vre": 1.2, "fer_air_gw": 50.0, "turbine_gw": 20.0, "delestage_twh": 2.0, "turbine_twh": 3.0}])
    c = (100 / 100 + 10) / 1.13  # 100 $/kW à 100 h + 10 $/kWh → €/kWh
    r, crf = 0.04, lambda r, n: r / (1 - (1 + r) ** -n)
    enr = 0.0
    for z in M.ZONES_G:
        caps = M.capacites(z)
        for t in M.E.VRE:
            if caps.get(f"capacite_{t}", 0) > 0:
                k = C.A.couts("pv" if t == "pv_toiture" else t, 2040)
                enr += caps[f"capacite_{t}"] * 1e3 * (k.capex * crf(r, k.duree) + k.opex)
    attendu = (0.2 * enr + 50e6 * 100 * c * (crf(r, 20) + 0.01) + 20e6 * 500 * crf(r, 25)
               + 3e6 * 60 / 0.5 + 2e6 * 3000) / 1e9
    assert abs(C.cout_annuel(p, c, r).iloc[0] - attendu) < 1e-9 * attendu, (C.cout_annuel(p, c, r).iloc[0], attendu)
    # brique europe : P MW et E MWh électriques rendus → capacités de pommes P/η et E/η, charge bornée à P par un crochet
    from pommes_cases.solve import build_lp
    caps = M.capacites("FR", {"fer_air_gw": 10.0})
    m = M.E.modele("test_fa", M.ANNEE, ["WS071"], statuts=M.E.statuts("FR", autres="fixe"), capacites={"FR": caps})
    lp, q = build_lp(m)
    M.E.hooks(m)(lp, q)
    eta, pmw = M.E.RENDEMENT_FER_AIR, caps["capacite_fer_air"]
    assert m.meta["fer_air"] == {"FR": pmw}
    pc = float(q.storage_power_capacity_investment_max.sel(area="FR", storage_tech="fer_air").max())
    ec = float(q.storage_energy_capacity_investment_max.sel(area="FR", storage_tech="fer_air").max())
    assert abs(pc - pmw / eta) < 1e-6 and abs(ec - caps["energie_fer_air"] / eta) < 1e-3, (pc, ec)
    assert "fer_air_charge_FR" in lp.constraints


def test_mix_100_enr_delestage_analytique():
    """Cas G : France seule modélisée, tout le parc à zéro sauf le délestage — l'énergie délestée est exactement la
    demande nette de l'année. ≈ 15 s."""
    M = _modele("G_mix_100_enr")
    E = M.E
    from pommes_cases.solve import solve_with_extra_constraints
    st = E.statuts("FR", autres="fixe")
    p = M.capacites("FR")
    for k in list(p):
        if k.startswith(("th:", "dsr:", "ely:")):
            p[k] = 0.0
    for t in E.VRE:
        p[f"capacite_{t}"] = 0.0
    p.update({k: 0.0 for k in ("capacite_nucleaire", "capacite_lac", "capacite_step", "capacite_step_pompe",
                               "energie_step", "capacite_batterie", "capacite_batterie_gwh", "capacite_electrolyse")})
    m = E.modele("test_G", M.ANNEE, ["WS071"], statuts=st, capacites={"FR": p})
    lp = solve_with_extra_constraints(m, E.hooks(m))
    shed = float(lp.solution["operation_load_shedding_power"].sel(resource=E.ELEC, area="FR").sum())
    dem = E.entrees(M.ANNEE, "WS071", "FR", st).demande_nette.sum()
    assert abs(shed - dem) < 1e-6 * dem, (shed, dem)


def test_h2_ailleurs_analytique():
    """Cas J, vent constant (facteur de charge net 0,4), pas de soleil : rien à stocker. L'électrolyseur tourne en ruban
    (100 MW_H2) et l'éolien couvre juste sa consommation ; le coût par kg est la somme des deux annuités et coûts fixes,
    à 4 % et à 12 %. Avec le réseau à 5 €/MWh et rien d'autre à construire, l'électrolyseur achète tout au réseau. Fer
    en ruban : le four ajoute son annuité par tonne, l'hydrogène et l'électricité qu'il consomme suivent la même chaîne.
    ≈ 20 s."""
    M = _modele("J_h2_ailleurs")
    V, a, d = M.V, 0.4, M.demande_h2()
    M.profils = lambda site, meteo: {"pv": np.zeros(8760), "eolien": np.full(8760, a)}
    sites = [M.Site("vent4", "maroc", techs=("eolien",), wacc=0.04), M.Site("vent12", "maroc", techs=("eolien",), wacc=0.12),
             M.Site("reseau", "maroc", techs=(), reseau=5.0),
             M.Site("fer", "maroc", techs=("eolien",), produit="fer", wacc=0.04)]
    df, _ = M.resoudre(sites)
    r = df.set_index("config")
    elec = lambda w: V("elec_invest") * M.annuite(w, V("elec_duree")) + V("elec_fixe")  # €/MW_H2/an
    eol = lambda w: V("eol_invest") * M.annuite(w, V("eol_duree")) + V("eol_fixe")  # €/MW/an
    for w, n in ((0.04, "vent4"), (0.12, "vent12")):
        attendu = d * (elec(w) + V("elec_conso") / a * eol(w)) / M.kg_par_an()
        assert abs(r.loc[n, "cout"] - attendu) < 1e-6 * attendu, (n, r.loc[n, "cout"], attendu)
        assert abs(r.loc[n, "electrolyseur_mw_h2"] - d) < 1e-6 and r.loc[n, "reservoir_mwh"] < 1e-6
    attendu = d * (elec(0.08) + V("elec_conso") * 8760 * 5.0) / M.kg_par_an()
    assert abs(r.loc["reseau", "cout"] - attendu) < 1e-6 * attendu, (r.loc["reseau", "cout"], attendu)
    q = M.fer_horaire()
    h2, e = q * V("h2_par_t_dri"), q * V("elec_dri")
    four = V("four_invest") * (M.annuite(0.04, V("four_duree")) + V("four_fixe"))  # €/t
    attendu = four + (h2 * elec(0.04) + (h2 * V("elec_conso") + e) / a * eol(0.04)) / (q * 8760)
    assert abs(r.loc["fer", "cout"] - attendu) < 1e-6 * attendu, (r.loc["fer", "cout"], attendu)


def test_e_kerosene_analytique():
    """Cas I, CO₂ cimenterie, série TYNDP 2026 2030. Deux résolutions.

    (a) Prix plat à 50 €/MWh : `base` (ruban) et `libre` coûtent pareil — rien à gagner à décaler, pas de réservoir,
    facteur de charge 1 — coût du litre refait à la main ; `h50` (au plus 50 % des heures à pleine puissance) a un
    facteur de charge de 0,5 et coûte plus cher que le ruban (mais moins que le double d'investissement complet, le
    réservoir d'H₂ découplant l'électrolyseur de la synthèse). (b) Prix 10 €/MWh la nuit, 100 €/MWh le jour : la règle
    horaire coûte au moins autant que la mensuelle, et la part RFNBO vaut 1. ≈ 6 min.
    """
    M = _modele("I_e_kerosene")
    V = M.V
    h2_mwh = M.h2_mwh_par_t()                                    # MWh_H2 par t de kérosène
    elec_mwh_t = h2_mwh * V("elec_conso_2030") + V("ft_elec_mwh")  # MWh_e par t de kérosène
    a20 = 0.08 / (1 - 1.08 ** -20)
    capex_t = h2_mwh * (a20 * V("elec_invest_2030") + V("elec_fixe")) / 8760 + (a20 * V("ft_invest") + V("ft_fixe"))
    co2_t = V("co2_par_t") * V("prix_co2_cimenterie")
    attendu = lambda fc, p: (capex_t / fc + elec_mwh_t * p + co2_t) * V("densite_kerosene") / 1000.0  # €/L
    # (a) prix plat : le ruban est optimal, le profil libre ne change rien, h50 paie double capacité
    s = _SerieFixe(M.central("tyndp2026", 2030), np.full(8760, 50.0))
    df, _ = M.resoudre(M.sites_configs(s, "", ("base", "libre", "h50")))
    r = df.set_index("config")
    assert abs(r.loc["base", "cout_l"] - attendu(1.0, 50.0)) < 1e-6 * attendu(1.0, 50.0), (r.loc["base", "cout_l"], attendu(1.0, 50.0))
    assert r.loc["base", "reservoir_mwh"] < 1e-6 and abs(r.loc["base", "facteur_charge_ft"] - 1.0) < 1e-6
    assert abs(r.loc["libre", "cout_l"] - r.loc["base", "cout_l"]) < 1e-6
    assert abs(r.loc["h50", "facteur_charge_ft"] - 0.5) < 1e-6
    assert r.loc["base", "cout_l"] < r.loc["h50", "cout_l"] < attendu(0.5, 50.0), (r.loc["base", "cout_l"], r.loc["h50", "cout_l"], attendu(0.5, 50.0))
    # (b) jour/nuit : la règle horaire coûte au moins autant que la mensuelle, part RFNBO = 1
    h = np.arange(8760) % 24
    s = _SerieFixe(M.central("tyndp2026", 2030), np.where(h < 12, 10.0, 100.0))
    df, _ = M.resoudre(M.sites_configs(s, "", ("rfnbo_mensuelle", "rfnbo_horaire")))
    r = df.set_index("config")
    assert (df.part_rfnbo > 1 - 1e-6).all(), df.part_rfnbo.tolist()
    assert r.loc["rfnbo_mensuelle", "cout_l"] <= r.loc["rfnbo_horaire", "cout_l"] + 1e-6, r.loc[["rfnbo_mensuelle", "rfnbo_horaire"], "cout_l"].to_dict()
    # la règle est bien le code du cas D, importé tel quel (module "model_cas_D" chargé par le modèle du cas I)
    MD = sys.modules["model_cas_D"]
    assert M.crochet_regle is MD.crochet_regle and M.ICI.name == "I_e_kerosene"


def test_data_center_analytique():
    """Cas N, site preneur de prix (85 MW plats) : à prix constant, aucun levier ne rapporte (les stockages perdraient) ;
    avec 100 heures à 1 000 €/MWh, les groupes gagnent (1 000 − coût de marche) × 85 MW × 100 h, ou la moitié sous le
    plafond de 50 h, le bridage à 620 €/MWh gagne (1 000 − 620) × 30 % de la charge × 100 h, et sans les heures au
    plafond plus rien ; raccordement limité à 60 % pendant 85 h, à prix constant : les groupes couvrent l'écart, au
    surcoût (coût de marche − prix) par MWh ; couches du raccordement et heures de pointe du TURPE. ≈ 15 s."""
    M = _modele("N_data_center")

    class Fixe:
        jeu, scenario, annee, meteo = "fixe", "-", 2035, None

        def __init__(self, nom, p):
            self.id, self._p = nom, np.asarray(p, float)

        def prix(self):
            return self._p

        def heures(self):
            return M.ANNEE_SYS, None

        def groupes(self):
            return M.cout_groupes("tyndp2026", 2035)

    L, cg = 0.85 * M.P_MW, M.cout_groupes("tyndp2026", 2035)
    assert 310 < cg < 325 and abs(cg - 350) > 1 and abs(cg - 360.3) > 1, cg  # 2035 : pas d'égalité avec les effacements ni le fioul
    assert abs(M.cout_groupes("tyndp2024", 2030) - (42.12 / M.V("groupes_rendement") + M.V("groupes_co2") * 113.4)) < 1e-9
    cs = [M.Config("rigide"), M.Config("g500", ["groupes"]), M.Config("g50", ["groupes"], plafond_h=50),
          M.Config("b620", ["bridage"]), M.Config("stock", ["onduleurs", "batterie", "deplacable"])]
    df, _ = M.site(Fixe("plat", np.full(8760, 50.0)), cs)
    assert (df.gain_eur.abs() < 1e-3).all(), df[["config", "gain_eur"]].to_dict("records")
    p = np.full(8760, 50.0)
    p[np.arange(100) * 80] = 1000.0
    r = M.site(Fixe("pics", p), cs + [M.Config("g500_sp", ["groupes"], sans_plafond=True)])[0].set_index("config")
    assert abs(r.loc["g500", "gain_eur"] - (1000 - cg) * L * 100) < 1e-3 * L, r.loc["g500", "gain_eur"]
    assert abs(r.loc["g50", "gain_eur"] - (1000 - cg) * L * 50) < 1e-3 * L, r.loc["g50", "gain_eur"]
    assert abs(r.loc["b620", "gain_eur"] - (1000 - 620) * M.V("bridage_part") * L * 100) < 1e-3 * L
    assert r.loc["g500", "groupes_prix_declenchement"] == 1000.0 and abs(r.loc["g500", "co2_t"] - L * 100 * M.V("groupes_co2")) < 1e-6
    assert abs(r.loc["g500_sp", "gain_eur"]) < 1e-3 and r.loc["g500_sp", "h_plafond"] == 100
    c = M.Config("c60", ["groupes", "arret"], raccordement=0.6, limitation_h=85)
    r = M.site(Fixe("plat", np.full(8760, 50.0)), [M.Config("rigide"), c])[0].set_index("config")
    ecart = (L - 0.6 * M.P_MW) * 85
    assert abs(r.loc["c60", "ecart_mwh"] - ecart) < 1e-6 and abs(r.loc["c60", "groupes_mwh"] - ecart) < 1e-3
    assert abs(-r.loc["c60", "gain_eur"] - ecart * (cg - 50)) < 1e-3 * L, (r.loc["c60", "gain_eur"], ecart * (cg - 50))
    assert abs(r.loc["c60", "groupes_mwh_lim85"] - ecart) < 1e-3 and abs(r.loc["rigide", "import_mwh_lim85"] - L * 85) < 1e-6
    # couches : 15 MW « demander juste », 25 MW de flexibilité ; le TURPE ne compte que si toute sa pointe est couverte
    assert abs(r.loc["c60", "mw_juste"] - 15) < 1e-9 and abs(r.loc["c60", "mw_flex"] - 25) < 1e-9
    assert r.loc["c60", "couverture_pointe_turpe"] < 1 and r.loc["c60", "economie_turpe_eur"] == 0.0
    assert abs(r.loc["c60", "economie_raccordement_eur"] - 25 * M.annuite_renforcement()) < 1e-6
    assert abs(M.economie_raccordement(25, 1.0) - 25 * (M.annuite_renforcement() + 600)) < 1e-6
    pointe = M.heures_pointe_turpe(2035)
    assert 240 <= pointe.sum() <= 270, pointe.sum()


def test_ete_bridage():
    """Variante d'été du cas C (``C_thermosensibilite/ete``) : le bridage vaut 0 sous t0 et u_max au-dessus de t1, la
    disponibilité reste sous l'enveloppe du cas C ; l'été construit atteint l'été 2026 et le calage redonne les t0, t1
    et la perte de hypotheses.yaml ; la fréquence de 2035 donne 2 étés comme 2003 et aucun comme 2026 ; coûts annuels
    affichés = calculés ; la sécheresse ne touche que l'été. Sans résolution, ≈ 10 s."""
    import importlib.util

    spec = importlib.util.spec_from_file_location("model_ete", REPO / "C_thermosensibilite" / "ete" / "model.py")
    M = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = M
    spec.loader.exec_module(M)
    c = M.Courbe.du_cas()
    assert c.u_max == M.V("u_max") and abs(M.V("u_max") - (13.4 - 1.8) / (13.4 / 0.29)) < 0.005
    assert (c.u(np.zeros(M.N)) == 0).all() and np.allclose(c.u(np.full(M.N, c.t1 + 5))[500:], c.u_max)
    tc = M.temperature(M.CONSTRUIT)
    env = M.S.communs(M.ANNEE)["nucleaire_dispo"]
    assert (M.bridage(tc) <= env + 1e-12).all() and abs(M.indice_ete(tc) - M.SEUIL_2026) < 1e-9
    assert abs(M.SEUIL_2026 - M.V("jja_2026")) < 0.05
    k = M.calage()
    assert abs(k.t0 - c.t0) < 0.02 and abs(k.t1 - c.t1) < 0.02, (k, c)
    assert abs(M.perte_nucleaire(tc)[0] - M.V("perte_cible")) < 0.1
    f = {x["fenetre"]: x for x in M.frequence([2035])}
    assert (f[2035]["n_2003"], f[2035]["n_2026"]) == (2, 0) and f[2035]["ws_2003"] == ["WS043", "WS045"]
    assert abs(M.cout_batterie() - M.V("batteries_annuel")) < 0.05 and abs(M.cout_pv() - M.V("pv_annuel")) < 0.05
    dec = M.C.decomposition()
    ref, sec = (M.annee(M.CONSTRUIT, M.SCENARIOS[s], dec) for s in ("reference", "pire"))
    hors = np.ones(M.N, bool)
    hors[M.ETE.start - 168:M.ETE.stop + 168] = False
    assert np.allclose(ref.fixe[hors], sec.fixe[hors]) and (sec.fixe[M.ETE] <= ref.fixe[M.ETE]).all()
    assert (sec.lac_hebdo <= ref.lac_hebdo).all() and sec.lac_hebdo.sum() < ref.lac_hebdo.sum()
    assert np.allclose(sec.demande - ref.demande, dec.clim(tc))  # clim × 2 : une part clim en plus


if __name__ == "__main__":
    for name, f in list(globals().items()):
        if name.startswith("test_"):
            f()
            print("ok", name)
