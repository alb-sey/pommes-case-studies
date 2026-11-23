"""Cas 1 — Le contrat qui fait construire le solaire et l'éolien vaut-il ce qu'il coûte ?

Pas d'optimisation : des sommes heure par heure sur les prix du dépôt (``data/prix``) et les profils de production de
la même année météo (``data/meteo``). Quatre méthodes, dans l'ordre du notebook :

1. **la valeur captée** : prix capté, facteur de valeur, revenu par kW (:func:`valeur`, :func:`meteo_croisee`) ;
2. **le coût de l'année de mise en service** : coûts de RTE 2026 interpolés, ou ceux du cas D (:func:`couts`) ;
3. **le taux de rentabilité** sur une trajectoire de revenus 2030 → 2050 (:func:`annuel`, :func:`tri`) ;
4. **le contrat pour différence** : prix d'exercice, coût pour l'État face à l'économie de financement
   (:func:`verdict`), dispersion d'une année météo à l'autre (:func:`annees_meteo`) et formes de contrat
   (:data:`REGLES`, :func:`evaluer`).

Toutes les valeurs viennent de ``hypotheses.yaml``. ``python 01_contrat/analyse.py`` imprime les verdicts de 2030.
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

FILIERES = ("pv", "eolien_terrestre", "eolien_mer")
NOMS = {"fr": {"pv": "solaire au sol", "eolien_terrestre": "éolien terrestre", "eolien_mer": "éolien en mer"},
        "en": {"pv": "ground-mounted solar", "eolien_terrestre": "onshore wind", "eolien_mer": "offshore wind"}}
_CLE = {"pv": "pv", "eolien_terrestre": "eol", "eolien_mer": "mer"}  # préfixe des hypothèses de coût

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
        return Couts(V(f"d_{k}_capex"), V(f"d_{k}_opex"), int(V(f"d_{k}_duree")))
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
    return annuite(c, r) / production_mwh_kw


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


def verdict(filiere: str, annee_service: int, futur: str, source: str = "rte") -> dict:
    """Le verdict d'un parc sous un futur : coût moyen du contrat pour l'État face à l'économie de financement, et
    taux de rentabilité sans contrat. Montants en €/kW/an, lissés sur la durée de vie au taux du contrat."""
    c = couts(filiere, annee_service, source)
    rc, rm = V("taux_contrat"), V("taux_marche")
    d = annuel(futur, filiere)
    rev, prod, prod0 = (trajectoire(d, annee_service, c.duree, i) for i in range(3))
    a_c, a_m = annuite(c, rc), annuite(c, rm)
    k = prix_exercice(filiere, annee_service, source)
    cout_etat = lisse(k * prod - rev, rc, c.duree)
    s = V("sensibilite_revenu")
    return {"filiere": filiere, "annee_service": annee_service, "futur": futur, "couts": source,
            "capex": c.capex, "opex": c.opex, "duree": c.duree,
            "annuite_contrat": a_c, "annuite_marche": a_m, "economie_financement": a_m - a_c,
            "prix_exercice": k, "revenu_lisse": lisse(rev, rc, c.duree),
            "cout_etat": cout_etat, "camp": "assurance" if cout_etat < a_m - a_c else "subvention",
            "cout_etat_sans_prix_nul": lisse(k * (prod - prod0) - rev, rc, c.duree),
            "part_prix_nul": lisse(prod0, rc, c.duree) / lisse(prod, rc, c.duree),
            "tri": tri(c, rev), "tri_moins": tri(c, rev * (1 - s)), "tri_plus": tri(c, rev * (1 + s))}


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
                    "prix_moyen": float(p.mean()), "revenu_marche": float((p * q).sum() / 1000), "paiement_etat": pay,
                    "recette_producteur": float(k * q.sum() / 1000), "annuite_contrat": a_c})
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
    """Ce que gagne une turbine de pointe (rente au-dessus de son coût variable) face à son annuité : le revenu
    manquant d'un parc imposé, sans heures de rareté."""
    a = V("pointe_invest") * 1000 * crf(V("taux_contrat"), int(V("pointe_duree")))
    out = []
    for w in meteos(jeu, scenario, annee):
        p = serie(jeu, scenario, annee, w)
        out.append({"jeu": jeu, "annee": annee, "meteo": w, "rente_mw": float(np.maximum(p - V("pointe_variable"), 0).sum()),
                    "heures_au_dessus": int((p > V("pointe_variable")).sum()), "heures_1000": int((p >= 1000).sum()),
                    "annuite_mw": a})
    return out


# --------------------------------------------------------------------------- le classeur pour qui ne code pas

def _xlsx(path: Path, feuilles: dict[str, list[list]]) -> None:
    """Un classeur .xlsx minimal (XML à la main : le venv du cours n'a pas d'écrivain xlsx). Une cellule est un
    nombre, un texte, ou une formule (texte commençant par « = », écrite en anglais : SUMPRODUCT…)."""
    import zipfile
    from xml.sax.saxutils import escape

    def col(i):
        s = ""
        while True:
            s, i = chr(65 + i % 26) + s, i // 26 - 1
            if i < 0:
                return s

    def cellule(ref, v):
        if v is None or v == "":
            return ""
        if isinstance(v, (int, float, np.floating, np.integer)):
            return f'<c r="{ref}"><v>{float(v):.6g}</v></c>'
        v = str(v)
        if v.startswith("="):
            return f'<c r="{ref}"><f>{escape(v[1:])}</f></c>'
        return f'<c r="{ref}" t="inlineStr"><is><t xml:space="preserve">{escape(v)}</t></is></c>'

    noms = list(feuilles)

    class _Zip(zipfile.ZipFile):   # date fixe : le même contenu donne le même fichier
        def writestr(self, nom, data):
            super().writestr(zipfile.ZipInfo(nom, date_time=(2026, 1, 1, 0, 0, 0)), data, zipfile.ZIP_DEFLATED)

    with _Zip(path, "w") as z:
        z.writestr("[Content_Types].xml", '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
                   '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
                   '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
                   '<Default Extension="xml" ContentType="application/xml"/>'
                   '<Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>'
                   + "".join(f'<Override PartName="/xl/worksheets/sheet{i + 1}.xml" ContentType="application/'
                             f'vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>' for i in range(len(noms)))
                   + "</Types>")
        z.writestr("_rels/.rels", '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
                   '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
                   '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/'
                   'officeDocument" Target="xl/workbook.xml"/></Relationships>')
        z.writestr("xl/workbook.xml", '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
                   '<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" '
                   'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"><sheets>'
                   + "".join(f'<sheet name="{escape(n)}" sheetId="{i + 1}" r:id="rId{i + 1}"/>' for i, n in enumerate(noms))
                   + '</sheets><calcPr fullCalcOnLoad="1"/></workbook>')
        z.writestr("xl/_rels/workbook.xml.rels", '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
                   '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
                   + "".join(f'<Relationship Id="rId{i + 1}" Type="http://schemas.openxmlformats.org/officeDocument/'
                             f'2006/relationships/worksheet" Target="worksheets/sheet{i + 1}.xml"/>' for i in range(len(noms)))
                   + "</Relationships>")
        for i, n in enumerate(noms):
            lignes = "".join(f'<row r="{r + 1}">' + "".join(cellule(f"{col(j)}{r + 1}", v) for j, v in enumerate(ligne))
                             + "</row>" for r, ligne in enumerate(feuilles[n]))
            z.writestr(f"xl/worksheets/sheet{i + 1}.xml", '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
                       '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><sheetData>'
                       + lignes + "</sheetData></worksheet>")


def export_tableur(path: Path | None = None, verdicts: list[dict] | None = None) -> Path:
    """``tableur.xlsx`` : les heures (prix et profils de la même année météo, 2030 et 2040), la feuille des coûts
    (lignes de RTE, interpolation à l'année de mise en service), la feuille du contrat (prix d'exercice, paiement
    d'une année, en formules) et, si on les donne, les verdicts de ``results.json``."""
    path = path or HERE / "tableur.xlsx"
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
    lisez = [["Cas 1 — Le contrat qui fait construire le solaire et l'éolien vaut-il ce qu'il coûte ? Cas d'école, pas une prévision."],
             ["Feuille Heures : prix (€/MWh) et facteurs de charge (MW/MW) de la même année météo, une colonne par série."],
             ["Prix capté = SOMMEPROD(prix ; profil) / SOMME(profil). Revenu (€/kW/an) = SOMMEPROD(prix ; profil) / 1000."],
             ["Feuille Coûts : lignes de l'annexe de RTE (2026, € 2025), évolution en ligne droite de 2024 à 2050 ; changez l'année de mise en service."],
             ["Feuille Contrat : prix d'exercice = annuité à 4 % / production moyenne ; paiement de l'État = SOMMEPROD(prix d'exercice − prix ; profil) / 1000."],
             ["Feuille Verdicts : les résultats de results.json (coûts RTE, mise en service 2030 et 2040, sept futurs)."],
             ["Prix : ENTSO-E & ENTSOG, TYNDP 2026 Scenarios (CC BY 4.0) ; R. Girard, POMMES sur le TYNDP 2026 (CC BY 4.0). Profils : PECD 2026 (CC BY 4.0)."]]
    couts_f = [["filière", "CAPEX matériel 2024 (€/kW)", "autres CAPEX (€/kW)", "évolution matériel 2024-2050",
                "OPEX 2024 (€/kW/an)", "évolution OPEX", "durée de vie (ans)", "année de mise en service",
                "CAPEX (€/kW)", "OPEX (€/kW/an)", "annuité 4 % (€/kW/an)", "annuité 8 % (€/kW/an)", "économie de financement"]]
    for i, f in enumerate(FILIERES):
        r, k = i + 2, _CLE[f]
        couts_f.append([NOMS["fr"][f], V(f"{k}_materiel"), V(f"{k}_autres"), V(f"{k}_evol_materiel"), V(f"{k}_opex"),
                        V(f"{k}_evol_opex"), V("duree_vie"), 2030,
                        f"=B{r}*(1+D{r}*(H{r}-2024)/26)+C{r}", f"=E{r}*(1+F{r}*(H{r}-2024)/26)",
                        f"=I{r}*1.04^0.5*0.04/(1-1.04^-G{r})+J{r}", f"=I{r}*1.08^0.5*0.08/(1-1.08^-G{r})+J{r}",
                        f"=L{r}-K{r}"])
    contrat = [["filière", "annuité 4 % (feuille Coûts)", "production moyenne (MWh/kW/an)", "prix d'exercice (€/MWh)",
                "colonne des prix (Heures)", "colonne du profil (Heures)", "paiement de l'État cette année (€/kW/an)"]]
    lettres = {f: (j + 4, j + 9) for j, f in enumerate(FILIERES)}  # colonnes des profils 2030 et 2040 (D…, I…)
    for i, f in enumerate(FILIERES):
        r = i + 2
        cq = chr(64 + lettres[f][0])   # profil 2030 de la filière
        contrat.append([NOMS["fr"][f], f"='Coûts'!K{r}", round(production_moyenne(f), 4), f"=B{r}/C{r}",
                        "B (TYNDP 2026 NT+ 2030)", f"{cq} (profil 2030)",
                        f"=SUMPRODUCT(D{r}-'Heures'!B2:B8761,'Heures'!{cq}2:{cq}8761)/1000"])
    feuilles = {"Lisez-moi": lisez, "Heures": heures, "Coûts": couts_f, "Contrat": contrat}
    if verdicts:
        ch = ["filiere", "annee_service", "futur", "couts", "capex", "annuite_contrat", "economie_financement",
              "prix_exercice", "cout_etat", "camp", "tri"]
        feuilles["Verdicts"] = [ch] + [[v[c] if not isinstance(v[c], float) or np.isfinite(v[c]) else "" for c in ch]
                                       for v in verdicts]
    _xlsx(path, feuilles)
    return path


if __name__ == "__main__":
    pd.set_option("display.width", 200)
    rows = [verdict(f, 2030, fu) for f in FILIERES for fu in FUTURS]
    print(pd.DataFrame(rows)[["filiere", "futur", "capex", "annuite_contrat", "economie_financement", "prix_exercice",
                               "cout_etat", "camp", "tri"]].round(2).to_string(index=False))
