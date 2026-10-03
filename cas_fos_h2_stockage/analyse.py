"""Des résultats aux chiffres : tables agrégées (moyenne et étendue des 11 années climatiques) et `chiffres.json`.

Deux sources, gardées distinctes partout :
* « pommes » — la modélisation pommes de Fos sans aciérie (`data/pommes_fos_sans_acierie.csv`) : la référence ;
* « réduit » — le modèle réduit de ce dossier (`results/grille_*.parquet`, `grille.py`) : il redonne pommes aux
  mêmes points et remplit les trous (CAPEX continu, volume d'hydrogène, plafond de la cavité, prix du gaz).

Conventions. Valeur de la cavité = coût du hub sans cavité − coût avec, cavité payée, à hydrogène servi égal.
Coût d'une obligation = coût du hub sous obligation − coût du hub libre (même CAPEX, même année, cavité disponible
si elle vaut quelque chose : le système libre est l'optimum taxe comprise). « Hors taxe » : la taxe carbone
(100 €/t) est retirée du coût, c'est un transfert ; c'est le coût pour la collectivité.

Usage : `python analyse.py` → `results/chiffres.json`, `results/table_*.csv`.
"""
from __future__ import annotations

import json

import numpy as np
import pandas as pd

import fos_case as fc

RES = fc.ICI / "results"
CLES_POMMES = ["niveau_capex", "obligation", "gaz_eur_mwh", "demande_europe", "annee"]


def _etendue(df: pd.DataFrame, par: list[str], col: str) -> pd.DataFrame:
    """Moyenne, minimum et maximum de `col` sur les années climatiques, et le nombre d'années."""
    g = df.groupby(par)[col]
    return pd.DataFrame({"moyenne": g.mean(), "min": g.min(), "max": g.max(), "n_annees": g.size()}).reset_index()


# ------------------------------------------------------------------------------------------- pommes
def valeur_pommes() -> pd.DataFrame:
    """Valeur de la cavité de Manosque dans la modélisation pommes : une ligne par jeu (année comprise)."""
    R = fc.pommes()
    R = R[R.taxe_eur_t == 100]
    sans = R[R.stockage == "no_storage"].set_index(CLES_POMMES)
    avec = R[R.stockage == "manosque"].set_index(CLES_POMMES)
    j = sans.join(avec, lsuffix="_sans", rsuffix="_avec", how="inner").reset_index()
    servi_kg = j.h2_served_mwh_sans * fc.KG_PAR_MWH
    out = j[CLES_POMMES].copy()
    out["capex_eur_kw"] = out.niveau_capex.map(lambda n: fc.NIVEAUX[n][0])
    out["valeur_eur_kg"] = (j.annualised_totex_eur_sans - j.annualised_totex_eur_avec) / servi_kg
    out["valeur_meur_an"] = (j.annualised_totex_eur_sans - j.annualised_totex_eur_avec) / 1e6
    out["cout_h2_el_sans_eur_kg"] = j["filiere_lcoh_eur_per_mwh_h2::vert_sans"] / fc.KG_PAR_MWH
    out["part_cout"] = out.valeur_eur_kg / out.cout_h2_el_sans_eur_kg
    out["cavite_gwh"] = j["energy_capacity::salt_cavern_manosque_avec"] / 1e3
    return out


def obligation_pommes() -> pd.DataFrame:
    """Coût de l'obligation dans la modélisation pommes (gaz 30 €/MWh, 100 €/t) : une ligne par jeu."""
    R = fc.pommes()
    R = R[(R.taxe_eur_t == 100) & (R.gaz_eur_mwh == 30) & (R.demande_europe == 1000)
          & R.stockage.isin(["no_storage", "manosque"])].copy()
    # les obligations résolues sur les onze années seulement (50 % et 80 % ne l'ont été que sur 2009)
    n = R.groupby(["niveau_capex", "stockage", "obligation"]).annee.transform("size")
    R = R[n == 11]
    R["cout_meur_an"] = R.annualised_totex_eur / 1e6
    R["cout_hors_taxe_meur_an"] = (R.annualised_totex_eur - R["cost::carbone"]) / 1e6
    R["emissions_kt"] = R.emissions_tco2 / 1e3
    libre = (R[R.obligation == 0].sort_values("cout_meur_an").groupby(["niveau_capex", "annee"]).first()
             [["cout_meur_an", "cout_hors_taxe_meur_an", "emissions_kt"]].add_suffix("_libre"))
    R = R.join(libre, on=["niveau_capex", "annee"])
    R["surcout_meur_an"] = R.cout_meur_an - R.cout_meur_an_libre
    R["surcout_hors_taxe_meur_an"] = R.cout_hors_taxe_meur_an - R.cout_hors_taxe_meur_an_libre
    R["evite_kt"] = R.emissions_kt_libre - R.emissions_kt
    R["avec_cavite"] = R.stockage == "manosque"
    R["part_electrolytique"] = R["part_produite::electrolysis_alkaline"]
    return R[["niveau_capex", "avec_cavite", "obligation", "annee", "surcout_meur_an", "surcout_hors_taxe_meur_an",
              "evite_kt", "emissions_kt", "part_electrolytique", "power_capacity::electrolysis_alkaline"]]


# ------------------------------------------------------------------------------------------- modèle réduit
def grille(nom: str) -> pd.DataFrame:
    return pd.read_parquet(RES / f"grille_{nom}.parquet")


def obligation_reduit() -> pd.DataFrame:
    """Coût de l'obligation dans le modèle réduit, même convention que `obligation_pommes`, trois prix du gaz."""
    G = grille("hybride").rename(columns={"niveau": "niveau_capex", "part_min": "obligation"})
    k = ["niveau_capex", "gaz", "annee"]
    libre = (G[G.obligation == 0].sort_values("cout_meur_an").groupby(k).first()
             [["cout_meur_an", "cout_hors_taxe_meur_an", "emissions_kt"]].add_suffix("_libre"))
    G = G.join(libre, on=k)
    G["surcout_meur_an"] = G.cout_meur_an - G.cout_meur_an_libre
    G["surcout_hors_taxe_meur_an"] = G.cout_hors_taxe_meur_an - G.cout_hors_taxe_meur_an_libre
    G["evite_kt"] = G.emissions_kt_libre - G.emissions_kt
    return G


def marches(df: pd.DataFrame, par: list[str]) -> pd.DataFrame:
    """Coût d'abattement de chaque marche d'obligation (€/tCO2), sur les MOYENNES des années (rapport de moyennes)."""
    m = df.groupby(par + ["obligation"])[["surcout_hors_taxe_meur_an", "evite_kt"]].mean().reset_index()
    m = m.sort_values(par + ["obligation"])
    d = m.groupby(par)[["surcout_hors_taxe_meur_an", "evite_kt"]].diff()
    m["marche_meur_an"] = d.surcout_hors_taxe_meur_an
    m["marche_evite_kt"] = d.evite_kt
    m["abattement_marginal_eur_t"] = np.where(d.evite_kt > 1.0, d.surcout_hors_taxe_meur_an * 1e3 / d.evite_kt, np.nan)
    m["abattement_moyen_eur_t"] = np.where(m.evite_kt > 1.0, m.surcout_hors_taxe_meur_an * 1e3 / m.evite_kt, np.nan)
    return m


# ------------------------------------------------------------------------------------------- chiffres
def _r(x: float, n: int = 2) -> float:
    return float(round(float(x), n))


def _arrondi(m: pd.DataFrame) -> pd.DataFrame:
    """Arrondit les grandeurs, pas les axes (une obligation de 0,8647 reste 0,8647)."""
    cols = [c for c in m.columns if c.endswith(("_meur_an", "_kt", "_eur_t"))]
    return m.assign(**{c: m[c].round(1) for c in cols})


def chiffres() -> dict:
    """Les chiffres cités par les posts, chacun avec son périmètre (tous : Fos sans aciérie, 83,5 kt/an d'H2)."""
    V = valeur_pommes()
    v100 = V[(V.obligation == 1) & (V.demande_europe == 1000)]
    c = {"perimetre": "Fos sans aciérie, 83,5 kt/an d'H2 ; parc électrique européen 2030, 11 années climatiques "
                      "1983-2014 (moyenne ; étendue entre années) ; taxe carbone 100 €/t ; cavité de Manosque "
                      "plafonnée à 200 GWh ; modélisation pommes"}
    post1 = {}
    for niv in fc.NIVEAUX:
        for g in (15, 30, 65):
            s = v100[(v100.niveau_capex == niv) & (v100.gaz_eur_mwh == g)]
            if len(s):
                post1[f"valeur_100pct_{int(fc.NIVEAUX[niv][0])}_gaz{g}"] = {
                    "eur_kg": _r(s.valeur_eur_kg.mean()), "eur_kg_min": _r(s.valeur_eur_kg.min()),
                    "eur_kg_max": _r(s.valeur_eur_kg.max()), "part_cout": _r(s.part_cout.mean(), 3),
                    "meur_an": _r(s.valeur_meur_an.mean(), 1), "cout_h2_el_sans_eur_kg": _r(s.cout_h2_el_sans_eur_kg.mean()),
                    "n_annees": int(len(s))}
    libre = V[(V.obligation == 0) & (V.gaz_eur_mwh == 30) & (V.demande_europe == 1000)]
    for niv in fc.NIVEAUX:
        s = libre[libre.niveau_capex == niv]
        post1[f"valeur_sans_obligation_{int(fc.NIVEAUX[niv][0])}_gaz30"] = {
            "eur_kg": _r(s.valeur_eur_kg.mean()), "meur_an": _r(s.valeur_meur_an.mean(), 1), "n_annees": int(len(s))}
    c["post1"] = post1

    O = obligation_pommes()
    post2 = {}
    for niv in fc.NIVEAUX:
        for cav in (False, True):
            s = O[(O.niveau_capex == niv) & (O.avec_cavite == cav)]
            for ob in sorted(s.obligation.unique()):
                t = s[s.obligation == ob]
                post2[f"{int(fc.NIVEAUX[niv][0])}_{'avec' if cav else 'sans'}_cavite_{int(round(ob * 100))}pct"] = {
                    "surcout_hors_taxe_meur_an": _r(t.surcout_hors_taxe_meur_an.mean(), 1),
                    "min": _r(t.surcout_hors_taxe_meur_an.min(), 1), "max": _r(t.surcout_hors_taxe_meur_an.max(), 1),
                    "surcout_ttc_meur_an": _r(t.surcout_meur_an.mean(), 1), "evite_kt": _r(t.evite_kt.mean(), 0),
                    "abattement_moyen_eur_t": _r(t.surcout_hors_taxe_meur_an.mean() * 1e3 / t.evite_kt.mean(), 0)
                    if t.evite_kt.mean() > 1 else None,
                    "surcout_ht_eur_kg": _r(t.surcout_hors_taxe_meur_an.mean() * 1e6 / (fc.kt_par_an(fc.DEMANDE_FOS_MW) * 1e6), 2)}
    c["post2_pommes"] = post2
    m = marches(O, ["niveau_capex", "avec_cavite"])
    c["post2_marches_pommes"] = _arrondi(m).to_dict("records")
    return c


def donnees_posts() -> dict[str, pd.DataFrame]:
    """Les CSV agrégés joints aux posts (moyenne, minimum, maximum sur les 11 années climatiques)."""
    def agr(df, par, cols):
        g = df.groupby(par)[cols].agg(["mean", "min", "max"])
        g.columns = [f"{c}_{s.replace('mean', 'moyenne')}" for c, s in g.columns]
        return g.reset_index().round(4)
    V = valeur_pommes()
    V = V[V.obligation.isin([0.0, 1.0]) & (V.demande_europe == 1000)]
    out = {"donnees_valeur_stockage_pommes.csv":
           agr(V, ["capex_eur_kw", "gaz_eur_mwh", "obligation"], ["valeur_eur_kg", "part_cout", "valeur_meur_an"])}
    O = obligation_pommes()
    out["donnees_non_hybridation_pommes.csv"] = agr(
        O, ["niveau_capex", "avec_cavite", "obligation"], ["surcout_hors_taxe_meur_an", "surcout_meur_an", "evite_kt"])
    if (RES / "grille_stockage.parquet").exists():
        out["donnees_valeur_stockage_modele_reduit.csv"] = agr(
            grille("stockage"), ["capex", "gaz", "demande_kt", "volume_max_gwh"], ["valeur_eur_par_kg", "part_cout"])
    if (RES / "grille_hybride.parquet").exists():
        out["donnees_non_hybridation_modele_reduit.csv"] = agr(
            obligation_reduit(), ["niveau_capex", "gaz", "avec_cavite", "obligation"],
            ["surcout_hors_taxe_meur_an", "surcout_meur_an", "evite_kt"])
    return out


def main() -> None:
    RES.mkdir(exist_ok=True)
    valeur_pommes().to_csv(RES / "table_valeur_pommes.csv", index=False)
    obligation_pommes().to_csv(RES / "table_obligation_pommes.csv", index=False)
    c = chiffres()
    if (RES / "grille_hybride.parquet").exists():
        G = obligation_reduit()
        G.to_csv(RES / "table_obligation_reduit.csv", index=False)
        c["post2_marches_reduit"] = _arrondi(marches(G, ["niveau_capex", "gaz", "avec_cavite"])).to_dict("records")
    for nom, df in donnees_posts().items():
        df.to_csv(RES / nom, index=False)
    (RES / "chiffres.json").write_text(json.dumps(c, indent=1, ensure_ascii=False) + "\n")
    print(json.dumps({k: v for k, v in c.items() if k in ("post1",)}, indent=1, ensure_ascii=False))


if __name__ == "__main__":
    main()
