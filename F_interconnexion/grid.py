"""Cas F — la grille : toutes les résolutions dont la page et le notebook ont besoin → ``results.json``.

1. **La formule sur les prix publiés** (aucune résolution) : la rente par MW de FR-ES et FR-DE sous chaque série des
   jeux TYNDP 2024, TYNDP 2026 NT+ et POMMES / TYNDP 2026 (2030, 2035, 2040) ;
2. **Trois modèles, mêmes lignes** (27 résolutions, 2035, trois années météo empilées) : le multi-nœuds (``europe``),
   la France seule face aux prix du multi-nœuds de référence (``france_miroir``) et face aux prix publiés du TYNDP
   (``france_tyndp``) ; pour chacun, la référence puis −2,2 (le golfe de Gascogne), +1, +3 et +6 GW sur FR-ES, puis
   sur FR-DE ; dans le multi-nœuds, le gain partagé entre rente, consommateurs et producteurs (:func:`partage`) ;
3. **Trois zones** (3 résolutions) : France, Espagne et Allemagne modélisées, les autres voisins à leur prix publié ;
   référence, +3 GW sur FR-ES, +3 GW sur FR-DE.

    python F_interconnexion/grid.py            # ≈ 25 à 30 min sur un portable récent (HiGHS)
    python F_interconnexion/grid.py --rapide   # une année météo, +1 GW sur FR-ES : ≈ 2 min, contrôle d'installation
"""

from __future__ import annotations

import argparse
import hashlib
import logging
import resource
import sys
import time
from importlib.metadata import version

import numpy as np

import model as M
from pommes_cases import prices
from pommes_cases.results import write_results

DELTAS_TROIS_ZONES = 3.0


def _resume(r: dict) -> tuple[dict, dict]:
    """(ligne de la table, trace de la résolution) d'un résultat de :func:`model.resoudre`."""
    prix = r.pop("prix", None)
    r.pop("poids", None)
    r.pop("bilan", None)
    t = r.pop("temps")
    row = dict(r)
    if prix is not None:
        for z in ("FR", "ES", "DE"):
            row[f"monotone_{z}"] = M.monotone(np.concatenate(list(prix[z].values())))
    trace = {"id": f"{r['config']}_{r['frontiere'] or 'ref'}_{r['delta_gw']:+g}", **t}
    return row, trace


def partage(r: dict, b: dict) -> None:
    """Rente ≠ gain : ``gain = Δrente + gain des consommateurs + gain des producteurs`` (multi-nœuds seulement, où
    toutes les zones ont un prix calculé). Consommateurs : baisse de ce qu'ils paient ; producteurs (et stockages,
    électrolyseurs, productions fatales, échanges imposés) : par différence."""
    if r["config"] != "europe":
        return
    r["delta_rente_totale"] = r["rente_totale"] - b["rente_totale"]
    for k in [k for k in r if k.startswith("conso_")]:
        r["gain_" + k] = b[k] - r[k]                                        # €/an, > 0 : les consommateurs paient moins
    r["gain_consommateurs"] = sum(v for k, v in r.items() if k.startswith("gain_conso_"))
    r["gain_producteurs"] = r["gain"] - r["delta_rente_totale"] - r["gain_consommateurs"]


def main(rapide: bool = False) -> None:
    logging.disable(logging.WARNING)  # pommes signale chaque paramètre laissé à sa valeur par défaut
    t0 = time.perf_counter()
    ws = ["WS037"] if rapide else None
    jeux = M.rentes_jeux((M.ANNEE,) if rapide else (2030, 2035, 2040))
    print(f"formule sur les prix publiés : {len(jeux)} séries × frontière", flush=True)
    rows, solves = [], []

    def run(config, frontiere=None, delta=0.0, **kw):
        r = M.resoudre(config, frontiere, delta, ws=ws, garder_prix=True, **kw)
        prix = r["prix"]
        row, tr = _resume(r)
        rows.append(row)
        solves.append(tr)
        print(f"{tr['id']} : {tr['resolution_s']:.0f} s ({tr['variables'] / 1e6:.1f} M variables)", flush=True)
        return prix

    ref = run("europe")
    plan = [("ES", 1.0)] if rapide else [(x, d) for x in M.FRONTIERES for d in M.DELTAS]
    for x, d in plan:
        run("europe", x, d)
    for config in ("france_miroir", "france_tyndp"):
        kw = {"prix_miroir": ref} if config == "france_miroir" else {}
        run(config, **kw)
        for x, d in plan:
            run(config, x, d, **kw)
    if not rapide:
        run("trois_zones")
        for x in M.FRONTIERES:
            run("trois_zones", x, DELTAS_TROIS_ZONES)
    # Gain de chaque variante face à la référence du même modèle, et premier ordre lu sur la référence
    base = {r["config"]: r for r in rows if not r["frontiere"]}
    for r in rows:
        b = base[r["config"]]
        if r["frontiere"]:
            dmw = r["delta_gw"] * 1000
            r["gain"] = b["cout_pondere"] - r["cout_pondere"]                      # €/an, > 0 : le système gagne
            r["premier_ordre"] = dmw * b[f"rente_mw_FR{r['frontiere']}"]           # €/an
            r["cout_ligne"] = dmw * M.cout_annuel_mw()                             # €/an (< 0 pour un retrait)
            partage(r, b)
    out = M.ICI / ("results_rapide.json" if rapide else "results.json")
    pj = prices.price_sets()
    write_results(out, {"lignes": rows, "jeux": jeux.to_dict("records")}, solves, solveur="HiGHS", rapide=rapide,
                  annee=M.ANNEE, ws=ws or M.E.ws_publies(M.ANNEE), cout_annuel_mw=M.cout_annuel_mw(),
                  annualisation={k: M.V(k) for k in ("gascogne_cout", "gascogne_mw", "taux", "duree", "om")}
                  | {"plage_taux": list(M.liste("plage_taux")), "plage_duree": list(M.liste("plage_duree"))},
                  ntc={f"{a}>{b}": v for (a, b), v in M.ntc_base(M.ANNEE).items()},
                  configs=M.CONFIGS, deltas=list(M.DELTAS), retrait=M.RETRAIT,
                  ram_go=round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 2**30, 1),  # pic (octets sous macOS)
                  versions={"pommes": version("pommes"), "pommes_craft": version("pommes_craft"),
                            "linopy": version("linopy"), "highspy": version("highspy")},
                  jeux_prix={j: {"titre": pj[j].meta.get("titre"), "licence": pj[j].meta.get("licence"),
                                 "attribution": pj[j].meta.get("attribution"), "sha256": pj[j].sha256[:12]}
                             for j in (*M.JEUX, "tyndp2026")},
                  empreintes={f: hashlib.sha256((M.ICI / f).read_bytes()).hexdigest()[:12]
                              for f in ("model.py", "grid.py", "hypotheses.yaml")}
                  | {"europe.py": hashlib.sha256((M.REPO / "pommes_cases" / "europe.py").read_bytes()).hexdigest()[:12]})
    print(f"{out.name} : {len(solves)} résolutions, {time.perf_counter() - t0:.0f} s")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--rapide", action="store_true", help="une année météo, +1 GW sur FR-ES (contrôle d'installation)")
    sys.exit(main(ap.parse_args().rapide))
