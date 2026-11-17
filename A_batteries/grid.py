"""Cas A — la grille : toutes les résolutions dont la page et le notebook ont besoin → ``results.json``.

Deux familles, 30 résolutions au plus :

1. **Le verdict sous tous les jeux de prix** (preneur de prix, 1 GW, batteries de 1, 2 et 4 h dans la même
   résolution : preneuses de prix, elles ne se gênent pas). Toutes les séries françaises de 2030 et 2040 des
   quatre jeux publiés, et, pour chaque série qui a des heures au plafond, la même série « sans les heures au
   plafond » (ramenées au plus haut prix hors plafond). Les séries sont empilées par paquets dans une même
   résolution (une année d'exploitation pommes par série).
2. **Le n-ième GW** : la série centrale 2030 de chaque jeu, batterie de 2 h, marché de profondeur finie, pour
   plusieurs valeurs de ``σ`` (baisse du prix quand toute la flotte décharge à pleine puissance). Le revenu
   par kW ne dépend que de ``σ = s × taille`` : une courbe en σ donne toutes les tailles et toutes les pentes.

    python A_batteries/grid.py            # ≈ 15 à 25 min sur un portable récent (HiGHS)
    python A_batteries/grid.py --rapide   # séries centrales seulement, ≈ 1 min : pour vérifier une installation
"""

from __future__ import annotations

import argparse
import hashlib
import logging
import sys
import time

import numpy as np
import pandas as pd

import model as M
from pommes_cases import prices
from pommes_cases.price_stats import SCARCITY
from pommes_cases.results import write_results

JEUX = ["tyndp2024", "tyndp2026", "etage1_tyndp2026", "fos_sur_mer"]
ANNEES = (2030, 2040)
DUREES = (1, 2, 4)
SIGMAS = (5.0, 15.0, 30.0, 60.0)  # €/MWh ; σ = 0 vient de la première famille ; 60 = 30 GW à s calibrée (1,8)
ANNEE_NIEME = 2030
DUREE_NIEME = 2
PAQUETS = 14  # résolutions de la première famille ; la seconde en prend len(JEUX) × len(SIGMAS)


def central(jeu: str, annee: int) -> M.Serie | None:
    c = prices.CENTRAL[jeu]
    c = c.get(annee) if isinstance(c, dict) else c
    if c is None:
        return None
    sc, meteo = c
    meteo = meteo or prices.price_sets()[jeu].default_meteo(annee)
    if meteo is None:  # jeu à une seule année météo (fos-sur-mer : « inconnue ») : la lire dans le jeu
        df = prices.read_set(jeu)
        meteo = df[(df.scenario == sc) & (df.zone == "FR") & (df.annee == annee)].meteo.iloc[0]
    return M.Serie(jeu, sc, annee, meteo)


def toutes_les_series(rapide: bool = False) -> list[M.Serie]:
    """Les séries françaises des années ``ANNEES`` de chaque jeu (``rapide`` : la série centrale seulement)."""
    out = []
    for jeu in JEUX:
        df = prices.read_set(jeu)
        for annee in ANNEES:
            if rapide:
                c = central(jeu, annee)
                out += [c] if c else []
                continue
            sel = df[(df.zone == "FR") & (df.annee == annee)][["scenario", "meteo"]].drop_duplicates()
            out += [M.Serie(jeu, sc, annee, m) for sc, m in sorted(sel.itertuples(index=False))]
    return out


def famille_verdict(series: list[M.Serie], n_paquets: int) -> tuple[pd.DataFrame, list[dict]]:
    """Revenu preneur de prix de chaque série (et de sa version sans plafond), par paquets de résolutions."""
    taches = []  # (étiquette, série, sans_plafond, prix)
    for s in series:
        p = s.prix()
        taches.append((s.label, s, False, p))
        if (p >= SCARCITY).any():
            taches.append((s.label + "|sans_plafond", s, True, M.sans_plafond(p)))
    paquets = np.array_split(np.arange(len(taches)), min(n_paquets, len(taches)))
    rows, solves = [], []
    for i, idx in enumerate(paquets, start=1):
        lot = [taches[k] for k in idx]
        t0 = time.perf_counter()
        df, t = M.arbitrage({lab: p for lab, _, _, p in lot}, durees=DUREES)
        info = {lab: (s, sp, p) for lab, s, sp, p in lot}
        for r in df.to_dict("records"):
            s, sp, p = info[r["serie"]]
            c = central(s.jeu, s.annee)
            rows.append({"jeu": s.jeu, "scenario": s.scenario, "annee": s.annee, "meteo": s.meteo, "sans_plafond": sp,
                         "central": c is not None and (c.scenario, c.meteo) == (s.scenario, s.meteo),
                         "prix_moyen": float(p.mean()), **{k: r[k] for k in ("duree_h", "revenu", "revenu_heures_plafond",
                                                                              "cycles", "h_plafond")}})
        solves.append({"id": f"verdict_{i:02d}", "series": len(lot), **t})
        print(f"verdict {i}/{len(paquets)} : {len(lot)} séries, {t['resolution_s']:.0f} s "
              f"({time.perf_counter() - t0:.0f} s en tout)", flush=True)
    return pd.DataFrame(rows), solves


def famille_nieme(sigmas=SIGMAS) -> tuple[pd.DataFrame, list[dict]]:
    """Revenu par kW d'une flotte de 2 h en fonction de σ, sur la série centrale 2030 de chaque jeu."""
    rows, solves = [], []
    for jeu in JEUX:
        s = central(jeu, ANNEE_NIEME)
        p = s.prix()
        for sigma in sigmas:
            # La taille n'importe pas (seul σ compte) : 10 GW, pente σ / 10 €/MWh par GW.
            df, t = M.arbitrage({s.label: p}, durees=(DUREE_NIEME,), puissance_gw=10.0, sigma=sigma)
            r = df.iloc[0]
            rows.append({"jeu": jeu, "scenario": s.scenario, "annee": s.annee, "meteo": s.meteo, "sigma": sigma,
                         "duree_h": DUREE_NIEME, "revenu": r.revenu, "revenu_prix_jeu": r.revenu_prix_jeu,
                         "cycles": r.cycles})
            solves.append({"id": f"nieme_{jeu}_{sigma:g}", "series": 1, **t})
            print(f"n-ième GW : {jeu}, σ = {sigma:g} €/MWh → {r.revenu:.1f} €/kW/an ({t['resolution_s']:.1f} s)", flush=True)
    return pd.DataFrame(rows), solves


def couts() -> list[dict]:
    return [{"variante": v, "duree_h": d, "cout": M.cout_annuel(d, v)} for v in M.COUTS for d in DUREES]


def main(rapide: bool = False) -> None:
    logging.disable(logging.WARNING)  # pommes signale chaque paramètre laissé à sa valeur par défaut
    t0 = time.perf_counter()
    verdict, s1 = famille_verdict(toutes_les_series(rapide), 2 if rapide else PAQUETS)
    nieme, s2 = famille_nieme((15.0, 60.0) if rapide else SIGMAS)
    out = M.ICI / ("results_rapide.json" if rapide else "results.json")
    jeux = prices.price_sets()
    write_results(out, {"verdict": verdict.to_dict("records"), "nieme": nieme.to_dict("records"), "couts": couts()},
                  s1 + s2, solveur="HiGHS", rapide=rapide,
                  jeux={j: {"titre": jeux[j].meta.get("titre"), "licence": jeux[j].meta.get("licence"),
                            "attribution": jeux[j].meta.get("attribution"), "sha256": jeux[j].sha256[:12]} for j in JEUX},
                  rendement=M.ETA_OUT, paliers=M.N_BLOCKS, plafond=SCARCITY, pente_calibree=M.PENTE,
                  empreintes={f: hashlib.sha256((M.ICI / f).read_bytes()).hexdigest()[:12]
                              for f in ("model.py", "grid.py", "hypotheses.yaml")})
    print(f"{out.name} : {len(s1) + len(s2)} résolutions, {time.perf_counter() - t0:.0f} s")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--rapide", action="store_true", help="séries centrales seulement (contrôle d'installation)")
    sys.exit(main(ap.parse_args().rapide))
