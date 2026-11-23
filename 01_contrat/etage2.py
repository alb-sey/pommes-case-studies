"""Le second étage du cas 1, pour les groupes rapides : et si les parcs que le contrat fait construire faisaient
baisser le prix ?

On ajoute 10, 20 puis 40 GW de solaire, d'éolien terrestre ou d'éolien en mer en France dans le modèle à plusieurs pays
du cas F (sept zones modélisées, parc du TYNDP 2026 NT+, 2035, année météo WS037, celle de plus grand poids), on
résout avec HiGHS et on relit le prix français : prix capté, facteur de valeur et paiement du contrat d'un parc mis en
service en 2035 (prix d'exercice de ``analyse.prix_exercice``). Le cœur du cas suppose ces prix fixes.

Aucun fichier du cas F n'est modifié : ``F_interconnexion/model.py`` fournit ses hypothèses, la brique
``pommes_cases.europe`` prend les capacités ajoutées (argument ``capacites``). Une résolution : 45 s à 2 min, 3,2 millions
de variables, ≈ 5 Go de mémoire d'après le README du cas F (jusqu'à 11 Go relevés pendant la conception) ; les
résolutions passent **une par une**. Le résultat s'ajoute à ``etage2.json``
(les points déjà calculés sont gardés) :

    python 01_contrat/etage2.py                                   # solaire et éolien terrestre, +0, +10, +20, +40 GW
    python 01_contrat/etage2.py --filieres eolien_mer --ajouts 10 20 40

Ne pas faire ce calcul avec la brique France seule (``pommes_cases.systeme_fr``) : son prix recopie celui des voisins,
le parc ajouté n'y ferait presque rien bouger.
"""

from __future__ import annotations

import argparse
import gc
import hashlib
import importlib.util
import logging
import sys
import time
from importlib.metadata import version
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(REPO))
logging.disable(logging.WARNING)
import analyse as A  # noqa: E402
from pommes_cases import europe as E  # noqa: E402
from pommes_cases.meteo import load_meteo  # noqa: E402
from pommes_cases.prices import load_prices  # noqa: E402
from pommes_cases.results import read_results, write_results  # noqa: E402
from pommes_cases.solve import solve_with_extra_constraints  # noqa: E402

ANNEE, WS = 2035, "WS037"
CLES = {"pv": "capacite_pv", "eolien_terrestre": "capacite_eolien_terrestre", "eolien_mer": "capacite_eolien_mer"}
SORTIE = HERE / "etage2.json"


def _cas_f():
    spec = importlib.util.spec_from_file_location("model_F", REPO / "F_interconnexion" / "model.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)
    return mod


F = _cas_f()


def lire(p, filiere: str) -> dict:
    q = load_meteo("FR", ANNEE, WS)[filiere].to_numpy()
    k = A.prix_exercice(filiere, ANNEE)
    v = A.valeur(p, q)
    return {"prix_moyen": v["prix_moyen"], "prix_capte": v["prix_capte"], "facteur_valeur": v["facteur_valeur"],
            "revenu_kw": v["revenu_kw"], "paiement_kw": float(((k - p) * q).sum() / 1000), "prix_exercice": k,
            "heures_sous_5": v["heures_sous_5"]}


def resoudre(filiere: str | None, ajout_gw: float) -> tuple[dict, dict]:
    """Une résolution du multi-nœuds du cas F avec ``ajout_gw`` de ``filiere`` en plus en France (aucun ajout si
    ``filiere`` est None). Renvoie les prix lus et la trace de la résolution."""
    base = E.parc(ANNEE, "FR")
    cap = {"FR": {CLES[filiere]: base[CLES[filiere]] + 1000 * ajout_gw}} if filiere else None
    t0 = time.perf_counter()
    m = E.modele(f"cas1_{filiere or 'base'}_{ajout_gw:g}", ANNEE, [WS], statuts=F.statuts("europe"),
                 ntc=F.ntc(None, 0.0, ANNEE), valeur_h2=F.V("valeur_h2"), defaillance=F.V("defaillance"),
                 rendement_step=F.V("rendement_step"), rendement_batterie=F.V("rendement_batterie"),
                 hurdle=F.V("hurdle"), prix_gaz=F.V("prix_gaz"), prix_co2=F.V("prix_co2"), capacites=cap)
    lp = solve_with_extra_constraints(m, E.hooks(m))
    pr = E.prix_zones(m, lp)
    y = list(m.meta["ws"])[0]
    prix = {z: pr[z][y] for z in ("FR", "DE", "ES")}
    trace = {"id": f"{filiere or 'base'}_+{ajout_gw:g}", **{k: round(v, 2) for k, v in m.solve_times.items()},
             "variables": int(lp.nvars), "contraintes": int(lp.ncons), "total_s": round(time.perf_counter() - t0, 1)}
    del lp, m
    gc.collect()
    return prix, trace


def main(filieres: list[str], ajouts: list[float]) -> None:
    doc = read_results(SORTIE) if SORTIE.exists() else {"tables": {"etage2": [], "base": []}, "resolutions": []}
    lignes, base_rows, traces = doc["tables"]["etage2"], doc["tables"].get("base", []), doc["resolutions"]
    fait = {(r["filiere"], r["ajout_gw"]) for r in lignes}
    if 0.0 in ajouts or 0 in ajouts:
        ajouts = [a for a in ajouts if a != 0]
        if not base_rows:
            prix, trace = resoudre(None, 0.0)
            traces.append(trace)
            pub = load_prices("tyndp2026", "NT+", "FR", ANNEE, WS)["import_price"].to_numpy()
            for f in CLES:
                base_rows.append({"filiere": f, "prix": "multi-nœuds, +0 GW", "prix_moyen_DE": float(prix["DE"].mean()),
                                  "prix_moyen_ES": float(prix["ES"].mean()), **lire(prix["FR"], f)})
                base_rows.append({"filiere": f, "prix": "publié, TYNDP 2026 NT+", **lire(pub, f)})
            print("base", trace, flush=True)
    for f in filieres:
        for a in ajouts:
            if (f, float(a)) in fait:
                continue
            prix, trace = resoudre(f, float(a))
            traces.append(trace)
            lignes.append({"filiere": f, "ajout_gw": float(a), "prix_moyen_DE": float(prix["DE"].mean()),
                           "prix_moyen_ES": float(prix["ES"].mean()), **lire(prix["FR"], f)})
            print(f, a, trace, flush=True)
            _ecrire(lignes, base_rows, traces)  # après chaque résolution : rien n'est perdu si on arrête
    _ecrire(lignes, base_rows, traces)


def _ecrire(lignes, base_rows, traces) -> None:
    for r in base_rows:   # le point +0 GW, une ligne par filière, pour lire les écarts
        if r["prix"].startswith("multi") and not any(x["filiere"] == r["filiere"] and x["ajout_gw"] == 0 for x in lignes):
            lignes.append({"filiere": r["filiere"], "ajout_gw": 0.0, **{k: v for k, v in r.items() if k not in ("filiere", "prix")}})
    lignes.sort(key=lambda r: (r["filiere"], r["ajout_gw"]))
    write_results(SORTIE, {"etage2": lignes, "base": base_rows}, traces, solveur="HiGHS", annee=ANNEE, ws=WS,
                  modele="F_interconnexion, configuration « europe » (sept zones modélisées), parc du TYNDP 2026 NT+",
                  versions={p: version(p) for p in ("pommes", "pommes_craft", "linopy", "highspy")},
                  empreintes={f: hashlib.sha256((REPO / f).read_bytes()).hexdigest()[:12]
                              for f in ("01_contrat/etage2.py", "01_contrat/analyse.py", "F_interconnexion/model.py",
                                        "F_interconnexion/hypotheses.yaml", "pommes_cases/europe.py")})


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--filieres", nargs="+", default=["pv", "eolien_terrestre"], choices=list(CLES))
    ap.add_argument("--ajouts", nargs="+", type=float, default=[0, 10, 20, 40])
    a = ap.parse_args()
    main(a.filieres, a.ajouts)
