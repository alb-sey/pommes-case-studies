"""Cas M — la grille (25 résolutions) → ``results.json``.

    python M_port_shore_power/grid.py            # ≈ 30 min sur un portable récent
    python M_port_shore_power/grid.py --rapide   # 2 résolutions (un point par port) → results_rapide.json

Pour chaque port : le prix du CO₂ de 0 à 800 €/t (le front ATC-ATE), la part minimale de 90 % servie par le shore
power, le coût du shore power divisé ou multiplié par deux, deux autres tirages du trafic, un trafic une fois et
demie plus fort ; à Mindelo, la variante sans PV ni batterie.
"""

from __future__ import annotations

import argparse
import hashlib
import logging
import time
from importlib.metadata import version

import model as M
from pommes_cases.results import write_results

CO2 = tuple(M.H.value("grille_prix_co2"))  # prix du CO₂ balayés (hypotheses.yaml, bloc « grille »)


def points(rapide: bool) -> list[tuple[str, dict]]:
    if rapide:
        return [(f"{p}_central", {"port": p, "extrait": True}) for p in M.PORTS]
    c = M.V("prix_co2_central")
    cbas, chaut = (float(x) for x in M.H.value("grille_capex_mult"))  # variantes du coût d'investissement
    graines = [int(g) for g in M.H.value("grille_graines")]           # autres tirages du trafic
    out = []
    for p in M.PORTS:
        out += [(f"{p}_co2_{x}", {"port": p, "prix_co2": x, "extrait": x == c}) for x in CO2]
        out += [(f"{p}_obligation", {"port": p, "part_ops_min": M.V("afr_art9_part_escales")}),
                (f"{p}_capex_bas", {"port": p, "capex_mult": cbas}), (f"{p}_capex_haut", {"port": p, "capex_mult": chaut}),
                *[(f"{p}_graine_{g}", {"port": p, "graine": g}) for g in graines],
                (f"{p}_trafic_haut", {"port": p, "trafic": M.V("grille_trafic_haut")})]
    out.append(("mindelo_sans_pv", {"port": "mindelo", "pv": False, "batterie": False}))
    return out


def main(rapide: bool = False) -> None:
    logging.disable(logging.WARNING)  # pommes signale chaque paramètre laissé à sa valeur par défaut
    t0 = time.perf_counter()
    rows, solves = [], []
    for nom, kw in points(rapide):
        r = M.run(**kw)
        r["id"] = nom
        rows.append(r)
        solves.append({"id": nom, "construction_s": r["construction_s"], "resolution_s": r["resolution_s"], **r["taille"]})
        print(f"{nom} : {r['resolution_s']:.0f} s, ATC {r['atc_meur']:.2f} M€/an, ATE {r['ate_t']:.0f} t/an", flush=True)
    semaines = [{"id": r["id"], "port": r["port"], **r.pop("semaine")} for r in rows if "semaine" in r]
    out = M.ICI / ("results_rapide.json" if rapide else "results.json")
    fichiers = ("M_port_shore_power/model.py", "M_port_shore_power/escales.py", "M_port_shore_power/grid.py",
                "M_port_shore_power/hypotheses.yaml", "M_port_shore_power/donnees/pv_pvgis.csv",
                "M_port_shore_power/donnees/alesund_zenodo/alesund_calls_stagnation_2030_2050.csv",
                "data/prix/tyndp2026_no3.parquet")
    write_results(out, {"points": rows, "semaines": semaines}, solves, solveur="HiGHS", rapide=rapide,
                  annees=M.ANNEES, ports=list(M.PORTS),
                  versions={"pommes": version("pommes"), "pommes_craft": version("pommes_craft"),
                            "linopy": version("linopy"), "highspy": version("highspy")},
                  empreintes={f: hashlib.sha256((M.REPO / f).read_bytes()).hexdigest()[:12] for f in fichiers})
    print(f"{out.name} : {len(solves)} résolutions, {time.perf_counter() - t0:.0f} s")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--rapide", action="store_true", help="un point par port (contrôle d'installation)")
    main(ap.parse_args().rapide)
