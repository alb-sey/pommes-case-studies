"""Cas C — la grille : toutes les résolutions dont la page et le notebook ont besoin → ``results.json``.

Deux familles, 18 résolutions :

1. **Voisins au prix moyen** : les 30 années météo de 2035 × quatre parts du chauffage fossile passées aux PAC (0,
   25, 50 et 100 %), 10 années météo par résolution ;
2. **France isolée** (aucun échange) : les 30 années météo × deux parts (0 et 100 %).

Puis, pour chaque année météo, **le coût de la pointe** par rapport à « sans PAC » : coût d'exploitation en plus,
plus la puissance qui manque (le délestage maximal) payée au prix d'une turbine à combustion, plus le gaz qu'elle
brûlerait à la place du délestage. Et deux contrôles : la demande reconstruite des 3 WS publiés contre celle du
TYNDP, le prix moyen du modèle sans PAC contre le prix POMMES publié pour les mêmes années météo (jeu
``etage1_tyndp2026``, contexte « nuage »).

    python C_thermosensibilite/grid.py            # ≈ 10 min sur un portable récent (HiGHS)
    python C_thermosensibilite/grid.py --rapide   # deux années météo, sans et avec PAC, ≈ 30 s : contrôle d'installation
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
from pommes_cases import systeme_fr as S
from pommes_cases.results import write_results

PARTS = (0.0, 0.25, 0.5, 1.0)
PARTS_ISOLEE = (0.0, 1.0)
PAR_RESOLUTION = 10
EXTRAITS = ("WS037", "WS060")  # le WS central du TYNDP en 2035, et l'hiver le plus froid des 30
PRIX_REF = ("etage1_tyndp2026", "nuage_gtyndp-d1000")


def famille(ws: list[str], parts, voisins: str, dec, norm, extraits=()) -> tuple[pd.DataFrame, list[dict], dict]:
    rows, solves, ext = [], [], {}
    for part in parts:
        for k in range(0, len(ws), PAR_RESOLUTION):
            lot = ws[k:k + PAR_RESOLUTION]
            b, info, e = M.resoudre(lot, part, voisins, dec=dec, norm=norm, extraits=extraits)
            rows.append(b)
            ext.update({f"{w}|{part:g}": v for w, v in e.items()})
            solves.append({"id": f"{voisins}_{part:g}_{k // PAR_RESOLUTION + 1}", **info})
            print(f"{voisins}, PAC {part:.0%}, {lot[0]}…{lot[-1]} : {info['resolution_s']:.0f} s "
                  f"({info['variables'] / 1e6:.1f} M variables)", flush=True)
    return pd.concat(rows, ignore_index=True), solves, ext


def cout_pointe(df: pd.DataFrame) -> pd.DataFrame:
    """Coût de la pointe de chaque ligne par rapport à la même année météo sans PAC (M€/an)."""
    df = df.copy()
    df["cout_exploitation_meur"] = df.cout_systeme_meur - df.defaillance_gwh * M.V("defaillance") / 1000
    ref = df[df.part == 0].set_index(["voisins", "ws"])
    r = ref.loc[list(zip(df.voisins, df.ws))].reset_index(drop=True)
    df["surcout_exploitation_meur"] = df.cout_exploitation_meur.to_numpy() - r.cout_exploitation_meur.to_numpy()
    df["pointe_manquante_gw"] = (df.defaillance_max_gw.to_numpy() - r.defaillance_max_gw.to_numpy()).clip(0)
    df["energie_manquante_gwh"] = (df.defaillance_gwh.to_numpy() - r.defaillance_gwh.to_numpy()).clip(0)
    df["cout_pointe_meur"] = (df.surcout_exploitation_meur + df.pointe_manquante_gw * M.cout_tac()
                              + df.energie_manquante_gwh * M.cout_variable_tac() / 1000)
    pac = df.pac_twh.replace(0, np.nan)
    df["cout_par_mwh_pac"] = df.cout_pointe_meur / pac  # M€/TWh = €/MWh
    return df


def controles(dec) -> dict:
    """Demande reconstruite contre demande du TYNDP (3 WS publiés) ; régression ; prix de référence (30 WS)."""
    val = []
    for w in S.ws_publies(M.ANNEE):
        t = M.temperature(M.ANNEE, w)
        d = M.demande(dec, t)
        ty = S.horaire(M.ANNEE, w)["demande_native"].to_numpy(float)
        val.append({"ws": w, "energie_twh": d.sum() / 1e6, "energie_tyndp_twh": ty.sum() / 1e6, "pointe_gw": d.max() / 1e3,
                    "pointe_tyndp_gw": ty.max() / 1e3, "ecart_type_gw": float((d - ty).std() / 1e3)})
    ref = []
    for w in M.tous_les_ws():
        p = prices.load_prices(*PRIX_REF, "FR", M.ANNEE, w)["import_price"].to_numpy()
        ref.append({"ws": w, "prix_moyen": float(p.mean()), "heures_plafond": int((p >= 1000).sum())})
    return {"validation": val, "prix_reference": ref,
            "regression": {"r2": dec.r2, "rmse_gw": dec.rmse_mw / 1e3,
                           "gradient_gw_par_degre": -dec.gradient(M.temperature(M.ANNEE, "WS037")) / 1e3,
                           "tau_h": M.V("tau"), "seuil": M.V("seuil_chauffage")}}


def main(rapide: bool = False) -> None:
    logging.disable(logging.WARNING)  # pommes signale chaque paramètre laissé à sa valeur par défaut
    t0 = time.perf_counter()
    dec = M.decomposition()
    norm = M.normalisation(dec)
    ws = list(EXTRAITS) if rapide else M.tous_les_ws()
    a, s1, ext = famille(ws, (0.0, 1.0) if rapide else PARTS, "moyens", dec, norm, EXTRAITS)
    tables = [a]
    s2 = []
    if not rapide:
        b, s2, _ = famille(ws, PARTS_ISOLEE, "isolee", dec, norm)
        tables.append(b)
    df = cout_pointe(pd.concat(tables, ignore_index=True))
    out = M.ICI / ("results_rapide.json" if rapide else "results.json")
    cols = [c for c in df.columns if c not in ("year_op", "annee", "meteo")]
    write_results(out, {"ws": df[cols].to_dict("records"), "extraits": [{"cle": k, **v} for k, v in ext.items()],
                        **controles(dec)},
                  s1 + s2, solveur="HiGHS", rapide=rapide, annee=M.ANNEE,
                  chaleur_fossile_twh=M.chaleur_fossile_twh(), cout_tac=M.cout_tac(), cout_variable_tac=M.cout_variable_tac(),
                  jeux={j: {"titre": prices.price_sets()[j].meta.get("titre"), "licence": prices.price_sets()[j].meta.get("licence"),
                            "attribution": prices.price_sets()[j].meta.get("attribution")} for j in ("tyndp2026", PRIX_REF[0])},
                  empreintes={f: hashlib.sha256((M.ICI / f).read_bytes()).hexdigest()[:12]
                              for f in ("model.py", "grid.py", "hypotheses.yaml")})
    print(f"{out.name} : {len(s1) + len(s2)} résolutions, {time.perf_counter() - t0:.0f} s")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--rapide", action="store_true", help="deux années météo seulement (contrôle d'installation)")
    sys.exit(main(ap.parse_args().rapide))
