"""Cas L — la grille : toutes les résolutions dont la page et le notebook ont besoin → ``results.json``.

Deux familles, 29 résolutions :

1. **La France de 2035** : 0 GW, puis 2, 4, 8 et 12 GW moyens d'industrie (``tailles``) dans chacune des cinq
   configurations (ruban, électrolyse + réservoir, électrolyse à demande annuelle, chaudière hybride, chaudière +
   stockage), les trois années météo publiées empilées dans chaque résolution (21) ; puis 0 GW et les cinq
   configurations à 8 GW avec des échanges quatre fois moins profonds (``pente_forte``, 6) ;
2. **Preneur de prix** : les quatre blocs flexibles, 1 GW moyen, face au prix que le modèle calcule à 0 GW (trois
   années météo), au prix publié du TYNDP 2026 NT+ 2035 (trois années météo) et aux séries centrales 2030 et 2040 des
   quatre jeux publiés, en deux résolutions : la valeur du premier MW flexible.

Valeur de la flexibilité : coût du système avec le ruban, moins coût avec la configuration, même année météo, même
taille, même pente (``gain_meur``) ; rapportée au MWh du ruban (``gain_eur_mwh``), au kW électrique installé
(``gain_eur_kw``) ; le coût des équipements de la flexibilité (``cout_flex_meur``, annuités) en regard.

    python L_industrie_flexible/grid.py            # ≈ 5 min sur un portable récent (HiGHS)
    python L_industrie_flexible/grid.py --rapide   # 0 GW, ruban et électrolyse + réservoir à 8 GW : ≈ 40 s
    python L_industrie_flexible/grid.py --plancher 0.5               # nucléaire ≥ 50 % du disponible → results_plancher50.json
    python L_industrie_flexible/grid.py --plancher 0.7 --rampe 0.1   # → results_plancher70_rampe10.json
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

TAILLES = tuple(float(x) for x in M.H.value("tailles"))
TAILLE_PENTE = M.V("taille_pente_forte")
JEUX = ["tyndp2024", "tyndp2026", "etage1_tyndp2026", "fos_sur_mer"]


def central(jeu: str, annee: int) -> tuple[str, str] | None:
    """(scénario, année météo) de la série centrale d'un jeu (``prices.CENTRAL``), comme les cas B et E."""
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


def valeurs(df: pd.DataFrame) -> pd.DataFrame:
    """Valeur de chaque configuration contre le ruban de même taille, même année météo, même pente."""
    cle = ["ws", "gw", "pente"]
    gaz = M.cout_vapeur_gaz()
    df["facture_ind_eur_mwh"] = [  # ce que l'industrie paie son énergie, par MWh du ruban (gaz et CO₂ compris)
        (r.prix_paye_ind * r.ind_twh + gaz * r.gaz_chaudiere_twh) / (r.gw * M.N / 1e3) if r.gw > 0 else None
        for r in df.itertuples()]
    ref = df[df.config == "rigide"].set_index(cle)
    for k in ("gain_meur", "gain_eur_mwh", "gain_eur_kw", "cout_flex_meur", "cout_flex_eur_mwh", "net_meur",
              "economie_facture_eur_mwh", "delta_prix_moyen", "delta_heures_bas", "delta_co2_mt", "delta_electrolyse_tyndp_twh",
              "cout_reseau_cu_eur_mwh", "cout_reseau_lu_eur_mwh", "net_reseau_cu_meur", "net_reseau_lu_meur"):
        df[k] = None
    for i in df.index[(df.config != "rigide") & (df.gw > 0)]:
        k = tuple(df.loc[i, cle])
        if k not in ref.index:
            continue
        r, gw, cfg = ref.loc[k], df.loc[i, "gw"], df.loc[i, "config"]
        g = r.cout_objectif_meur - df.loc[i, "cout_objectif_meur"]
        cf = M.cout_flexibilite(cfg, gw, df.loc[i, "tampon_gwh_h2"] * 1e3)["total"]
        mwh = gw * 1000 * M.N
        df.loc[i, ["gain_meur", "gain_eur_mwh", "gain_eur_kw", "cout_flex_meur", "cout_flex_eur_mwh", "net_meur"]] = [
            g, g * 1e6 / mwh, g * 1e6 / (M.puissance_electrique(cfg, gw) * 1000), cf, cf * 1e6 / mwh, g - cf]
        df.loc[i, "economie_facture_eur_mwh"] = r.facture_ind_eur_mwh - df.loc[i, "facture_ind_eur_mwh"]
        df.loc[i, "delta_prix_moyen"] = df.loc[i, "prix_moyen"] - r.prix_moyen
        df.loc[i, "delta_heures_bas"] = df.loc[i, "heures_prix_bas"] - r.heures_prix_bas
        df.loc[i, "delta_co2_mt"] = df.loc[i, "co2_total_mt"] - r.co2_total_mt
        df.loc[i, "delta_electrolyse_tyndp_twh"] = df.loc[i, "electrolyse_twh"] - r.electrolyse_twh
        # part puissance du tarif de réseau sur la pointe en plus du ruban (hors objectif : pas besoin de résoudre)
        for nom, tarif in zip(("cu", "lu"), M.TURPE):
            cr = M.cout_reseau(cfg, gw, df.loc[i, "ind_pointe_gw"] * 1000, tarif)
            df.loc[i, f"cout_reseau_{nom}_eur_mwh"] = cr * 1e6 / mwh
            df.loc[i, f"net_reseau_{nom}_meur"] = g - cf - cr
    return df


def couts_flexibilite(df: pd.DataFrame, tailles) -> dict[str, dict[str, dict[str, float]]]:
    """Coût annuel des équipements de chaque configuration flexible à chaque taille (M€/an, ``model.cout_flexibilite``),
    la cavité de l'électrolyse annuelle à la taille du tampon que la solution demande (moyenne des trois années météo,
    pente centrale) : le même chiffre que ``cout_flex_meur`` de la table ``france``, en moyenne."""
    out: dict[str, dict[str, dict[str, float]]] = {}
    for c in M.FLEXIBLES:
        out[c] = {}
        for g in tailles:
            d = df[(df.config == c) & (df.gw == g) & (df.pente == M.PENTE)]
            if d.empty:
                continue
            out[c][f"{g:g}"] = M.cout_flexibilite(c, g, float(d.tampon_gwh_h2.mean()) * 1e3)
    return out


PRIX_0GW: dict[str, np.ndarray] = {}  # prix horaire du modèle à 0 GW, pente calée, par année météo


def famille_france(tailles, configs, pente: float, zero: bool = True, nuc: dict | None = None) -> tuple[pd.DataFrame, list[dict]]:
    """``nuc`` : ``{"plancher": …, "rampe": …}``, les contraintes du nucléaire passées à ``M.france`` (aucune par défaut)."""
    nuc = nuc or {}
    rows, solves = [], []
    points = ([("rigide", 0.0)] if zero else []) + [(c, g) for g in tailles for c in configs]
    for cfg, gw in points:
        if gw == 0 and pente == M.PENTE:
            b, t, s = M.france(cfg, gw, pente=pente, horaires=True, **nuc)
            PRIX_0GW.update({b.ws[i]: s[y]["prix"] for i, y in enumerate(sorted(s))})
        else:
            b, t = M.france(cfg, gw, pente=pente, **nuc)
        rows.append(b.drop(columns=["annee", "meteo", "year_op"]))
        nom = "zero" if gw == 0 else cfg
        solves.append({"id": f"france_{gw:g}_{nom}_pente{pente:g}", **t})
        print(f"France {M.ANNEE}, {gw:g} GW, {nom}, pente {pente:g} : {t['resolution_s']:.0f} s", flush=True)
    return pd.concat(rows, ignore_index=True), solves


def famille_prix(rapide: bool) -> tuple[pd.DataFrame, list[dict]]:
    """Les blocs flexibles preneurs de prix (1 GW moyen) : prix du modèle à 0 GW (``PRIX_0GW``), prix publiés."""
    lots = [{}]
    for w, p in PRIX_0GW.items():
        lots[0][f"modele|0 GW|{M.ANNEE}|{w}"] = p
        lots[0][f"tyndp2026|NT+|{M.ANNEE}|{w}"] = prices.load_prices("tyndp2026", "NT+", "FR", M.ANNEE, w)["import_price"].to_numpy()
    if not rapide:
        lots.append({})
        for jeu in JEUX:
            for annee in (2030, 2040):
                c = central(jeu, annee)
                if c:
                    lots[1][f"{jeu}|{c[0]}|{annee}|{c[1]}"] = prices.load_prices(jeu, c[0], "FR", annee, c[1])["import_price"].to_numpy()
    rows, solves = [], []
    for i, lot in enumerate(lots, start=1):
        df, t = M.preneur_de_prix(lot)
        for r in df.to_dict("records"):
            jeu, sc, an_, me = r.pop("serie").split("|")
            rows.append({"jeu": jeu, "scenario": sc, "annee": int(an_), "meteo": me, **r})
        solves.append({"id": f"prix_{i}", "series": len(lot), **t})
        print(f"preneur de prix, lot {i} : {len(lot)} séries, {t['resolution_s']:.0f} s", flush=True)
    return pd.DataFrame(rows), solves


def nom_sortie(rapide: bool, plancher: float, rampe: float | None) -> str:
    """``results.json`` sans contrainte du nucléaire (la référence) ; sinon un nom qui les porte, pour ne pas l'écraser,
    par exemple ``results_plancher50.json``, ``results_plancher70_rampe10.json``."""
    suffixe = (f"_plancher{plancher * 100:g}" if plancher > 0 else "") + (f"_rampe{rampe * 100:g}" if rampe is not None else "")
    return f"results{'_rapide' if rapide else ''}{suffixe}.json"


def main(rapide: bool = False, plancher: float = 0.0, rampe: float | None = None) -> None:
    logging.disable(logging.WARNING)  # pommes signale chaque paramètre laissé à sa valeur par défaut
    t0 = time.perf_counter()
    nuc = {"plancher": plancher, "rampe": rampe}
    if rapide:
        fr, s1 = famille_france((TAILLE_PENTE,), ("rigide", "electrolyse_reservoir"), M.PENTE, nuc=nuc)
    else:
        fr, s1 = famille_france(TAILLES, M.CONFIGS, M.PENTE, nuc=nuc)
        fr2, s1b = famille_france((TAILLE_PENTE,), M.CONFIGS, M.PENTE_FORTE, nuc=nuc)
        fr, s1 = pd.concat([fr, fr2], ignore_index=True), s1 + s1b
    fr = valeurs(fr)
    prix, s2 = famille_prix(rapide)
    out = M.ICI / nom_sortie(rapide, plancher, rampe)
    jeux = prices.price_sets()
    write_results(out, {"france": fr.to_dict("records"), "prix": prix.to_dict("records")}, s1 + s2,
                  solveur="HiGHS", rapide=rapide, annee=M.ANNEE, prix_bas=M.PRIX_BAS, pente=M.PENTE,
                  pente_forte=M.PENTE_FORTE, plancher_nucleaire=plancher, rampe_nucleaire=rampe,
                  surdimensionnement=M.K, cout_vapeur_gaz=M.cout_vapeur_gaz(),
                  cout_flexibilite=couts_flexibilite(fr, TAILLES if not rapide else (TAILLE_PENTE,)),
                  versions={"pommes": version("pommes"), "pommes_craft": version("pommes_craft"),
                            "linopy": version("linopy"), "highspy": version("highspy")},
                  jeux={j: {"titre": jeux[j].meta.get("titre"), "licence": jeux[j].meta.get("licence"),
                            "attribution": jeux[j].meta.get("attribution"), "sha256": jeux[j].sha256[:12]} for j in JEUX},
                  empreintes={f: hashlib.sha256((M.ICI / f).read_bytes()).hexdigest()[:12]
                              for f in ("model.py", "grid.py", "hypotheses.yaml")})
    print(f"{out.name} : {len(s1) + len(s2)} résolutions, {time.perf_counter() - t0:.0f} s")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--rapide", action="store_true", help="0 GW, ruban et électrolyse + réservoir à 8 GW (contrôle d'installation)")
    ap.add_argument("--plancher", type=float, default=0.0,
                    help="production minimale du nucléaire, en part de la puissance disponible (ex. 0.5) ; 0 : aucune")
    ap.add_argument("--rampe", type=float, default=None,
                    help="variation maximale du nucléaire en une heure, en part de la capacité (ex. 0.1) ; absente : aucune")
    a = ap.parse_args()
    sys.exit(main(a.rapide, a.plancher, a.rampe))
