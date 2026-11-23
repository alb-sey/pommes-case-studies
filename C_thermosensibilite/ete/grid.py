"""Variante d'été du cas C — la grille → ``results.json``.

Sans résolution :
- **la fréquence** : les étés des 30 années météo de 2030, 2035 et 2040 aussi chauds que 2003 ou 2026 ;
- **le nucléaire perdu** dans chacune des 30 années météo de 2035, et la sensibilité au proxy (τ = 3, 7, 14 jours,
  courbe recalée à chaque fois).

Trois familles de résolutions (13 avec ``--par-resolution 10``, 21 avec 5) :
1. les 30 années météo de 2035, nucléaire bridé ou non, voisins au prix moyen ;
2. WS037 (l'année centrale du TYNDP) et l'été construit × 5 scénarios (référence, bridé, bridé + clim × 1,5,
   bridé + clim × 2, « pire » : clim × 2 et sécheresse), voisins au prix moyen et France isolée ;
3. l'investissement, sur l'été construit (référence et pire) : batteries +5 et +10 GW, PV +20 GW (voisins moyens),
   batteries +10 GW et TAC à investir (France isolée).

Puis, pour chaque ligne, le **surcoût** par rapport à la même année météo, scénario de référence, sans investissement
(méthode du cas C : énergie, et puissance qui manque au prix d'une TAC), **ce qui couvre** le nucléaire perdu de juin
à août, et, pour l'investissement, le **gain net** (coût complet sans, moins coût complet avec, coût annuel compris).

    python C_thermosensibilite/ete/grid.py --rapide            # 1 résolution, ≈ 20 s, ≈ 1,5 Go : contrôle d'installation
    python C_thermosensibilite/ete/grid.py --par-resolution 5  # machine de 16 Go
    python C_thermosensibilite/ete/grid.py                     # 10 années par résolution, ≈ 10 min (M3 Max)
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
from pommes_cases.page import git_commit
from pommes_cases.results import write_results

S, C = M.S, M.C
EXTRAITS = ((M.CONSTRUIT, "reference"), (M.CONSTRUIT, "pire"))
INVEST_MOYENS = ("batteries_5", "batteries_10", "pv_20")
INVEST_ISOLEE = ("batteries_10", "tac")
TAUS = (72, 168, 336)


def famille(cas, voisins, dec, par, invest="aucun", extraits=()):
    rows, solves, ext = [], [], {}
    for k in range(0, len(cas), par):
        lot = cas[k:k + par]
        b, info, e = M.resoudre_ete(lot, voisins, dec=dec, invest=invest, extraits=extraits)
        rows.append(b)
        ext.update(e)
        solves.append({"id": f"{voisins}_{invest}_{lot[0][0]}_{lot[0][1]}_{k // par + 1}", **info})
        print(f"{voisins}, {invest}, {lot[0]}…{lot[-1]} : {info['resolution_s']:.0f} s "
              f"({info['variables'] / 1e6:.1f} M variables)", flush=True)
    return rows, solves, ext


def cout_complet(df: pd.DataFrame) -> pd.Series:
    """Coût complet d'une année (M€) : exploitation, délestage au coût de la défaillance, investissement annuel.

    Avec la TAC à investir (``tac_hook``), le délestage que sert la TAC est payé à son coût variable et sa capacité au
    coût annuel d'une TAC : ``annualised_totex`` le compte encore au coût de la défaillance."""
    c = df.cout_systeme_meur.copy()
    tac = df.invest == "tac"
    if tac.any():
        c[tac] += (df.tac_twh[tac] * (C.cout_variable_tac() - C.V("defaillance"))
                   + df.tac_gw[tac] * C.cout_tac())
    for nom, cout in (("batteries_5", 5 * M.cout_batterie()), ("batteries_10", 10 * M.cout_batterie()),
                      ("pv_20", 20 * M.cout_pv())):
        c[df.invest == nom] += cout  # GW × k€/MW/an = M€/an
    return c


def surcout(df: pd.DataFrame) -> pd.DataFrame:
    """Surcoût et « ce qui couvre » par rapport à la même année météo, même voisins, scénario de référence, sans
    investissement. Méthode du cas C : énergie (exploitation hors délestage + énergie délestée en plus au coût
    variable d'une TAC) et puissance (délestage maximal en plus × coût annuel d'une TAC). Pour l'investissement :
    gain net = coût complet du même scénario sans investissement − coût complet avec."""
    df = df.copy()
    df["cout_exploitation_meur"] = df.cout_systeme_meur - df.defaillance_gwh * C.V("defaillance") / 1000
    df["cout_complet_meur"] = cout_complet(df)
    cle = ["voisins", "ws"]
    ref = df[(df.scenario == "reference") & (df.invest == "aucun")].set_index(cle)
    r = ref.loc[list(zip(df.voisins, df.ws))].reset_index(drop=True)
    df["surcout_exploitation_meur"] = df.cout_exploitation_meur - r.cout_exploitation_meur.to_numpy()
    df["pointe_manquante_gw"] = (df.defaillance_max_gw - r.defaillance_max_gw.to_numpy()).clip(0)
    df["energie_manquante_gwh"] = (df.defaillance_gwh - r.defaillance_gwh.to_numpy()).clip(0)
    df["surcout_energie_meur"] = df.surcout_exploitation_meur + df.energie_manquante_gwh * C.cout_variable_tac() / 1000
    df["surcout_puissance_meur"] = df.pointe_manquante_gw * C.cout_tac()
    df["surcout_meur"] = df.surcout_energie_meur + df.surcout_puissance_meur
    # ce qui couvre (juin-août, TWh) : chaque terme compté positivement quand il comble le manque
    df["couvre_nucleaire_perdu"] = r.nucleaire_ete_twh.to_numpy() - df.nucleaire_ete_twh
    df["couvre_demande_en_plus"] = df.demande_ete_twh - r.demande_ete_twh.to_numpy()
    df["couvre_hydraulique_en_moins"] = r.fixe_ete_twh.to_numpy() - df.fixe_ete_twh \
        + r.lac_ete_twh.to_numpy() - df.lac_ete_twh
    df["couvre_exports_en_moins"] = r.export_ete_twh.to_numpy() - df.export_ete_twh
    df["couvre_imports_en_plus"] = df.import_ete_twh - r.import_ete_twh.to_numpy()
    df["couvre_gaz"] = df.gaz_ete_twh - r.gaz_ete_twh.to_numpy()
    df["couvre_electrolyse_en_moins"] = r.electrolyse_ete_twh.to_numpy() - df.electrolyse_ete_twh
    df["couvre_ecretement_en_moins"] = r.ecretement_ete_twh.to_numpy() - df.ecretement_ete_twh
    df["couvre_effacement"] = (df.effacement_ete_gwh - r.effacement_ete_gwh.to_numpy()) / 1000
    df["couvre_stockage"] = df.stockage_ete_twh - r.stockage_ete_twh.to_numpy()
    df["couvre_delestage"] = (df.defaillance_ete_gwh - r.defaillance_ete_gwh.to_numpy()) / 1000
    sans = df[df.invest == "aucun"].set_index(["voisins", "ws", "scenario"])
    s = sans.loc[list(zip(df.voisins, df.ws, df.scenario))].reset_index(drop=True)
    df["gain_net_meur"] = np.where(df.invest == "aucun", np.nan, s.cout_complet_meur.to_numpy() - df.cout_complet_meur)
    return df


def nucleaire_30(dec=None) -> list[dict]:
    """Le nucléaire perdu dans chacune des 30 années météo de 2035, pour chaque τ (courbe recalée), sans résolution."""
    out = []
    courbes = {tau: (M.Courbe.du_cas() if tau == M.V("tau_fleuve") else M.calage(tau)) for tau in TAUS}
    for ws in [*C.tous_les_ws(), M.CONSTRUIT]:
        t = M.temperature(ws)
        r = {"ws": ws, "ete_t": M.indice_ete(t), "proxy_max": float(M.proxy_fleuve(t).max())}
        for tau, c in courbes.items():
            r[f"perdu_twh_tau{tau}"], r[f"perdu_gw_tau{tau}"] = M.perte_nucleaire(t, c)
        out.append(r)
    return out, {tau: vars(c) for tau, c in courbes.items()}


def main(rapide: bool = False, par: int = 10) -> None:
    logging.disable(logging.WARNING)  # pommes signale chaque paramètre laissé à sa valeur par défaut
    t0 = time.perf_counter()
    commit = git_commit(M.ICI)
    dec = C.decomposition()
    rows, solves, ext = [], [], {}

    def ajoute(r):
        rows.extend(r[0]), solves.extend(r[1]), ext.update(r[2])

    if rapide:
        ajoute(famille(list(EXTRAITS), "moyens", dec, 2, extraits=EXTRAITS))
    else:
        cas30 = [(w, sc) for w in C.tous_les_ws() for sc in ("reference", "bride")]
        ajoute(famille(cas30, "moyens", dec, par))
        cas = [(w, sc) for w in (M.CONSTRUIT, "WS037") for sc in M.SCENARIOS]
        for v in ("moyens", "isolee"):
            ajoute(famille(cas, v, dec, par, extraits=EXTRAITS))
        for v, invs in (("moyens", INVEST_MOYENS), ("isolee", INVEST_ISOLEE)):
            for inv in invs:
                ajoute(famille(list(EXTRAITS), v, dec, 2, invest=inv, extraits=EXTRAITS))
    df = pd.concat(rows, ignore_index=True)
    df = df.drop_duplicates(subset=["voisins", "ws", "scenario", "invest"])  # WS037 et l'été construit : familles 1 et 2
    df = surcout(df)
    nuc, courbes = nucleaire_30(dec) if not rapide else ([], {})
    out = M.ICI / ("results_rapide.json" if rapide else "results.json")
    cols = [c for c in df.columns if c not in ("year_op", "annee", "meteo")]
    write_results(out, {"ans": df[cols].to_dict("records"), "frequence": M.frequence(), "nucleaire_30": nuc,
                        "courbes": courbes, "extraits": [{"cle": k, **v} for k, v in ext.items()]},
                  solves, commit=commit, solveur="HiGHS", rapide=rapide, annee=M.ANNEE, par_resolution=par,
                  courbe=vars(M.Courbe.du_cas()), seuil_2003=M.SEUIL_2003, seuil_2026=M.SEUIL_2026,
                  cout_tac=C.cout_tac(), cout_variable_tac=C.cout_variable_tac(), cout_batterie=M.cout_batterie(),
                  cout_pv=M.cout_pv(),
                  versions={"pommes": version("pommes"), "pommes_craft": version("pommes_craft"),
                            "linopy": version("linopy"), "highspy": version("highspy")},
                  empreintes={f: hashlib.sha256((M.REPO / f).read_bytes()).hexdigest()[:12]
                              for f in ("C_thermosensibilite/ete/model.py", "C_thermosensibilite/ete/grid.py",
                                        "C_thermosensibilite/ete/hypotheses.yaml", "C_thermosensibilite/model.py",
                                        "pommes_cases/systeme_fr.py")})
    print(f"{out.name} : {len(solves)} résolutions, {time.perf_counter() - t0:.0f} s")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--rapide", action="store_true", help="l'été construit, référence et pire : contrôle d'installation")
    ap.add_argument("--par-resolution", type=int, default=10, help="années par résolution (5 pour 16 Go de mémoire)")
    a = ap.parse_args()
    sys.exit(main(a.rapide, a.par_resolution))
