"""Cas B — la grille : toutes les résolutions dont la page et le notebook ont besoin → ``results.json``.

Trois familles, 28 résolutions :

1. **Preneur de prix** : une voiture, recharge naturelle ou pilotée, sous toutes les séries françaises de 2030 et 2040
   des quatre jeux publiés (comme le cas A) ; les séries sont empilées par paquets dans une même résolution ;
2. **La France de 2035** : 0, 8, 16,6 (le TYNDP), 25 et 33 millions de voitures, naturelles ou pilotées, sous les
   trois années météo publiées (empilées dans une résolution) ; puis 0, 16,6 et 33 millions avec des échanges quatre
   fois moins profonds (pente de 1 €/MWh par GW au lieu de 0,25) ;
3. **N03 de RTE en 2050** : 35,9 millions de voitures, naturelles ou pilotées.

    python B_ve_pilotes/grid.py            # ≈ 10 à 15 min sur un portable récent (HiGHS)
    python B_ve_pilotes/grid.py --rapide   # séries centrales 2030, flotte du TYNDP : ≈ 1 min, contrôle d'installation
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
from pommes_cases.results import write_results

JEUX = ["tyndp2024", "tyndp2026", "etage1_tyndp2026", "fos_sur_mer"]
ANNEES = (2030, 2040)
PAQUETS = 12          # résolutions de la famille 1
MILLIONS = (0.0, 8.0, 16.6, 25.0, 33.0)
MILLIONS_PENTE = (0.0, 16.6, 33.0)
PENTE_FORTE = 1.0     # €/MWh par GW : la variante « voisins moins profonds »


def central(jeu: str, annee: int) -> tuple[str, str] | None:
    c = prices.CENTRAL[jeu]
    c = c.get(annee) if isinstance(c, dict) else c
    if c is None:
        return None
    sc, meteo = c
    meteo = meteo or prices.price_sets()[jeu].default_meteo(annee)
    if meteo is None:
        df = prices.read_set(jeu)
        meteo = df[(df.scenario == sc) & (df.zone == "FR") & (df.annee == annee)].meteo.iloc[0]
    return sc, meteo


def series(rapide: bool) -> list[tuple[str, str, int, str]]:
    out = []
    for jeu in JEUX:
        df = prices.read_set(jeu)
        for annee in ((2030,) if rapide else ANNEES):
            if rapide:
                c = central(jeu, annee)
                out += [(jeu, *c[:1], annee, c[1])] if c else []
                continue
            sel = df[(df.zone == "FR") & (df.annee == annee)][["scenario", "meteo"]].drop_duplicates()
            out += [(jeu, sc, annee, m) for sc, m in sorted(sel.itertuples(index=False))]
    return out


def famille_prix(liste, n_paquets: int) -> tuple[pd.DataFrame, list[dict]]:
    rows, solves = [], []
    for annee in sorted({s[2] for s in liste}):
        lot_an = [s for s in liste if s[2] == annee]
        paquets = np.array_split(np.arange(len(lot_an)), max(1, min(n_paquets // len(ANNEES), len(lot_an))))
        for i, idx in enumerate(paquets, start=1):
            lot = [lot_an[k] for k in idx]
            lab = {"|".join(map(str, s)): s for s in lot}
            df, t = M.preneur_de_prix({k: M.serie(*s) for k, s in lab.items()}, annee)
            for r in df.to_dict("records"):
                jeu, sc, an, me = lab[r.pop("serie")]
                c = central(jeu, an)
                rows.append({"jeu": jeu, "scenario": sc, "annee": an, "meteo": me,
                             "central": c is not None and c == (sc, me), **r})
            solves.append({"id": f"prix_{annee}_{i:02d}", "series": len(lot), **t})
            print(f"preneur de prix {annee}, paquet {i}/{len(paquets)} : {len(lot)} séries, {t['resolution_s']:.0f} s", flush=True)
    return pd.DataFrame(rows), solves


def famille_france(millions, pente: float = M.S.PENTE_CALEE) -> tuple[pd.DataFrame, list[dict]]:
    rows, solves = [], []
    for n in millions:
        for pil in ((False,) if n == 0 else (False, True)):
            b, t = M.france(n, pil, pente=pente)
            rows.append(b.drop(columns=["annee", "meteo", "year_op"]))
            solves.append({"id": f"france_{n:g}_{'pilotee' if pil else 'naturelle'}_pente{pente:g}", **t})
            print(f"France {M.ANNEE}, {n:g} M de VE, {'pilotée' if pil else 'naturelle'}, pente {pente:g} : "
                  f"{t['resolution_s']:.0f} s", flush=True)
    df = pd.concat(rows, ignore_index=True)
    # Gain du pilotage par voiture : même année météo, même flotte, naturelle − pilotée
    ref = df[~df.pilotee].set_index(["ws", "millions"]).cout_systeme_meur
    df["gain_vehicule"] = [((ref[(w, n)] - c) * 1e6 / (n * 1e6)) if p and n else None
                           for w, n, p, c in zip(df.ws, df.millions, df.pilotee, df.cout_systeme_meur)]
    return df, solves


def famille_n03() -> tuple[pd.DataFrame, list[dict]]:
    rows, solves = [], []
    for pil in (False, True):
        b, t = M.n03(pil)
        rows.append(b.drop(columns=["annee", "meteo", "year_op"]))
        solves.append({"id": f"n03_{'pilotee' if pil else 'naturelle'}", **t})
        print(f"N03, {'pilotée' if pil else 'naturelle'} : {t['resolution_s']:.0f} s", flush=True)
    df = pd.concat(rows, ignore_index=True)
    ref = df[~df.pilotee].set_index("ws").cout_systeme_meur
    n = M.V("n03_vehicules") * 1e6
    df["gain_vehicule"] = [((ref[w] - c) * 1e6 / n) if p else None for w, p, c in zip(df.ws, df.pilotee, df.cout_systeme_meur)]
    return df, solves


def main(rapide: bool = False) -> None:
    logging.disable(logging.WARNING)  # pommes signale chaque paramètre laissé à sa valeur par défaut
    t0 = time.perf_counter()
    prix, s1 = famille_prix(series(rapide), 1 if rapide else PAQUETS)
    fr, s2 = famille_france((16.6,) if rapide else MILLIONS)
    if not rapide:
        fr2, s2b = famille_france(MILLIONS_PENTE, PENTE_FORTE)
        fr, s2 = pd.concat([fr, fr2], ignore_index=True), s2 + s2b
    n3, s3 = (pd.DataFrame(), []) if rapide else famille_n03()
    out = M.ICI / ("results_rapide.json" if rapide else "results.json")
    jeux = prices.price_sets()
    write_results(out, {"prix": prix.to_dict("records"), "france": fr.to_dict("records"), "n03": n3.to_dict("records")},
                  s1 + s2 + s3, solveur="HiGHS", rapide=rapide, annee=M.ANNEE, prix_bas=M.PRIX_BAS,
                  pente=M.S.PENTE_CALEE, pente_forte=PENTE_FORTE,
                  flotte={k: getattr(M.flotte(M.ANNEE, 1, True), k) for k in ("energie_kwh", "borne_kw", "fenetre_kwh", "rendement")},
                  jeux={j: {"titre": jeux[j].meta.get("titre"), "licence": jeux[j].meta.get("licence"),
                            "attribution": jeux[j].meta.get("attribution"), "sha256": jeux[j].sha256[:12]} for j in JEUX},
                  empreintes={f: hashlib.sha256((M.ICI / f).read_bytes()).hexdigest()[:12]
                              for f in ("model.py", "grid.py", "hypotheses.yaml")})
    print(f"{out.name} : {len(s1) + len(s2) + len(s3)} résolutions, {time.perf_counter() - t0:.0f} s")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--rapide", action="store_true", help="séries centrales 2030 et flotte du TYNDP (contrôle d'installation)")
    sys.exit(main(ap.parse_args().rapide))
