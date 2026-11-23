"""La grille du cas 1 : tous les nombres du notebook et du README, dans ``results.json`` (et ``results.csv``, la table
des verdicts pour qui travaille au tableur), plus le classeur ``tableur.xlsx``.

Aucune résolution : des sommes heure par heure (≈ 10 s, 2 Go de mémoire au plus).

    python 01_contrat/grid.py

Pour que ``results.json`` dise d'où il vient, le lancer sur un arbre commité : le commit est noté, suffixé de
« + modifs » si ``01_contrat/`` a des changements non commités, et l'empreinte de ``analyse.py``, ``grid.py`` et
``hypotheses.yaml`` (et celle des coûts du cas D) est rangée à côté.
"""

from __future__ import annotations

import hashlib
import sys
import time
from importlib.metadata import version
from pathlib import Path

import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent))
import analyse as A  # noqa: E402
from pommes_cases import europe as E  # noqa: E402
from pommes_cases.meteo import ws_poids  # noqa: E402
from pommes_cases.page import git_commit  # noqa: E402
from pommes_cases.prices import price_sets  # noqa: E402
from pommes_cases.results import write_results  # noqa: E402

JEUX = ("tyndp2026", "etage1_tyndp2026", "tyndp2024", "fos_sur_mer")
# Les fichiers dont dépend results.json (chemins depuis la racine du dépôt) : leur empreinte est rangée dans le fichier.
EMPREINTES = ("01_contrat/analyse.py", "01_contrat/grid.py", "01_contrat/hypotheses.yaml", "D_electrolyseur/hypotheses.yaml")


def table_valeur() -> list[dict]:
    """Prix capté et facteur de valeur sous le TYNDP 2026 NT+, par année cible, année météo et filière ; la ligne
    « pondéré » est le ratio des moyennes pondérées (production et revenus pondérés)."""
    rows = []
    for a in (2030, 2035, 2040, 2050):
        w = ws_poids(a)
        for f in A.FILIERES:
            num = den = pm = 0.0
            for m, x in w.items():
                p, q = A.serie("tyndp2026", "NT+", a, m), A.profil(f, a, m)
                rows.append({"annee": a, "meteo": m, "poids": x, "filiere": f, **A.valeur(p, q)})
                num, den, pm = num + x * (p * q).sum(), den + x * q.sum(), pm + x * p.mean()
            rows.append({"annee": a, "meteo": "pondéré", "poids": 1.0, "filiere": f, "prix_moyen": pm,
                         "prix_capte": num / den, "facteur_valeur": num / den / pm, "revenu_kw": num / 1000})
    return rows


def table_piege() -> list[dict]:
    """Facteur de valeur sous les jeux sans profil de même météo (TYNDP 2024, fos-sur-mer), avec le profil de l'année
    météo par défaut du TYNDP 2026 : ce que donne le croisement de deux météos différentes."""
    rows = []
    for jeu, sc, met in (("tyndp2024", "NT", "CY2009"), ("fos_sur_mer", "reference", "inconnue")):
        for a in (2030, 2040):
            m = max(ws_poids(a), key=ws_poids(a).get)
            for f in A.FILIERES:
                rows.append({"jeu": jeu, "annee": a, "meteo_prix": met, "meteo_profil": m, "filiere": f,
                             **A.valeur(A.serie(jeu, sc, a, met), A.profil(f, a, m))})
    return rows


def table_capacites() -> list[dict]:
    cles = ("capacite_pv", "capacite_pv_toiture", "capacite_eolien_terrestre", "capacite_eolien_mer", "capacite_nucleaire")
    rows = []
    for a in (2030, 2035, 2040):
        p = E.parc(a, "FR")
        h = [int((A.serie("tyndp2026", "NT+", a, m) < A.V("seuil_prix_bas")).sum()) for m in ws_poids(a)]
        rows.append({"annee": a, **{k: p.get(k) for k in cles}, "heures_sous_5_min": min(h), "heures_sous_5_max": max(h)})
    return rows


def main() -> None:
    commit = git_commit(HERE)   # avant toute écriture : l'état de l'arbre au lancement
    t0 = time.perf_counter()
    verdicts = [A.verdict(f, y, fu, src) for f in A.FILIERES for y in A.V("annees_service") for fu in A.FUTURS
                for src in A.SOURCES if not (src == "cas_d" and f == "eolien_mer")]
    rte = [v for v in verdicts if v["couts"] == "rte"]
    tables = {
        "verdicts": verdicts,
        "robustesse": [A.robustesse(rte)],
        "valeur_tyndp2026": table_valeur(),
        "meteo_croisee": [A.meteo_croisee(a, f) for a in (2030, 2040) for f in A.FILIERES],
        "piege_meteo": table_piege(),
        "annees_meteo": [r for f in A.FILIERES for r in A.annees_meteo(f)],
        "formes_contrat": [{"regle": k, **A.evaluer(r, f)} for f in A.FILIERES for k, r in A.REGLES.items()],
        "temoin_pointe": A.temoin_pointe(),
        "capacites": table_capacites(),
        "production_moyenne": [{"filiere": f, "mwh_kw": A.production_moyenne(f)} for f in A.FILIERES],
        "hypotheses": A.H.table(),
    }
    t = time.perf_counter() - t0
    ps = price_sets()
    write_results(HERE / "results.json", tables, [], commit=commit, calcul_s=round(t, 1),
                  futurs={k: {"jeu": v[0], "scenario": v[1], "annees": list(v[2]), "fr": A.NOMS_FUTURS["fr"][k],
                              "en": A.NOMS_FUTURS["en"][k]} for k, v in A.FUTURS.items()},
                  jeux_prix={j: {"titre": ps[j].meta.get("titre"), "licence": ps[j].meta.get("licence"),
                                 "attribution": ps[j].meta.get("attribution"), "sha256": ps[j].sha256[:12]} for j in JEUX},
                  versions={p: version(p) for p in ("numpy", "pandas", "scipy")},
                  empreintes={f: hashlib.sha256((HERE.parent / f).read_bytes()).hexdigest()[:12] for f in EMPREINTES})
    pd.DataFrame(verdicts).to_csv(HERE / "results.csv", index=False, float_format="%.4g")
    A.export_tableur(HERE / "tableur.xlsx", rte)
    print(f"results.json, results.csv, tableur.xlsx : {len(verdicts)} verdicts en {t:.1f} s")


if __name__ == "__main__":
    main()
