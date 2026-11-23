"""Cas C — la grille : toutes les résolutions dont la page et le notebook ont besoin → ``results.json``.

Quatre familles, 63 résolutions :

1. **Voisins au prix moyen** : les 30 années météo de 2035 × quatre parts du chauffage fossile passées aux PAC (0,
   25, 50 et 100 %, ``parts`` de ``hypotheses.yaml``), 10 années météo par résolution ;
2. **France isolée** (aucun échange) : les 30 années météo × deux parts (0 et 100 %) ;
3. **Sensibilités** (tout le fossile en PAC, voisins moyens, 30 années météo) : COP abaissé par grand froid,
   rendement des chaudières 0,85, tertiaire à 64 TWh (bloc ``sensibilites`` de ``hypotheses.yaml``) ; plus la TAC à
   ± 30 %, sans résolution ;
4. **Thermosensibilité nationale S** (sans PAC ajoutées) : la part chauffage de la demande native mise à l'échelle
   pour que S vaille 1,5 à 5,0 GW/°C (``s_grille``), 30 années météo, voisins au prix moyen et France isolée : le lien
   avec l'outil « parc bâti » du parcours, qui donne S pour un scénario de parc (rénovation, PAC, hybrides…).

Puis, pour chaque année météo, **le surcoût pour le système électrique** par rapport à « sans PAC », en deux
parts : l'**énergie** (coût d'exploitation en plus, et le combustible d'une turbine à combustion pour l'énergie qui
serait délestée) et la **puissance** (la capacité ferme qui manque, délestage maximal rendu unique par
``systeme_fr.peak_hook``, payée au prix annuel d'une TAC). En regard : le gaz et le fioul que les chaudières ne
brûlent plus (pas pour le levier S : seul l'outil sait quel vecteur perd sa chaleur). Et trois contrôles : la régression (validation croisée, un WS publié laissé de côté), la demande
reconstruite des 3 WS publiés contre celle du TYNDP, le prix moyen du modèle sans PAC contre le prix POMMES publié
pour les mêmes années météo (jeu ``etage1_tyndp2026``, contexte « nuage »).

    python C_thermosensibilite/grid.py            # ≈ 20 min sur un portable récent (HiGHS)
    python C_thermosensibilite/grid.py --rapide   # deux années météo, sans et avec PAC, ≈ 30 s : contrôle d'installation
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
from pommes_cases import systeme_fr as S
from pommes_cases.page import git_commit
from pommes_cases.results import write_results

PARTS = tuple(float(x) for x in M.H.value("parts"))
PARTS_ISOLEE = (0.0, max(PARTS))
S_GRILLE = tuple(float(x) for x in M.H.value("s_grille"))
# 63 résolutions au lieu des 30 du dépôt : levier S compris (Tranché du 23/11/2026, README du cas)
MAX_RESOLUTIONS = 63
PAR_RESOLUTION = 10
# Le WS central du TYNDP en 2035, et l'hiver le plus froid des 30 (température moyenne de janvier-février et décembre
# la plus basse ; WS042 a l'heure la plus froide, −10,6 °C)
EXTRAITS = ("WS037", "WS060")
PRIX_REF = ("etage1_tyndp2026", "nuage_gtyndp-d1000")
# Sensibilités (tout le fossile en PAC, voisins moyens, 30 années météo) : valeurs de hypotheses.yaml, bloc sensibilites.
# La TAC à ± 30 % ne demande pas de résolution : seul le coût de la puissance change.
SENSIBILITES = {"cop_froid": {"cop_m10": M.V("sens_cop_m10")},
                "rendement_085": {"rendement_chaudiere": M.V("sens_rendement_chaudiere")},
                "tertiaire_64": {"fossile_tertiaire": M.V("sens_fossile_tertiaire")}}


def synthese_sensibilites(df: pd.DataFrame) -> list[dict]:
    """Min, médiane, max sur les 30 années météo de chaque sensibilité (100 %, voisins moyens), et la TAC à ± 30 %."""
    base = df[(df.voisins == "moyens") & (df.part == max(PARTS))]
    lignes = {v: g for v, g in base.groupby("variante")}
    for nom, f in (("tac_moins30", 1 - M.V("sens_tac")), ("tac_plus30", 1 + M.V("sens_tac"))):
        g = lignes["base"].copy()
        g["surcout_puissance_meur"] = g.surcout_puissance_meur * f
        g["surcout_systeme_meur"] = g.surcout_energie_meur + g.surcout_puissance_meur
        g["systeme_par_mwh_pac"] = g.surcout_systeme_meur / g.pac_twh
        lignes[nom] = g
    out = []
    for nom in ("base", *SENSIBILITES, "tac_moins30", "tac_plus30"):
        g = lignes[nom]
        r = {"variante": nom}
        for c in ("pac_twh", "pac_pointe_gw", "pointe_manquante_gw", "surcout_energie_meur", "surcout_puissance_meur",
                  "surcout_systeme_meur", "systeme_par_mwh_pac", "combustible_evite_meur"):
            r |= {f"{c}_min": float(g[c].min()), f"{c}_med": float(g[c].median()), f"{c}_max": float(g[c].max())}
        out.append(r)
    return out


def famille(ws: list[str], parts, voisins: str, dec, norm, extraits=(), variante: str = "base", s_list=(None,)
            ) -> tuple[pd.DataFrame, list[dict], dict]:
    rows, solves, ext = [], [], {}
    for part in parts:
        for s in s_list:
            for k in range(0, len(ws), PAR_RESOLUTION):
                lot = ws[k:k + PAR_RESOLUTION]
                b, info, e = M.resoudre(lot, part, voisins, dec=dec, norm=norm, extraits=extraits,
                                        variante=SENSIBILITES.get(variante), s_cible=s)
                rows.append(b.assign(variante=variante))
                cle = f"{part:g}" if s is None else f"S{s:g}"
                ext.update({f"{w}|{cle}": v for w, v in e.items()})
                sfx = "" if variante == "base" else f"_{variante}"
                solves.append({"id": f"{voisins}_{cle}{sfx}_{k // PAR_RESOLUTION + 1}", **info})
                print(f"{voisins}, PAC {part:.0%}, {variante}, S {'-' if s is None else s}, {lot[0]}…{lot[-1]} : "
                      f"{info['resolution_s']:.0f} s ({info['variables'] / 1e6:.1f} M variables)", flush=True)
    return pd.concat(rows, ignore_index=True), solves, ext


def synthese_s(df: pd.DataFrame) -> list[dict]:
    """Levier S : min, médiane, max sur les 30 années météo de chaque (voisins, S), la demande TYNDP 2035 telle quelle
    comprise (à son S médian), puis les pentes locales entre deux S voisins de la grille (M€/an et GW de capacité
    manquante par GW/°C, année par année ; médiane et max sur les années) : le surcoût est convexe en S."""
    out = []
    g0 = df[df.s_cible.isna() & (df.part == 0)]
    for v, gv in df[df.s_cible.notna()].groupby("voisins"):
        gv = pd.concat([gv, g0[g0.voisins == v].assign(s_cible=lambda x: x.thermosensibilite.median())])
        for s, g in gv.groupby("s_cible"):
            r = {"voisins": v, "s_cible": float(s), "k_chauffage": float(g.k_chauffage.iloc[0])}
            for c in ("thermosensibilite", "pointe_demande_gw", "pointe_manquante_gw", "surcout_energie_meur",
                      "surcout_puissance_meur", "surcout_systeme_meur", "defaillance_max_gw"):
                r |= {f"{c}_min": float(g[c].min()), f"{c}_med": float(g[c].median()), f"{c}_max": float(g[c].max())}
            out.append(r)
        piv = {c: gv.pivot_table(index="ws", columns="s_cible", values=c)
               for c in ("surcout_systeme_meur", "pointe_manquante_gw")}
        s = piv["surcout_systeme_meur"].columns.to_numpy()
        segments = []
        for i in range(len(s) - 1):
            seg = {"de": float(s[i]), "a": float(s[i + 1])}
            for c, p in piv.items():
                d = (p.iloc[:, i + 1] - p.iloc[:, i]) / (s[i + 1] - s[i])
                seg |= {f"pente_{c}_med": float(d.median()), f"pente_{c}_max": float(d.max())}
            segments.append(seg)
        out.append({"voisins": v, "s_cible": None, "segments": segments})
    return out


def surcout(df: pd.DataFrame) -> pd.DataFrame:
    """Surcoût pour le système électrique de chaque ligne, par rapport à la même année météo sans PAC (M€/an).

    Énergie : coût d'exploitation en plus (hors délestage) + l'énergie délestée en plus, servie par une TAC à son coût
    variable. Puissance : la capacité ferme qui manque en plus (délestage maximal, unique) × coût annuel d'une TAC.
    En regard : le combustible que les chaudières ne brûlent plus (``combustible_evite_meur``).
    """
    df = df.copy()
    df["s_cible"] = df.s_cible.astype(float)  # None (levier PAC) → NaN
    df["cout_exploitation_meur"] = df.cout_systeme_meur - df.defaillance_gwh * M.V("defaillance") / 1000
    ref = df[(df.part == 0) & df.s_cible.isna() & (df.variante == "base")].set_index(["voisins", "ws"])
    r = ref.loc[list(zip(df.voisins, df.ws))].reset_index(drop=True)
    df["surcout_exploitation_meur"] = df.cout_exploitation_meur.to_numpy() - r.cout_exploitation_meur.to_numpy()
    df["pointe_manquante_gw"] = (df.defaillance_max_gw.to_numpy() - r.defaillance_max_gw.to_numpy()).clip(0)
    df["energie_manquante_gwh"] = (df.defaillance_gwh.to_numpy() - r.defaillance_gwh.to_numpy()).clip(0)
    df["surcout_energie_meur"] = df.surcout_exploitation_meur + df.energie_manquante_gwh * M.cout_variable_tac() / 1000
    df["surcout_puissance_meur"] = df.pointe_manquante_gw * M.cout_tac()
    df["surcout_systeme_meur"] = df.surcout_energie_meur + df.surcout_puissance_meur
    df["pointe_manquante_gw"] = df.pointe_manquante_gw.where(df.s_cible.isna(), df.defaillance_max_gw.to_numpy()
                                                            - r.defaillance_max_gw.to_numpy())  # S < S_TYNDP : négative
    df["surcout_puissance_meur"] = df.pointe_manquante_gw * M.cout_tac()
    df["energie_manquante_gwh"] = df.energie_manquante_gwh.where(df.s_cible.isna(), df.defaillance_gwh.to_numpy()
                                                                 - r.defaillance_gwh.to_numpy())
    df["surcout_energie_meur"] = df.surcout_exploitation_meur + df.energie_manquante_gwh * M.cout_variable_tac() / 1000
    df["surcout_systeme_meur"] = df.surcout_energie_meur + df.surcout_puissance_meur
    pac = df.pac_twh.replace(0, np.nan)
    for c in ("systeme", "energie", "puissance"):  # M€/TWh = €/MWh de PAC
        df[f"{c}_par_mwh_pac"] = df[f"surcout_{c}_meur"] / pac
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
    return {"validation": val, "prix_reference": ref, "validation_croisee": M.validation_croisee(),
            "regression": {"r2": dec.r2, "rmse_gw": dec.rmse_mw / 1e3,
                           "gradient_gw_par_degre": -dec.gradient(M.temperature(M.ANNEE, "WS037")) / 1e3,
                           "tau_h": M.V("tau"), "seuil": M.V("seuil_chauffage")}}


def main(rapide: bool = False) -> None:
    logging.disable(logging.WARNING)  # pommes signale chaque paramètre laissé à sa valeur par défaut
    t0 = time.perf_counter()
    commit = git_commit(M.ICI)  # au départ : une autre session peut commiter pendant la grille
    dec = M.decomposition()
    norm = M.normalisation(dec)
    ws = list(EXTRAITS) if rapide else M.tous_les_ws()
    a, s1, ext = famille(ws, (0.0, 1.0) if rapide else PARTS, "moyens", dec, norm, EXTRAITS)
    tables = [a]
    s_s = []
    for v in ("moyens",) if rapide else ("moyens", "isolee"):
        c, s3, e = famille(ws, (0.0,), v, dec, norm, EXTRAITS if v == "moyens" else (),
                           s_list=(max(S_GRILLE),) if rapide else S_GRILLE)
        tables.append(c)
        s_s += s3
        ext.update(e)
    s2 = []
    if not rapide:
        b, s2, _ = famille(ws, PARTS_ISOLEE, "isolee", dec, norm)
        tables.append(b)
        for v in SENSIBILITES:
            c, s3, _ = famille(ws, (max(PARTS),), "moyens", dec, norm, variante=v)
            tables.append(c)
            s2 += s3
    df = surcout(pd.concat(tables, ignore_index=True))
    sens = synthese_sensibilites(df) if not rapide else []
    syn_s = synthese_s(df[df.variante == "base"])
    df_sens, df = df[df.variante != "base"], df[df.variante == "base"]
    out = M.ICI / ("results_rapide.json" if rapide else "results.json")
    cols = [c for c in df.columns if c not in ("year_op", "annee", "meteo")]
    write_results(out, {"ws": df[cols].to_dict("records"), "ws_sensibilites": df_sens[cols].to_dict("records"),
                        "sensibilites": sens, "synthese_s": syn_s, "extraits": [{"cle": k, **v} for k, v in ext.items()],
                        **controles(dec)},
                  s1 + s2 + s_s, max_solves=MAX_RESOLUTIONS, commit=commit, solveur="HiGHS", rapide=rapide, annee=M.ANNEE,
                  chaleur_fossile_twh=M.chaleur_fossile_twh(), cout_tac=M.cout_tac(), cout_variable_tac=M.cout_variable_tac(),
                  prix_combustible_evite=M.combustible_evite_meur(1.0)[1] / M.combustible_evite_meur(1.0)[0],
                  versions={"pommes": version("pommes"), "pommes_craft": version("pommes_craft"),
                            "linopy": version("linopy"), "highspy": version("highspy")},
                  jeux={j: {"titre": prices.price_sets()[j].meta.get("titre"), "licence": prices.price_sets()[j].meta.get("licence"),
                            "attribution": prices.price_sets()[j].meta.get("attribution")} for j in ("tyndp2026", PRIX_REF[0])},
                  empreintes={f: hashlib.sha256((M.REPO / f).read_bytes()).hexdigest()[:12]
                              for f in ("C_thermosensibilite/model.py", "C_thermosensibilite/grid.py",
                                        "C_thermosensibilite/hypotheses.yaml", "pommes_cases/systeme_fr.py")})
    print(f"{out.name} : {len(s1) + len(s2) + len(s_s)} résolutions, {time.perf_counter() - t0:.0f} s")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--rapide", action="store_true", help="deux années météo seulement (contrôle d'installation)")
    sys.exit(main(ap.parse_args().rapide))
