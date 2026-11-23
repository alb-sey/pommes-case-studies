"""Cas 1 — Le contrat qui fait construire le solaire et l'éolien vaut-il ce qu'il coûte ?

Pas d'optimisation : des sommes heure par heure sur les prix du dépôt (``data/prix``) et les profils de production de
la même année météo (``data/meteo``). Quatre méthodes, dans l'ordre du notebook :

1. **la valeur captée** : prix capté, facteur de valeur, revenu par kW (:func:`valeur`, :func:`meteo_croisee`) ;
2. **le coût de l'année de mise en service** : coûts de RTE 2026 interpolés, ou ceux du cas D (:func:`couts`) ;
3. **le taux de rentabilité** sur une trajectoire de revenus 2030 → 2050 (:func:`annuel`, :func:`tri`) ;
4. **le contrat pour différence** : prix d'exercice, coût pour l'État face à l'économie de financement
   (:func:`verdict`), robustesse du camp (:func:`taux_equilibre`), dispersion d'une année météo à l'autre
   (:func:`annees_meteo`) et formes de contrat (:data:`REGLES`, :func:`evaluer`).

Conventions : montants en €/kW/an (ou €/kW pour un CAPEX), prix en €/MWh, production en MWh par kW et par an ; euros
constants (coûts de RTE en € 2025) ; taux réels avant impôt. Le coût du contrat pour l'État est positif quand l'État
paie, négatif quand le producteur reverse.

Toutes les valeurs viennent de ``hypotheses.yaml`` ; les coûts du cas D, de ``D_electrolyseur/hypotheses.yaml``.
``python 01_contrat/analyse.py`` imprime les verdicts de 2030.
"""

from __future__ import annotations

import functools
import itertools
import sys
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.optimize import brentq

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from pommes_cases import meteo as _meteo  # noqa: E402
from pommes_cases import prices as _prices  # noqa: E402
from pommes_cases.hypotheses import load_hypotheses  # noqa: E402

H = load_hypotheses(HERE / "hypotheses.yaml")
V = H.value
HD = load_hypotheses(HERE.parent / "D_electrolyseur" / "hypotheses.yaml")   # le second axe de coûts, lu à la source

FILIERES = ("pv", "eolien_terrestre", "eolien_mer")
NOMS = {"fr": {"pv": "solaire au sol", "eolien_terrestre": "éolien terrestre", "eolien_mer": "éolien en mer"},
        "en": {"pv": "ground-mounted solar", "eolien_terrestre": "onshore wind", "eolien_mer": "offshore wind"}}
_CLE = {"pv": "pv", "eolien_terrestre": "eol", "eolien_mer": "mer"}  # préfixe des hypothèses de coût (et du cas D)

# Les sept futurs du verdict : un jeu, un scénario, ses années cibles. Au-delà de la dernière année, le revenu reste
# celui de la dernière (2050 pour le TYNDP 2026, 2040 pour l'étage 1). Trois années météo pondérées par année cible.
FUTURS = {
    "tyndp2026": ("tyndp2026", "NT+", (2030, 2035, 2040, 2050)),
    **{f"etage1_{fam}_g{g}": ("etage1_tyndp2026", f"{fam}_g{g}-d1000", (2030, 2035, 2040))
       for fam in ("tyndp", "ppe") for g in (15, 30, 65)},
}
NOMS_FUTURS = {
    "fr": {"tyndp2026": "TYNDP 2026 NT+", **{f"etage1_{f}_g{g}": f"étage 1, {lab}, gaz {g}" for f, lab in
                                              (("tyndp", "hypothèses du TYNDP"), ("ppe", "trajectoire PPE"))
                                              for g in (15, 30, 65)}},
    "en": {"tyndp2026": "TYNDP 2026 NT+", **{f"etage1_{f}_g{g}": f"stage 1, {lab}, gas {g}" for f, lab in
                                              (("tyndp", "TYNDP assumptions"), ("ppe", "French PPE path"))
                                              for g in (15, 30, 65)}},
}
# « Étage 1 » : les prix que calcule le modèle POMMES (16 zones) sur les hypothèses du TYNDP 2026 NT+ (jeu
# etage1_tyndp2026), en deux familles (hypothèses du TYNDP, trajectoire française PPE) et trois prix du gaz.
NUAGE = ("etage1_tyndp2026", "nuage_gtyndp-d1000")   # les 30 années météo de la France, gaz du TYNDP
SOURCES = ("rte", "rte_2024", "cas_d")               # coûts interpolés (défaut), coûts de 2024 figés, coûts du cas D


# --------------------------------------------------------------------------- prix et profils (lus une fois)

@functools.lru_cache(maxsize=None)
def _jeu(jeu: str) -> pd.DataFrame:
    d = _prices.read_set(jeu)       # empreinte SHA-256 contrôlée
    return d[d.zone == "FR"]


@functools.lru_cache(maxsize=None)
def _pecd() -> pd.DataFrame:
    d = _meteo.read_meteo("pecd2026")
    return d[d.zone == "FR"]


@functools.lru_cache(maxsize=4096)
def serie(jeu: str, scenario: str, annee: int, meteo: str) -> np.ndarray:
    """Le prix horaire de la France (€/MWh, 8 760 h)."""
    d = _jeu(jeu)
    s = d[(d.scenario == scenario) & (d.annee == annee) & (d.meteo == meteo)].sort_values("hour")
    if len(s) != 8760:
        raise KeyError(f"{jeu} {scenario} {annee} {meteo} : {len(s)} heures")
    return s.price.to_numpy(float)


@functools.lru_cache(maxsize=4096)
def profil(filiere: str, annee: int, meteo: str) -> np.ndarray:
    """Le facteur de charge horaire de la France (MW/MW), PECD 2026, même scénario météo que les prix."""
    d = _pecd()
    s = d[(d.annee == annee) & (d.meteo == meteo)].sort_values("hour")
    if len(s) != 8760:
        raise KeyError(f"pecd2026 FR {annee} {meteo} : {len(s)} heures")
    return s[filiere].to_numpy(float)


def meteos(jeu: str, scenario: str, annee: int) -> list[str]:
    d = _jeu(jeu)
    return sorted(d[(d.scenario == scenario) & (d.annee == annee)].meteo.unique())


@functools.lru_cache(maxsize=None)
def production_moyenne(filiere: str) -> float:
    """MWh par kW et par an : la moyenne des 90 profils de la France (30 années météo × 2030, 2035, 2040)."""
    d = _pecd()
    v = [profil(filiere, a, w).sum() / 1000 for a in (2030, 2035, 2040) for w in sorted(d[d.annee == a].meteo.unique())]
    return float(np.mean(v))


# --------------------------------------------------------------------------- 1. la valeur captée

def valeur(p: np.ndarray, q: np.ndarray) -> dict:
    """Prix moyen, prix capté (moyenne des prix pondérée par la production), facteur de valeur (prix capté ÷ prix
    moyen), revenu par kW et par an, heures sous 5 €/MWh."""
    pc = float((p * q).sum() / q.sum())
    return {"prix_moyen": float(p.mean()), "prix_capte": pc, "facteur_valeur": pc / float(p.mean()),
            "revenu_kw": float((p * q).sum() / 1000), "production_kwh_kw": float(q.sum()),
            "heures_sous_5": int((p < V("seuil_prix_bas")).sum())}


def meteo_croisee(annee: int, filiere: str, jeu: str = NUAGE[0], scenario: str = NUAGE[1]) -> dict:
    """Facteur de valeur médian à météo égale, et en croisant chaque série de prix avec le profil d'une autre année
    météo (toutes les paires) : le piège des profils et des prix qui n'ont pas la même météo."""
    ws = meteos(jeu, scenario, annee)
    P = {w: serie(jeu, scenario, annee, w) for w in ws}
    Q = {w: profil(filiere, annee, w) for w in ws}
    fv = lambda a, b: float((P[a] * Q[b]).sum() / Q[b].sum() / P[a].mean())  # noqa: E731
    return {"annee": annee, "filiere": filiere, "n_meteo": len(ws),
            "fv_meme_meteo": float(np.median([fv(w, w) for w in ws])),
            "fv_meteos_croisees": float(np.median([fv(a, b) for a, b in itertools.permutations(ws, 2)])),
            "n_paires": len(ws) * (len(ws) - 1)}


# --------------------------------------------------------------------------- 2. le coût de l'année de mise en service

@dataclass
class Couts:
    capex: float   # €/kW
    opex: float    # €/kW/an
    duree: int     # ans


def couts(filiere: str, annee_service: int, source: str = "rte") -> Couts:
    """``rte`` : RTE 2026 interpolé à l'année de mise en service ; ``rte_2024`` : valeurs de 2024 figées ;
    ``cas_d`` : coûts du cas D (TYNDP 2024 ; solaire et éolien terrestre seulement)."""
    k = _CLE[filiere]
    if source == "cas_d":
        if filiere == "eolien_mer":
            raise KeyError("le cas D n'a pas d'éolien en mer")
        return Couts(HD.value(f"{k}_invest") / 1000, HD.value(f"{k}_fixe") / 1000, int(HD.value(f"{k}_duree")))
    x = 0.0 if source == "rte_2024" else (annee_service - V("annee_couts")) / (V("horizon_evolution") - V("annee_couts"))
    capex = V(f"{k}_materiel") * (1 + V(f"{k}_evol_materiel") * x) + V(f"{k}_autres")
    opex = V(f"{k}_opex") * (1 + V(f"{k}_evol_opex") * x)
    return Couts(capex, opex, int(V("duree_vie")))


def crf(r: float, n: int) -> float:
    """Facteur d'annuité : l'annuité constante qui rembourse 1 € en n ans au taux r."""
    return r / (1 - (1 + r) ** -n) if r else 1 / n


def annuite(c: Couts, r: float) -> float:
    """€/kW/an : CAPEX dépensé au milieu de l'année de chantier, annualisé sur la durée de vie, plus les OPEX."""
    return c.capex * (1 + r) ** (0.5 * V("chantier")) * crf(r, c.duree) + c.opex


def lcoe(c: Couts, r: float, production_mwh_kw: float) -> float:
    """€/MWh : l'annuité divisée par la production annuelle (MWh/kW/an)."""
    return annuite(c, r) / production_mwh_kw


def fc_normatif(filiere: str) -> float:
    """Le facteur de charge normatif de RTE (scénario M0 de 2050), sans unité : sert au contrôle des LCOE et à
    l'écart avec les profils du PECD 2026."""
    return V(f"fc_normatif_{_CLE[filiere]}")


# --------------------------------------------------------------------------- 3. trajectoire de revenus et TRI

@functools.lru_cache(maxsize=None)
def annuel(futur: str, filiere: str) -> dict[int, tuple[float, float, float]]:
    """Par année cible : revenu (€/kW/an), production (MWh/kW/an) et production aux heures à prix nul, pondérés par
    les poids des trois années météo du TYNDP 2026."""
    jeu, sc, annees = FUTURS[futur]
    out = {}
    for a in annees:
        rev = prod = prod0 = 0.0
        for w, x in _meteo.ws_poids(a).items():
            p, q = serie(jeu, sc, a, w), profil(filiere, a, w)
            rev += x * (p * q).sum() / 1000
            prod += x * q.sum() / 1000
            prod0 += x * q[p <= V("seuil_prix_nul")].sum() / 1000
        out[a] = (rev, prod, prod0)
    return out


def trajectoire(d: dict[int, tuple], annee_service: int, n: int, i: int = 0) -> np.ndarray:
    """La i-ème grandeur de :func:`annuel` pour chaque année de vie, en ligne droite entre années cibles, constante
    au-delà de la dernière."""
    a = sorted(d)
    return np.array([np.interp(annee_service + k, a, [d[x][i] for x in a]) for k in range(n)])


def lisse(x: np.ndarray, r: float, n: int) -> float:
    """Une suite annuelle ramenée à son équivalent constant (même valeur actualisée au taux r)."""
    return crf(r, n) * float(sum(x[k] / (1 + r) ** (k + 1) for k in range(n)))


def tri(c: Couts, rev: np.ndarray) -> float:
    """Taux de rentabilité interne avant impôt : le taux auquel les revenus moins les OPEX remboursent juste le CAPEX.
    NaN s'il est sous −20 %."""
    f = lambda r: -c.capex * (1 + r) ** (0.5 * V("chantier")) + sum(  # noqa: E731
        (rev[k] - c.opex) / (1 + r) ** (k + 1) for k in range(c.duree))
    return brentq(f, -0.2, 0.5) if f(-0.2) > 0 else float("nan")


# --------------------------------------------------------------------------- 4. le contrat pour différence

def prix_exercice(filiere: str, annee_service: int, source: str = "rte") -> float:
    """€/MWh : l'annuité au taux du contrat divisée par la production moyenne, fixé d'avance pour tous les futurs."""
    return annuite(couts(filiere, annee_service, source), V("taux_contrat")) / production_moyenne(filiere)


def taux_equilibre(c: Couts, cout_etat: float) -> float:
    """Le taux de marché (réel, avant impôt) auquel l'économie de financement égale le coût du contrat pour l'État :
    annuité(r) − annuité(taux du contrat) = coût. Au-dessus de ce taux, le contrat est une assurance ; en dessous, une
    subvention. Vaut le taux du contrat si le coût est négatif ou nul (assurance à tout taux), NaN au-delà de 50 %."""
    rc = V("taux_contrat")
    g = lambda r: annuite(c, r) - annuite(c, rc) - cout_etat  # noqa: E731  (croissante en r)
    if g(rc) >= 0:
        return rc
    return brentq(g, rc, 0.5) if g(0.5) > 0 else float("nan")


def camp(cout_etat: float, economie: float) -> str:
    """« assurance » si le contrat coûte à l'État moins que l'économie de financement, « subvention » sinon."""
    return "assurance" if cout_etat < economie else "subvention"


def verdict(filiere: str, annee_service: int, futur: str, source: str = "rte") -> dict:
    """Le verdict d'un parc sous un futur : coût moyen du contrat pour l'État face à l'économie de financement, et
    taux de rentabilité sans contrat. Montants en €/kW/an, lissés sur la durée de vie au taux du contrat.

    Le prix d'exercice est calé sur la production moyenne des 90 profils (il est fixé avant la construction). Le coût
    ``cout_etat`` porte sur la production des années météo pondérées du futur ; ``cout_etat_production_moyenne``
    garde le prix capté du futur mais la production moyenne : l'écart des deux (``effet_volume``) est un effet de
    volume. ``marge`` = économie − coût (positive : assurance) ; ``marge_revenu`` la rapporte au revenu lissé (une
    erreur de ± 5 % sur le revenu, l'année des euros, déplace le coût de ± 5 % du revenu lissé). ``cout_etat_fc_rte`` :
    le coût si le parc produisait au facteur de charge normatif de RTE (profil mis à l'échelle, même forme, prix
    d'exercice recalculé) : coût + (1 − s) × revenu lissé, s = production normative ÷ production moyenne."""
    c = couts(filiere, annee_service, source)
    rc, rm = V("taux_contrat"), V("taux_marche")
    d = annuel(futur, filiere)
    rev, prod, prod0 = (trajectoire(d, annee_service, c.duree, i) for i in range(3))
    a_c, a_m = annuite(c, rc), annuite(c, rm)
    eco = a_m - a_c
    k = prix_exercice(filiere, annee_service, source)
    q_moy = production_moyenne(filiere)
    rev_l = lisse(rev, rc, c.duree)
    cout_etat = lisse(k * prod - rev, rc, c.duree)
    cout_pm = lisse((k - rev / prod) * q_moy, rc, c.duree)        # prix capté du futur × production moyenne
    s_fc = fc_normatif(filiere) * 8.76 / q_moy
    cout_fc = cout_etat + (1 - s_fc) * rev_l
    s = V("sensibilite_revenu")
    return {"filiere": filiere, "annee_service": annee_service, "futur": futur, "couts": source,
            "capex": c.capex, "opex": c.opex, "duree": c.duree,
            "annuite_contrat": a_c, "annuite_marche": a_m, "economie_financement": eco,
            "prix_exercice": k, "revenu_lisse": rev_l,
            "production_lissee": lisse(prod, rc, c.duree), "production_moyenne": q_moy,
            "cout_etat": cout_etat, "camp": camp(cout_etat, eco),
            "cout_etat_production_moyenne": cout_pm, "camp_production_moyenne": camp(cout_pm, eco),
            "effet_volume": cout_etat - cout_pm,
            "marge": eco - cout_etat, "marge_revenu": (eco - cout_etat) / rev_l,
            "taux_equilibre": taux_equilibre(c, cout_etat),
            "cout_etat_fc_rte": cout_fc, "camp_fc_rte": camp(cout_fc, eco),
            "cout_etat_sans_prix_nul": lisse(k * (prod - prod0) - rev, rc, c.duree),
            "part_prix_nul": lisse(prod0, rc, c.duree) / lisse(prod, rc, c.duree),
            "tri": tri(c, rev), "tri_moins": tri(c, rev * (1 - s)), "tri_plus": tri(c, rev * (1 + s))}


def robustesse(verdicts: list[dict]) -> dict:
    """Combien de camps tiennent : verdicts dont la marge est plus petite que la sensibilité du revenu (± 5 % du
    revenu lissé), et camps qui changent quand le taux de marché passe à chacune des variantes (7 et 9 %)."""
    s = V("sensibilite_revenu")
    proches = [v for v in verdicts if abs(v["marge"]) < s * v["revenu_lisse"]]
    out = {"n_verdicts": len(verdicts), "bande_revenu": s, "n_proches": len(proches),
           "proches": [{k: v[k] for k in ("filiere", "annee_service", "futur", "marge", "marge_revenu")} for v in proches]}
    for r in V("taux_marche_variantes"):
        change = [v for v in verdicts
                  if ("assurance" if np.isfinite(v["taux_equilibre"]) and r > v["taux_equilibre"] else "subvention") != v["camp"]]
        out[f"changent_a_{round(100 * r)}"] = len(change)
        out[f"liste_{round(100 * r)}"] = [{k: v[k] for k in ("filiere", "annee_service", "futur", "taux_equilibre")}
                                          for v in change]
    return out


def annees_meteo(filiere: str, annee_service: int = 2030, annee: int | None = None) -> list[dict]:
    """Année par année météo (les 30 de l'étage 1, gaz du TYNDP) : ce que le contrat coûte à l'État et ce que le
    producteur encaisse (marché + contrat), face à son annuité au taux du contrat."""
    annee = annee or V("annee_formes")
    k = prix_exercice(filiere, annee_service)
    a_c = annuite(couts(filiere, annee_service), V("taux_contrat"))
    out = []
    for w in meteos(*NUAGE, annee):
        p, q = serie(*NUAGE, annee, w), profil(filiere, annee, w)
        pay = float(((k - p) * q).sum() / 1000)
        out.append({"filiere": filiere, "annee_service": annee_service, "annee": annee, "meteo": w,
                    "prix_moyen": float(p.mean()), "production_mwh_kw": float(q.sum() / 1000),
                    "revenu_marche": float((p * q).sum() / 1000), "paiement_etat": pay,
                    "recette_producteur": float(k * q.sum() / 1000), "prix_exercice": k, "annuite_contrat": a_c})
    return out


# Une forme de contrat = une règle (p, q, q_ref, K) → paiement de l'État heure par heure (€ par MW). p : prix ;
# q : production réelle ; q_ref : production de référence ; K : prix d'exercice. Le groupe peut écrire la sienne.
REGLES = {
    "production_reelle": lambda p, q, qr, k: (k - p) * q,
    "sans_prix_nul": lambda p, q, qr, k: np.where(p > V("seuil_prix_nul"), (k - p) * q, 0.0),
    "financier_reference_fixe": lambda p, q, qr, k: (k - p) * qr,
}
NOMS_REGLES = {
    "fr": {"production_reelle": "payé sur la production réelle", "sans_prix_nul": "rien aux heures à prix nul",
           "financier_reference_fixe": "financier, référence fixée d'avance"},
    "en": {"production_reelle": "paid on actual output", "sans_prix_nul": "nothing in zero-price hours",
           "financier_reference_fixe": "financial, reference fixed in advance"},
}


def evaluer(regle, filiere: str = "eolien_terrestre", annee_service: int = 2030, annee: int | None = None,
            prix_exercice_: float | None = None) -> dict:
    """Note une règle sur les 30 années météo de l'étage 1 (gaz du TYNDP) d'une année : coût moyen pour l'État,
    dispersion, recette du producteur (marché + contrat) et la part du paiement versée aux heures à prix nul.
    La production de référence d'une règle « financière » est la moyenne des 30 années, heure par heure."""
    annee = annee or V("annee_formes")
    k = prix_exercice(filiere, annee_service) if prix_exercice_ is None else prix_exercice_
    ws = meteos(*NUAGE, annee)
    P = [serie(*NUAGE, annee, w) for w in ws]
    Q = [profil(filiere, annee, w) for w in ws]
    q_ref = np.mean(Q, axis=0)
    pay = np.array([regle(p, q, q_ref, k).sum() / 1000 for p, q in zip(P, Q)])
    rec = np.array([(p * q).sum() / 1000 for p, q in zip(P, Q)]) + pay
    nul = np.array([regle(p, q, q_ref, k)[p <= V("seuil_prix_nul")].sum() / 1000 for p, q in zip(P, Q)])
    return {"filiere": filiere, "annee_service": annee_service, "annee": annee, "prix_exercice": k,
            "annuite_contrat": annuite(couts(filiere, annee_service), V("taux_contrat")),
            "etat_moyen": float(pay.mean()), "etat_min": float(pay.min()), "etat_max": float(pay.max()),
            "producteur_moyen": float(rec.mean()), "producteur_min": float(rec.min()), "producteur_max": float(rec.max()),
            "producteur_ecart_type": float(rec.std()), "paye_aux_heures_nulles": float(nul.mean())}


# --------------------------------------------------------------------------- le témoin : une turbine de pointe

def temoin_pointe(jeu: str = "tyndp2026", scenario: str = "NT+", annee: int = 2030) -> list[dict]:
    """Ce que gagne une turbine de pointe (rente au-dessus de son coût variable, €/MW/an) face à son annuité (€/MW/an,
    sans OPEX, au taux du contrat et au taux de marché), et ses heures de rareté (prix ≥ ``seuil_rarete``)."""
    n = int(V("pointe_duree"))
    a4 = V("pointe_invest") * 1000 * crf(V("taux_contrat"), n)
    a8 = V("pointe_invest") * 1000 * crf(V("taux_marche"), n)
    out = []
    for w in meteos(jeu, scenario, annee):
        p = serie(jeu, scenario, annee, w)
        out.append({"jeu": jeu, "annee": annee, "meteo": w, "rente_mw": float(np.maximum(p - V("pointe_variable"), 0).sum()),
                    "heures_au_dessus": int((p > V("pointe_variable")).sum()),
                    "heures_rarete": int((p >= V("seuil_rarete")).sum()), "seuil_rarete": V("seuil_rarete"),
                    "annuite_mw": a4, "annuite_mw_marche": a8})
    return out


# --------------------------------------------------------------------------- le classeur pour qui ne code pas

def _col(i: int) -> str:
    """Lettre de colonne d'un tableur (0 → A, 26 → AA)."""
    s = ""
    while True:
        s, i = chr(65 + i % 26) + s, i // 26 - 1
        if i < 0:
            return s


def _xlsx(path: Path, feuilles: dict[str, list[list]], noms: dict[str, str] | None = None) -> None:
    """Un classeur .xlsx minimal (XML à la main : le venv du cours n'a pas d'écrivain xlsx). Une cellule est un
    nombre, un texte, ou une formule (texte commençant par « = », fonctions en anglais : SUMPRODUCT, NPV, IRR…).
    ``noms`` : cellules nommées (nom → référence), utilisables dans les formules. Aucune valeur de formule n'est
    écrite : le tableur recalcule tout à l'ouverture."""
    import zipfile
    from xml.sax.saxutils import escape

    def cellule(ref, v):
        if v is None or v == "":
            return ""
        if isinstance(v, (bool, np.bool_)):
            v = str(v)
        if isinstance(v, (int, float, np.floating, np.integer)):
            return f'<c r="{ref}"><v>{float(v):.10g}</v></c>' if np.isfinite(v) else ""
        v = str(v)
        if v.startswith("="):
            return f'<c r="{ref}"><f>{escape(v[1:])}</f></c>'
        return f'<c r="{ref}" t="inlineStr"><is><t xml:space="preserve">{escape(v)}</t></is></c>'

    titres = list(feuilles)

    class _Zip(zipfile.ZipFile):   # date fixe : le même contenu donne le même fichier
        def writestr(self, nom, data):
            super().writestr(zipfile.ZipInfo(nom, date_time=(2026, 1, 1, 0, 0, 0)), data, zipfile.ZIP_DEFLATED)

    definis = "".join(f'<definedName name="{n}">{escape(r)}</definedName>' for n, r in (noms or {}).items())
    with _Zip(path, "w") as z:
        z.writestr("[Content_Types].xml", '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
                   '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
                   '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
                   '<Default Extension="xml" ContentType="application/xml"/>'
                   '<Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>'
                   + "".join(f'<Override PartName="/xl/worksheets/sheet{i + 1}.xml" ContentType="application/'
                             f'vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>' for i in range(len(titres)))
                   + "</Types>")
        z.writestr("_rels/.rels", '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
                   '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
                   '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/'
                   'officeDocument" Target="xl/workbook.xml"/></Relationships>')
        z.writestr("xl/workbook.xml", '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
                   '<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" '
                   'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"><sheets>'
                   + "".join(f'<sheet name="{escape(n)}" sheetId="{i + 1}" r:id="rId{i + 1}"/>' for i, n in enumerate(titres))
                   + "</sheets>" + (f"<definedNames>{definis}</definedNames>" if definis else "")
                   + '<calcPr fullCalcOnLoad="1"/></workbook>')
        z.writestr("xl/_rels/workbook.xml.rels", '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
                   '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
                   + "".join(f'<Relationship Id="rId{i + 1}" Type="http://schemas.openxmlformats.org/officeDocument/'
                             f'2006/relationships/worksheet" Target="worksheets/sheet{i + 1}.xml"/>' for i in range(len(titres)))
                   + "</Relationships>")
        for i, n in enumerate(titres):
            lignes = "".join(f'<row r="{r + 1}">' + "".join(cellule(f"{_col(j)}{r + 1}", v) for j, v in enumerate(ligne))
                             + "</row>" for r, ligne in enumerate(feuilles[n]))
            z.writestr(f"xl/worksheets/sheet{i + 1}.xml", '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
                       '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><sheetData>'
                       + lignes + "</sheetData></worksheet>")


# Les cellules nommées de la feuille Paramètres : aucune formule du classeur n'écrit un taux ou une année en dur.
PARAMETRES_TABLEUR = (
    ("taux_contrat", "taux d'un parc sous contrat", "réel, avant impôt"),
    ("taux_marche", "taux d'un parc vendu au marché", "réel, avant impôt"),
    ("chantier", "durée de chantier", "an"),
    ("annee_couts", "année des coûts de RTE", "an"),
    ("horizon", "horizon des évolutions de coûts", "an"),
    ("annee_service", "année de mise en service", "an"),
)
_ID_PARAMETRE = {"chantier": "chantier", "annee_couts": "annee_couts", "horizon": "horizon_evolution",
                 "taux_contrat": "taux_contrat", "taux_marche": "taux_marche"}
ANNEES_CIBLES = (2030, 2035, 2040, 2050)   # les années cibles des jeux de prix (étage 1 : 2050 = 2040)


def export_tableur(path: Path | None = None, verdicts: list[dict] | None = None, annee_service: int = 2030) -> Path:
    """``tableur.xlsx`` pour qui ne code pas, en formules : paramètres (taux, années : cellules nommées), heures (prix
    et profils de la même année météo), coûts de RTE interpolés, coûts du cas D (lus dans
    ``D_electrolyseur/hypotheses.yaml``), contrat (prix d'exercice, paiement d'une année), trajectoire et TRI (une
    filière et un futur au choix), revenus des 30 années météo, et, si on les donne, les verdicts (coûts de RTE)."""
    from pommes_cases.meteo import meteo_sets
    from pommes_cases.prices import price_sets

    path = path or HERE / "tableur.xlsx"
    verdicts = verdicts or []
    taux = lambda nom: f"(1+{nom})^(0.5*chantier)*{nom}/(1-(1+{nom})^(-{{n}}))"  # noqa: E731  (facteur du CAPEX)
    tc, tm = taux("taux_contrat"), taux("taux_marche")

    # -- Paramètres
    params = [["paramètre", "valeur", "unité", "nom dans les formules", "hypothèse (hypotheses.yaml)"]]
    noms = {}
    for i, (nom, lib, unite) in enumerate(PARAMETRES_TABLEUR):
        val = annee_service if nom == "annee_service" else V(_ID_PARAMETRE[nom])
        params.append([lib, val, unite, nom, _ID_PARAMETRE.get(nom, "annees_service")])
        noms[nom] = f"'Paramètres'!$B${i + 2}"
    params += [[], ["Changez une valeur : toutes les feuilles se recalculent. Le TRI de la feuille « Trajectoire et TRI » "
                    "suppose un chantier d'un an (flux par semestre)."]]

    # -- Heures
    w30, w40 = _meteo.ws_poids(2030), _meteo.ws_poids(2040)
    m30, m40 = max(w30, key=w30.get), max(w40, key=w40.get)
    cols = [("2030", "TYNDP 2026 NT+", serie("tyndp2026", "NT+", 2030, m30)),
            ("2030", "étage 1, gaz du TYNDP", serie(*NUAGE, 2030, m30)),
            *[("2030", f"profil {NOMS['fr'][f]}", profil(f, 2030, m30)) for f in FILIERES],
            ("2040", "TYNDP 2026 NT+", serie("tyndp2026", "NT+", 2040, m40)),
            ("2040", "étage 1, gaz du TYNDP", serie(*NUAGE, 2040, m40)),
            *[("2040", f"profil {NOMS['fr'][f]}", profil(f, 2040, m40)) for f in FILIERES]]
    heures = [["heure"] + [f"{a} ({m30 if a == '2030' else m40}) — {t}" for a, t, _ in cols]]
    heures += [[h] + [round(float(c[2][h]), 3) for c in cols] for h in range(8760)]

    # -- Coûts de RTE
    couts_f = [["filière", "CAPEX matériel 2024 (€/kW)", "autres CAPEX (€/kW)", "évolution matériel 2024-2050",
                "OPEX 2024 (€/kW/an)", "évolution OPEX", "durée de vie (ans)", "année de mise en service",
                "CAPEX (€/kW)", "OPEX (€/kW/an)", "annuité au taux du contrat (€/kW/an)",
                "annuité au taux de marché (€/kW/an)", "économie de financement (€/kW/an)",
                "facteur de charge normatif de RTE", "coût complet au taux du contrat (€/MWh)",
                "coût complet au taux de marché (€/MWh)"]]
    for i, f in enumerate(FILIERES):
        r, k = i + 2, _CLE[f]
        couts_f.append([NOMS["fr"][f], V(f"{k}_materiel"), V(f"{k}_autres"), V(f"{k}_evol_materiel"), V(f"{k}_opex"),
                        V(f"{k}_evol_opex"), V("duree_vie"), "=annee_service",
                        f"=B{r}*(1+D{r}*(H{r}-annee_couts)/(horizon-annee_couts))+C{r}",
                        f"=E{r}*(1+F{r}*(H{r}-annee_couts)/(horizon-annee_couts))",
                        f"=I{r}*{tc.format(n=f'G{r}')}+J{r}", f"=I{r}*{tm.format(n=f'G{r}')}+J{r}", f"=L{r}-K{r}",
                        fc_normatif(f), f"=K{r}/(8.76*N{r})", f"=L{r}/(8.76*N{r})"])
    couts_f += [[], ["Coûts de RTE (avril 2026, € 2025, hors raccordement), annexe de l'actualisation des Futurs "
                     "énergétiques 2050, onglet « Coûts hors nucléaire » ; évolution en ligne droite de 2024 à 2050. "
                     "Facteurs de charge normatifs : onglet « Mix de production - 2050 », scénario M0."]]

    # -- Coûts du cas D, lus à la source
    cas_d = [["filière", "investissement (€/MW)", "hypothèse", "coût fixe (€/MW/an)", "hypothèse", "durée de vie (ans)",
              "hypothèse", "source (cas D)", "CAPEX (€/kW)", "OPEX (€/kW/an)", "annuité au taux du contrat (€/kW/an)",
              "annuité au taux de marché (€/kW/an)", "économie de financement (€/kW/an)"]]
    for i, f in enumerate(("pv", "eolien_terrestre")):
        r, k = i + 2, _CLE[f]
        cas_d.append([NOMS["fr"][f], HD.value(f"{k}_invest"), f"{k}_invest", HD.value(f"{k}_fixe"), f"{k}_fixe",
                      HD.value(f"{k}_duree"), f"{k}_duree", HD.get(f"{k}_invest")["source"], f"=B{r}/1000", f"=D{r}/1000",
                      f"=I{r}*{tc.format(n=f'F{r}')}+J{r}", f"=I{r}*{tm.format(n=f'F{r}')}+J{r}", f"=L{r}-K{r}"])
    cas_d += [[], ["Valeurs lues dans D_electrolyseur/hypotheses.yaml (TYNDP 2024 via pommes-tyndp) quand le classeur "
                   "est écrit ; le cas D n'a pas d'éolien en mer."]]

    # -- Contrat
    contrat = [["filière", "annuité au taux du contrat (feuille Coûts)", "production moyenne (MWh/kW/an)",
                "prix d'exercice (€/MWh)", "colonne des prix (Heures)", "colonne du profil (Heures)",
                "paiement de l'État cette année (€/kW/an)"]]
    for i, f in enumerate(FILIERES):
        r, cq = i + 2, _col(3 + i)   # profils 2030 : colonnes D, E, F de la feuille Heures
        contrat.append([NOMS["fr"][f], f"='Coûts'!K{r}", production_moyenne(f), f"=B{r}/C{r}",
                        "B (TYNDP 2026 NT+ 2030)", f"{cq} (profil 2030)",
                        f"=SUMPRODUCT(D{r}-'Heures'!B2:B8761,'Heures'!{cq}2:{cq}8761)/1000"])

    # -- Trajectoire et TRI : une filière, un futur au choix ; table des années cibles en dessous
    futs = list(FUTURS)
    ref = {(v["filiere"], v["annee_service"], v["futur"]): v for v in verdicts}
    T0, NT = 22, len(FILIERES) * len(futs)          # première ligne de la table, nombre de lignes
    L0, NV = T0 + NT + 1, 40                          # en-tête de la table de vie ; 40 lignes (durée ≤ 40 ans)
    tab = lambda c: f"${c}${T0}:${c}${T0 + NT - 1}"   # noqa: E731
    # point de départ de IRR (par semestre) : les flux nets ramenés au CAPEX, comme s'ils tombaient tous au milieu de
    # la vie ; sans lui, IRR ne converge pas pour un TRI très négatif
    depart = f"(MAX(SUM($E${L0 + 1}:$E${L0 + NV}),0.001*$B$6)/$B$6)^(1/($B$8+2))-1"
    traj = [["Trajectoire de revenus et TRI. Choisissez une filière (B2) et un futur (B3) ; l'année de mise en service "
             "se change dans Paramètres.", "", "", "année cible", *ANNEES_CIBLES],
            ["filière (1 solaire, 2 éolien terrestre, 3 éolien en mer)", 2, "", "revenu (€/kW/an)",
             *[f"=INDEX({tab(_col(3 + j))},$B$19)" for j in range(4)]],
            ["futur (1 à 7, colonne C de la table)", 1, "", "production (MWh/kW/an)",
             *[f"=INDEX({tab(_col(7 + j))},$B$19)" for j in range(4)]],
            ["filière choisie", f"=INDEX({tab('B')},$B$19)"],
            ["futur choisi", f"=INDEX({tab('C')},$B$19)"],
            ["CAPEX (€/kW)", "=INDEX('Coûts'!$I$2:$I$4,$B$2)"],
            ["OPEX (€/kW/an)", "=INDEX('Coûts'!$J$2:$J$4,$B$2)"],
            ["durée de vie (ans)", "=INDEX('Coûts'!$G$2:$G$4,$B$2)"],
            ["prix d'exercice (€/MWh)", "=INDEX('Contrat'!$D$2:$D$4,$B$2)"],
            ["annuité au taux du contrat (€/kW/an)", "=INDEX('Coûts'!$K$2:$K$4,$B$2)"],
            ["économie de financement (€/kW/an)", "=INDEX('Coûts'!$M$2:$M$4,$B$2)"],
            ["TRI sans contrat (flux par semestre, colonnes H et I)",
             f"=(1+IRR($I${L0 + 1}:$I${L0 + 2 * NV + 2},{depart}))^2-1"],
            ["TRI calculé par analyse.py (results.json)",
             f"=IF(annee_service=2030,INDEX({tab('L')},$B$19),IF(annee_service=2040,INDEX({tab('M')},$B$19),\"\"))"],
            ["revenu du marché lissé au taux du contrat (€/kW/an)",
             f"=taux_contrat/(1-(1+taux_contrat)^(-$B$8))*NPV(taux_contrat,$C${L0 + 1}:$C${L0 + NV})"],
            ["coût du contrat pour l'État, lissé (€/kW/an)",
             f"=taux_contrat/(1-(1+taux_contrat)^(-$B$8))*NPV(taux_contrat,$F${L0 + 1}:$F${L0 + NV})"],
            ["coût calculé par analyse.py (results.json)",
             f"=IF(annee_service=2030,INDEX({tab('N')},$B$19),IF(annee_service=2040,INDEX({tab('O')},$B$19),\"\"))"],
            ["camp", "=IF($B$15<$B$11,\"assurance\",\"subvention\")"],
            [],
            ["ligne choisie dans la table", f"=($B$2-1)*{len(futs)}+$B$3"],
            ["Revenus et productions des années cibles, pondérés sur les trois années météo du TYNDP 2026. Au-delà de la "
             "dernière année cible d'un futur, la valeur reste celle de cette année (étage 1 : 2050 = 2040)."],
            ["n°", "filière", "futur", *[f"revenu {a}" for a in ANNEES_CIBLES], *[f"production {a}" for a in ANNEES_CIBLES],
             "TRI (mise en service 2030)", "TRI (mise en service 2040)", "coût pour l'État (2030)", "coût pour l'État (2040)"]]
    assert len(traj) == T0 - 1
    for f in FILIERES:
        for j, fu in enumerate(futs):
            d = annuel(fu, f)
            vals = [d[a] if a in d else d[max(d)] for a in ANNEES_CIBLES]
            traj.append([j + 1, NOMS["fr"][f], NOMS_FUTURS["fr"][fu], *[x[0] for x in vals], *[x[1] for x in vals],
                         *[ref.get((f, y, fu), {}).get("tri") for y in (2030, 2040)],
                         *[ref.get((f, y, fu), {}).get("cout_etat") for y in (2030, 2040)]])
    traj += [[], ["année de vie", "année", "revenu du marché (€/kW/an)", "production (MWh/kW/an)",
                  "flux net : revenu − OPEX (€/kW/an)", "paiement de l'État : prix d'exercice × production − revenu",
                  "", "semestre (0 : milieu de l'année de chantier)", "flux du semestre (€/kW)"]]
    assert len(traj) == L0

    def interp(r: int, ligne: int) -> str:
        """Ligne droite entre années cibles (E1:H1), constante avant la première et après la dernière."""
        y, v = f"$B{r}", lambda c: f"${c}${ligne}"
        e, f_, g, h = (f"${c}$1" for c in "EFGH")
        return (f"IF({y}>={h},{v('H')},IF({y}>={g},{v('G')}+({v('H')}-{v('G')})*({y}-{g})/({h}-{g}),"
                f"IF({y}>={f_},{v('F')}+({v('G')}-{v('F')})*({y}-{f_})/({g}-{f_}),"
                f"IF({y}>={e},{v('E')}+({v('F')}-{v('E')})*({y}-{e})/({f_}-{e}),{v('E')}))))")
    for i in range(2 * NV + 2):
        r = L0 + 1 + i
        ligne = [i + 1, f"=annee_service+A{r}-1", f"=IF(A{r}<=$B$8,{interp(r, 2)},0)", f"=IF(A{r}<=$B$8,{interp(r, 3)},0)",
                 f"=IF(A{r}<=$B$8,C{r}-$B$7,0)", f"=IF(A{r}<=$B$8,$B$9*D{r}-C{r},0)"] if i < NV else ["", "", "", "", "", ""]
        ligne += ["", i, f"=IF(H{r}=0,-$B$6,IF(AND(MOD(H{r},2)=1,H{r}>=3),INDEX($E${L0 + 1}:$E${L0 + NV},(H{r}-1)/2),0))"]
        traj.append(ligne)

    # -- Années météo : la dispersion d'une année à l'autre
    am = [["Année 2040, étage 1 au gaz du TYNDP, 30 années météo. Prix d'exercice : feuille Contrat (mise en service de "
           "la feuille Paramètres ; 2030 donne les valeurs de results.json)."], []]
    for i, f in enumerate(FILIERES):
        rows = annees_meteo(f, annee_service)
        am.append([NOMS["fr"][f], "année météo", "prix moyen (€/MWh)", "production (MWh/kW)", "revenu du marché (€/kW)",
                   "prix d'exercice (€/MWh)", "paiement de l'État (€/kW)", "recette du producteur (€/kW)",
                   "annuité au taux du contrat (€/kW/an)"])
        r0 = len(am) + 1
        for x in rows:
            r = len(am) + 1
            am.append(["", x["meteo"], x["prix_moyen"], x["production_mwh_kw"], x["revenu_marche"],
                       f"='Contrat'!$D${i + 2}", f"=F{r}*D{r}-E{r}", f"=E{r}+G{r}", f"='Coûts'!$K${i + 2}"])
        r1 = len(am)
        for lib, fn in (("moyenne", "AVERAGE"), ("minimum", "MIN"), ("maximum", "MAX"), ("écart type", "STDEVP")):
            am.append(["", lib, "", "", f"={fn}(E{r0}:E{r1})", "", f"={fn}(G{r0}:G{r1})", f"={fn}(H{r0}:H{r1})"])
        am.append([])

    # -- Lisez-moi
    ps, ms = price_sets(), meteo_sets()
    lisez = [["Cas 1 — Le contrat qui fait construire le solaire et l'éolien vaut-il ce qu'il coûte ? Cas d'école, pas une prévision."],
             ["Paramètres : taux, durée de chantier, années ; des cellules nommées, utilisées par toutes les formules."],
             ["Heures : prix (€/MWh) et facteurs de charge (MW/MW) de la même année météo, une colonne par série."],
             ["Prix capté = SOMMEPROD(prix ; profil) / SOMME(profil). Revenu (€/kW/an) = SOMMEPROD(prix ; profil) / 1000."],
             ["Coûts : lignes de l'annexe de RTE (2026, € 2025), évolution en ligne droite de 2024 à 2050."],
             ["Coûts du cas D : le second axe (TYNDP 2024), lu dans D_electrolyseur/hypotheses.yaml."],
             ["Contrat : prix d'exercice = annuité au taux du contrat / production moyenne ; paiement de l'État = "
              "SOMMEPROD(prix d'exercice − prix ; profil) / 1000."],
             ["Trajectoire et TRI : revenus d'une filière sous un futur, année par année, TRI et coût du contrat lissé."],
             ["Années météo : revenu, paiement de l'État et recette du producteur sur 30 années météo (dispersion)."],
             ["Verdicts : les résultats de results.json (coûts de RTE, mise en service 2030 et 2040, sept futurs)."],
             [],
             ["Sources et licences"],
             *[[f"Prix : {ps[j].meta.get('attribution')}" + ("" if "CC BY" in ps[j].meta.get("attribution", "")
                                                              else f" ({ps[j].meta.get('licence')})")]
               for j in ("tyndp2026", "etage1_tyndp2026")],
             [f"Profils : {ms['pecd2026'].meta.get('attribution')}"],
             ["Coûts : RTE (avril 2026), actualisation des Futurs énergétiques 2050, consultation publique, annexes ; "
              "AIE-AEN (2020), Projected Costs of Generating Electricity (durée de vie, chantier)."]]
    feuilles = {"Lisez-moi": lisez, "Paramètres": params, "Heures": heures, "Coûts": couts_f, "Coûts du cas D": cas_d,
                "Contrat": contrat, "Trajectoire et TRI": traj, "Années météo": am}
    if verdicts:
        ch = ["filiere", "annee_service", "futur", "couts", "capex", "annuite_contrat", "economie_financement",
              "prix_exercice", "cout_etat", "cout_etat_production_moyenne", "effet_volume", "marge", "marge_revenu",
              "taux_equilibre", "camp", "camp_production_moyenne", "cout_etat_fc_rte", "tri"]
        feuilles["Verdicts"] = [ch] + [[v[c] for c in ch] for v in verdicts]
    _xlsx(path, feuilles, noms)
    return path


if __name__ == "__main__":
    pd.set_option("display.width", 200)
    rows = [verdict(f, 2030, fu) for f in FILIERES for fu in FUTURS]
    print(pd.DataFrame(rows)[["filiere", "futur", "capex", "annuite_contrat", "economie_financement", "prix_exercice",
                               "cout_etat", "camp", "tri"]].round(2).to_string(index=False))
