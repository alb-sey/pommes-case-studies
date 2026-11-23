"""Cas 3 — la grille → ``results.json`` et ``results.csv``.

    python 03_simplifications/grid.py            # 24 résolutions de la France (trois années météo chacune) + 3 de la sonde batterie, ≈ 4 min
    python 03_simplifications/grid.py --rapide   # contrôle d'installation : WS037, base et production minimale 70 % → results_rapide.json

Pour chacun des deux jeux de prix (TYNDP 2026, POMMES étage 1) : la base et dix variantes, une simplification retirée
à la fois (pente des échanges, production minimale et rampe du nucléaire, lacs), plus une combinaison de deux. La
France isolée (pente infinie) ne dépend pas du jeu : deux résolutions. Chaque résolution empile les trois années météo
publiées. Les sondes sont calculées sur chaque prix français, sur la référence (le prix publié) et sur le prix des
voisins seul ; la batterie demande trois résolutions de plus (28 séries chacune).
"""

from __future__ import annotations

import logging
import math
import sys
import time

import pandas as pd

import model as M
from pommes_cases.results import write_results


def variantes() -> list[tuple[str, dict]]:
    """Les variantes d'un jeu de prix, lues dans ``hypotheses.yaml`` : (nom, arguments de :func:`model.resoudre`)."""
    v = [("base", {})]
    v += [(f"pente_{p:g}", {"pente": p}) for p in M.V("pentes")]
    v += [(f"plancher_{round(100 * f)}", {"plancher_nucleaire": f}) for f in M.V("planchers")]
    c = M.V("combinaison")
    v += [(f"plancher_{round(100 * c['plancher'])}_pente_{c['pente']:g}", {"plancher_nucleaire": c["plancher"], "pente": c["pente"]})]
    v += [(f"rampe_{round(100 * r)}", {"rampe": r}) for r in M.V("rampes")]
    v += [(f"lacs_{lac}", {"lacs": lac}) for lac in M.V("lacs_positions")]
    return v


def interrupteurs(kw: dict) -> dict:
    return {"pente": kw.get("pente", float(M.V("pente"))), "plancher_nucleaire": kw.get("plancher_nucleaire", 0.0),
            "rampe": kw.get("rampe"), "lacs": kw.get("lacs", M.V("lacs_base"))}


def grille(rapide: bool = False) -> tuple[list[tuple], list[str]]:
    if rapide:
        return [("tyndp2026", "base", {}), ("tyndp2026", "plancher_70", {"plancher_nucleaire": 0.7})], ["WS037"]
    runs = [(jeu, nom, kw) for jeu in M.JEUX for nom, kw in variantes()]
    c = M.V("combinaison")
    runs += [(None, "isolee", {"pente": math.inf}),
             (None, f"isolee_plancher_{round(100 * c['plancher'])}", {"pente": math.inf, "plancher_nucleaire": c["plancher"]})]
    return runs, list(M.WS)


def main(rapide: bool = False) -> None:
    logging.disable(logging.WARNING)  # pommes signale chaque paramètre laissé à sa valeur par défaut
    runs, ws = grille(rapide)
    rows, solves, series = [], [], {}
    for jeu, nom, kw in runs:
        b, prix, info = M.resoudre(ws, jeu=jeu or "tyndp2026", **kw)
        solves.append({"id": f"{jeu or 'isolee'}|{nom}", "construction_s": round(info["construction_s"], 2),
                       "resolution_s": round(info["resolution_s"], 2), "variables": info["variables"],
                       "contraintes": info["contraintes"], "annees_meteo": len(ws)})
        for i, w in enumerate(ws):
            lab = f"{jeu or 'isolee'}|{nom}|{w}"
            series[lab] = prix[w]
            r = b.iloc[i]
            rows.append({"etiquette": lab, "jeu": jeu or "aucun", "variante": nom, "ws": w, **interrupteurs(kw),
                         **M.sondes(prix[w], w), "defaillance_gwh": float(r.defaillance_gwh),
                         "import_twh": float(r.import_twh), "export_twh": float(r.export_twh),
                         "nucleaire_twh": float(r.nucleaire_twh), "monotone": M.monotone(prix[w]),
                         "profil_jour": M.profil_journalier(prix[w])})
        print(f"{solves[-1]['id']:32s} {info['total_s']:5.1f} s", flush=True)
    for jeu in (["tyndp2026"] if rapide else M.JEUX):  # la référence et le prix des voisins seul, sans résolution
        for w in ws:
            for nom, p in (("reference", M.reference(jeu, w)), ("voisins", M.prix_voisins(jeu, w))):
                lab = f"{jeu}|{nom}|{w}"
                series[lab] = p
                rows.append({"etiquette": lab, "jeu": jeu, "variante": nom, "ws": w, **M.sondes(p, w),
                             "monotone": M.monotone(p), "profil_jour": M.profil_journalier(p)})
    labs = list(series)
    bat = []
    for k in range(0, len(labs), 28):  # la sonde batterie, par paquets de 28 séries
        t0 = time.perf_counter()
        df, info = M.sonde_batterie({lab: series[lab] for lab in labs[k:k + 28]})
        bat.append(df)
        solves.append({"id": f"batterie|{k // 28 + 1}", "construction_s": round(info["construction_s"], 2),
                       "resolution_s": round(info["resolution_s"], 2), "variables": info["variables"],
                       "contraintes": info["contraintes"], "series": len(df)})
        print(f"{solves[-1]['id']:32s} {time.perf_counter() - t0:5.1f} s", flush=True)
    bat = pd.concat(bat).set_index("etiquette")
    for r in rows:
        r["batterie_revenu"] = float(bat.loc[r["etiquette"], "revenu"])
        r["batterie_revenu_hors_plafond"] = float(bat.loc[r["etiquette"], "revenu_hors_plafond"])
        r["batterie_cycles"] = float(bat.loc[r["etiquette"], "cycles"])
    sondes = ("batterie_revenu", "electrolyseur_marge", "turbine_rente", "solaire_prix_capte", "heures_bas")
    cle = {(r["jeu"], r["variante"], r["ws"]): r for r in rows}
    for r in rows:  # part de l'écart à la référence du même jeu et de la même année météo
        if r["jeu"] in M.JEUX and r["variante"] not in ("reference", "voisins"):
            base, ref = cle[(r["jeu"], "base", r["ws"])], cle[(r["jeu"], "reference", r["ws"])]
            for s in sondes:
                r[f"part_{s}"] = M.part_ecart(r[s], base[s], ref[s])
                r[f"ecart_{s}"] = ref[s] - base[s]
    meta = {"solveur": "HiGHS", "annee": M.ANNEE, "annees_meteo": ws, "jeux": {k: list(v) for k, v in M.JEUX.items()},
            "couts_batterie": M.couts_batterie(), "seuil_electrolyseur": M.seuil_electrolyseur(),
            "cout_variable_turbine": M.cout_variable_turbine()}
    nom = "results_rapide" if rapide else "results"
    write_results(M.ICI / f"{nom}.json", {"series": rows}, solves, **meta)
    plat = pd.DataFrame([{k: v for k, v in r.items() if k not in ("monotone", "profil_jour")} for r in rows])
    plat.to_csv(M.ICI / f"{nom}.csv", sep=";", decimal=",", index=False, float_format="%.4f")
    print(f"{nom}.json et {nom}.csv : {len(solves)} résolutions, {len(rows)} séries")


if __name__ == "__main__":
    main(rapide="--rapide" in sys.argv)
