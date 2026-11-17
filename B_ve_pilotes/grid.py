"""Cas B — la grille : toutes les résolutions dont la page et le notebook ont besoin → ``results.json``.

Trois familles, 28 résolutions. La recharge pilotée est comparée à deux références non pilotées de même énergie :
la recharge à l'arrivée (mêmes voitures, chacune charge dès qu'elle se branche) et le profil « Fixed » du TYNDP.

1. **Preneur de prix** : une voiture, sous toutes les séries françaises de 2030 et 2040 des quatre jeux publiés (comme
   le cas A) ; les séries sont empilées par paquets dans une même résolution ; les références, profils fixés, se lisent
   sans résolution ;
2. **La France de 2035** : 0, 8, 16,6 (la flotte du TYNDP), 25 et 33 millions de voitures (``tailles``), pilotées ou
   non, sous les trois années météo publiées (empilées dans une résolution ; les deux références non pilotées tiennent
   dans la même, six années d'exploitation) ; puis 0, 16,6 et 33 millions avec des échanges quatre fois moins profonds
   (``pente_forte``, 1 €/MWh par GW au lieu de 0,25) ;
3. **N03 de RTE en 2050** : 35,9 millions de voitures, pilotées ou non.

Gain du pilotage par voiture : coût du système (objectif complet, primes d'échange comprises) avec la référence, moins
coût avec la flotte pilotée, même année météo, même nombre de voitures. Économie sur la facture : (prix payé avec la
référence − prix payé pilotée) × électricité par voiture.

    python B_ve_pilotes/grid.py            # ≈ 7 min sur un portable récent (HiGHS)
    python B_ve_pilotes/grid.py --rapide   # séries centrales 2030, flotte du TYNDP : ≈ 1 min, contrôle d'installation
"""

from __future__ import annotations

import argparse
import hashlib
import logging
import sys
import time
from importlib.metadata import version

import numpy as np
import pandas as pd

import model as M
from pommes_cases import prices
from pommes_cases.results import write_results

JEUX = ["tyndp2024", "tyndp2026", "etage1_tyndp2026", "fos_sur_mer"]
ANNEES = (2030, 2040)
PAQUETS = 12          # résolutions de la famille 1
MILLIONS = tuple(float(x) for x in M.H.value("tailles"))
MILLIONS_PENTE = tuple(float(x) for x in M.H.value("tailles_pente_forte"))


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


def gains(df: pd.DataFrame, vehicules) -> pd.DataFrame:
    """Gain du pilotage contre chaque référence, sur les lignes « pilotee » : valeur pour le système (objectif complet),
    économie sur la facture (prix payé × électricité), défaillance évitée ; ``vehicules(millions)`` : nombre de voitures."""
    kwh = M.flotte(M.ANNEE, 1, True).energie_kwh
    cle = ["ws", "millions", "pente"]
    pil = df.recharge == "pilotee"
    for r in M.REFERENCES:
        ref = df[df.recharge == r].set_index(cle)
        for k in ("gain", "gain_eur_mwh", "economie_facture", "defaillance_evitee"):
            df[f"{k}_{r}"] = None
        for i in df.index[pil]:
            k = tuple(df.loc[i, cle])
            if k not in ref.index:
                continue
            n = vehicules(df.loc[i, "millions"])
            g = (ref.loc[k, "cout_objectif_meur"] - df.loc[i, "cout_objectif_meur"]) * 1e6 / n  # €/voiture/an
            df.loc[i, f"gain_{r}"] = g
            df.loc[i, f"gain_eur_mwh_{r}"] = g / (df.loc[i, "recharge_twh"] * 1e6 / n)
            df.loc[i, f"economie_facture_{r}"] = (ref.loc[k, "prix_paye_ve"] - df.loc[i, "prix_paye_ve"]) * kwh / 1000
            df.loc[i, f"defaillance_evitee_{r}"] = (ref.loc[k, "defaillance_gwh"] - df.loc[i, "defaillance_gwh"]) * 1e3 * \
                M.V("defaillance") / n
    return df


def famille_france(millions, pente: float = M.PENTE) -> tuple[pd.DataFrame, list[dict]]:
    rows, solves = [], []
    for n in millions:
        for pil in ((False,) if n == 0 else (False, True)):
            b, t = M.france(n, pil, pente=pente)
            rows.append(b.drop(columns=["annee", "meteo", "year_op"]))
            nom = "pilotee" if pil else ("aucune" if n == 0 else "references")
            solves.append({"id": f"france_{n:g}_{nom}_pente{pente:g}", **t})
            print(f"France {M.ANNEE}, {n:g} M de VE, {nom}, pente {pente:g} : {t['resolution_s']:.0f} s", flush=True)
    return gains(pd.concat(rows, ignore_index=True), lambda m: m * 1e6), solves


def famille_n03() -> tuple[pd.DataFrame, list[dict]]:
    rows, solves = [], []
    for pil in (False, True):
        b, t = M.n03(pil)
        rows.append(b.drop(columns=["annee", "meteo", "year_op"]).assign(millions=M.V("n03_vehicules"), pente=M.PENTE))
        solves.append({"id": f"n03_{'pilotee' if pil else 'references'}", **t})
        print(f"N03, {'pilotée' if pil else 'références'} : {t['resolution_s']:.0f} s", flush=True)
    return gains(pd.concat(rows, ignore_index=True), lambda m: m * 1e6), solves


def main(rapide: bool = False) -> None:
    logging.disable(logging.WARNING)  # pommes signale chaque paramètre laissé à sa valeur par défaut
    t0 = time.perf_counter()
    prix, s1 = famille_prix(series(rapide), 1 if rapide else PAQUETS)
    fr, s2 = famille_france((16.6,) if rapide else MILLIONS)
    if not rapide:
        fr2, s2b = famille_france(MILLIONS_PENTE, M.PENTE_FORTE)
        fr, s2 = pd.concat([fr, fr2], ignore_index=True), s2 + s2b
    n3, s3 = (pd.DataFrame(), []) if rapide else famille_n03()
    out = M.ICI / ("results_rapide.json" if rapide else "results.json")
    jeux = prices.price_sets()
    write_results(out, {"prix": prix.to_dict("records"), "france": fr.to_dict("records"), "n03": n3.to_dict("records")},
                  s1 + s2 + s3, solveur="HiGHS", rapide=rapide, annee=M.ANNEE, prix_bas=M.PRIX_BAS,
                  pente=M.PENTE, pente_forte=M.PENTE_FORTE, references=M.diagnostic_references(),
                  versions={"pommes": version("pommes"), "pommes_craft": version("pommes_craft"),
                            "linopy": version("linopy"), "highspy": version("highspy")},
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
