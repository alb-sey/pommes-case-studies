"""Cas K — la grille : toutes les résolutions dont la page et le notebook ont besoin → ``results.json``.

Quatre familles, 26 résolutions (30 au plus) ; série centrale de chaque jeu, 2030 et 2040 :

1. **La rampe** (``rampe``) : électrolyseur de taille fixée, CO₂ du scénario, les cinq rampes (figé, une semaine, un
   jour, six heures pour basculer, libre), sans et avec réservoir. Une résolution par jeu et par année ; le profil
   horaire des 14 jours où le prix varie le plus est gardé pour la page.
2. **Le prix du CO₂** (``co2``) : CO₂ à 0 et à 150 €/t, électrolyseur fixé, les cinq rampes sans réservoir, figé et un
   jour avec réservoir.
3. **L'électrolyseur optimisé** (``optimise``) : pommes choisit la taille de l'électrolyseur (et du réservoir), figé,
   un jour et libre, sans et avec réservoir, au CO₂ du scénario et à 150 €/t.
4. **L'année météo** (``meteo``) : TYNDP 2026 NT+, ses deux autres années météo en 2030 et en 2040, électrolyseur
   fixé, figé, un jour et libre sans réservoir, un jour avec.

    python K_acierie_dri/grid.py --workers 4   # ≈ 20 min avec 4 cœurs (HiGHS est mono-cœur : un lot par cœur)
    python K_acierie_dri/grid.py --rapide      # TYNDP 2026 2030, quatre sites, ≈ 1 min : contrôle d'installation
"""

from __future__ import annotations

import argparse
import hashlib
import logging
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from importlib.metadata import version

import pandas as pd

import model as M
from pommes_cases import prices
from pommes_cases.results import write_results

JEUX = ["tyndp2024", "tyndp2026", "etage1_tyndp2026", "fos_sur_mer"]
ANNEES = (2030, 2040)
TRACE = {("fixe", "fige", True), ("fixe", "fige", False), ("fixe", "168", False), ("fixe", "24", False),
         ("fixe", "libre", False), ("fixe", "168", True), ("fixe", "24", True)}


def _trace(sites: list[M.Site], p) -> list[M.Site]:
    """Garde la fenêtre de 14 jours des sites de :data:`TRACE` (CO₂ du scénario seulement)."""
    debut = M.fenetre(p)
    for s in sites:
        if s.co2 is None and (s.electrolyseur, str(s.rampe), s.reservoir) in TRACE:
            s.trace = debut
    return sites


def lots(rapide: bool = False) -> list[tuple[str, list[M.Site]]]:
    if rapide:
        c = M.central("tyndp2026", 2030)
        sites = M.sites_rampes(c, "central|", ("fige", 24, "libre"), famille="rampe")
        sites += M.sites_rampes(c, "central|", (24,), reservoir=(True,), famille="rampe")
        return [("rapide", sites)]
    out = []
    for annee in ANNEES:
        for jeu in JEUX:
            c = M.central(jeu, annee)
            out.append((f"rampe_{jeu}_{annee}", _trace(M.sites_rampes(c, "central|", reservoir=(False, True),
                                                                        famille="rampe"), c.prix())))
        for jeu in JEUX:
            c, sites = M.central(jeu, annee), []
            for co2 in M.H.value("co2_variantes"):
                sites += M.sites_rampes(c, f"co2_{co2}|", co2=co2, famille="co2")
                sites += M.sites_rampes(c, f"co2_{co2}|", ("fige", 24), reservoir=(True,), co2=co2, famille="co2")
            out.append((f"co2_{jeu}_{annee}", sites))
        for jeu in JEUX:
            c, sites = M.central(jeu, annee), []
            for co2 in (None, 150):
                sites += M.sites_rampes(c, f"opt_co2_{co2}|", ("fige", 24, "libre"), reservoir=(False, True),
                                        electrolyseur="optimise", co2=co2, famille="optimise")
            out.append((f"optimise_{jeu}_{annee}", sites))
        c, df = M.central("tyndp2026", annee), prices.read_set("tyndp2026")
        meteos = sorted(set(df[(df.zone == "FR") & (df.annee == annee) & (df.scenario == c.scenario)].meteo) - {c.meteo})
        sites = []
        for m in meteos:
            s = M.Serie("tyndp2026", c.scenario, annee, m)
            sites += M.sites_rampes(s, f"meteo_{m}|", ("fige", 24, "libre"), famille="meteo")
            sites += M.sites_rampes(s, f"meteo_{m}|", (24,), reservoir=(True,), famille="meteo")
        out.append((f"meteo_tyndp2026_{annee}", sites))
    return out


def _resoudre(arg):
    k, ident, sites = arg
    logging.disable(logging.WARNING)  # pommes signale chaque paramètre laissé à sa valeur par défaut
    for s in sites:  # noms uniques dans la résolution ; l'étiquette sans la configuration : le groupe de comparaison
        s.infos["groupe"] = s.nom.split("|")[0]
        s.nom = f"{k:02d}|{s.nom}"
    df, t = M.resoudre(sites)
    df["lot"] = ident
    return df, {"id": ident, "sites": len(sites), **t}


def main(rapide: bool = False, workers: int = 1) -> None:
    t0 = time.perf_counter()
    todo = [(k, ident, sites) for k, (ident, sites) in enumerate(lots(rapide), start=1)]
    rows, solves = [], []
    with ProcessPoolExecutor(max_workers=workers) as ex:
        for df, t in ex.map(_resoudre, todo):
            rows.append(df)
            solves.append(t)
            print(f"{len(solves)}/{len(todo)} {t['id']} : {t['sites']} sites, {t['resolution_s']:.0f} s", flush=True)
    res = pd.concat(rows, ignore_index=True).drop(columns="site")
    res["valeur_flex"] = M.valeur_flexibilite(res)
    central = {(j, a): (M.central(j, a).scenario, M.central(j, a).meteo) for j in JEUX for a in ANNEES}
    res["central"] = [central.get((r.jeu, r.annee)) == (r.scenario, r.meteo) for r in res.itertuples()]
    out = M.ICI / ("results_rapide.json" if rapide else "results.json")
    jeux = prices.price_sets()
    write_results(out, {"sites": res.to_dict("records")}, solves, solveur="HiGHS", rapide=rapide,
                  versions={p: version(p) for p in ("pommes", "pommes_craft", "linopy", "highspy")},
                  jeux={j: {"titre": jeux[j].meta.get("titre"), "licence": jeux[j].meta.get("licence"),
                            "attribution": jeux[j].meta.get("attribution"), "sha256": jeux[j].sha256[:12]} for j in JEUX},
                  production_t_h=M.production_horaire(), electrolyseur_fixe_mw_h2=M.taille_fixe(),
                  rampes=[str(r) for r in M.RAMPES], fenetre_h=M.FENETRE,
                  empreintes={f: hashlib.sha256((M.ICI / f).read_bytes()).hexdigest()[:12]
                              for f in ("model.py", "grid.py", "hypotheses.yaml")})
    print(f"{out.name} : {len(solves)} résolutions, {len(res)} sites, {time.perf_counter() - t0:.0f} s")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--rapide", action="store_true", help="TYNDP 2026 2030, quatre sites (contrôle d'installation)")
    ap.add_argument("--workers", type=int, default=1, help="résolutions en parallèle (un cœur et ≈ 3 Go chacune)")
    a = ap.parse_args()
    sys.exit(main(a.rapide, a.workers))
