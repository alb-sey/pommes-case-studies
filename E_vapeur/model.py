"""Cas E — Vapeur à 180 °C : électrifier, garder le gaz, ou les deux ? Le modèle.

Une usine archétype produit sa vapeur avec une chaudière à gaz qui arrive en fin de vie. Cinq façons de la
remplacer, chacune dimensionnée par pommes au moindre coût annuel (annuités + exploitation + achats d'énergie) :

========================  =============================================================
``gaz``                   une chaudière à gaz neuve
``electrique``            une chaudière électrique
``electrique_stockage``   une chaudière électrique et un stockage de chaleur
``hybride``               les deux chaudières : à chaque heure, la moins chère
``hybride_stockage``      les deux chaudières et le stockage
========================  =============================================================

L'électricité s'achète au prix horaire d'une série française d'un jeu de prix (``data/prix/``) ; le gaz au prix du
scénario qui a produit cette série, plus le CO₂ (:func:`pommes_cases.combustibles.gaz_et_co2`). Chaque configuration
est un site pommes indépendant (:func:`pommes_cases.blocks.site_model`) : une résolution en contient plusieurs.
Périmètre et sources : ``hypotheses.yaml``.
"""

from __future__ import annotations

import sys
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
import pandas as pd

ICI = Path(__file__).resolve().parent
REPO = ICI.parent
sys.path.insert(0, str(REPO))
from pommes_cases import prices  # noqa: E402
from pommes_cases.blocks import N_HOURS, site_costs, site_model  # noqa: E402
from pommes_cases.combustibles import gaz_et_co2  # noqa: E402
from pommes_cases.hypotheses import load_hypotheses  # noqa: E402
from pommes_cases.solve import solve_with_extra_constraints  # noqa: E402
from pommes_craft import ConversionTechnology, StorageTechnology  # noqa: E402

H = load_hypotheses(ICI / "hypotheses.yaml")
V = lambda k: float(H.value(k))  # noqa: E731
VAPEUR = "vapeur"
CONFIGS = {
    "gaz": ("chaudiere_gaz",),
    "electrique": ("chaudiere_elec",),
    "electrique_stockage": ("chaudiere_elec", "stockage"),
    "hybride": ("chaudiere_gaz", "chaudiere_elec"),
    "hybride_stockage": ("chaudiere_gaz", "chaudiere_elec", "stockage"),
}


# --------------------------------------------------------------------------- données


def demande() -> np.ndarray:
    """Vapeur appelée heure par heure (MW) : deux postes de 8 h, tous les jours, 7 300 MWh/an."""
    h = np.arange(N_HOURS) % 24
    debut, duree = int(V("debut_poste")), int(V("duree_postes"))
    actif = (h >= debut) & (h < debut + duree)
    return np.where(actif, V("demande_annuelle") / actif.sum(), 0.0)


@dataclass(frozen=True)
class Serie:
    """Une série de prix français d'un jeu : ``jeu, scenario, annee, meteo`` (comme ``load_prices``)."""

    jeu: str
    scenario: str
    annee: int
    meteo: str | None = None

    @property
    def label(self) -> str:
        return f"{self.jeu}|{self.scenario}|{self.annee}|{self.meteo}"

    def prix(self) -> np.ndarray:
        return prices.load_prices(self.jeu, self.scenario, "FR", self.annee, self.meteo)["import_price"].to_numpy()


def central(jeu: str, annee: int) -> Serie:
    """La série centrale d'un jeu (``prices.CENTRAL``), avec son année météo."""
    c = prices.CENTRAL[jeu]
    sc, meteo = c[annee] if isinstance(c, dict) else c
    meteo = meteo or prices.price_sets()[jeu].default_meteo(annee)
    if meteo is None:  # jeu à une seule année météo (fos-sur-mer : « inconnue »)
        df = prices.read_set(jeu)
        meteo = df[(df.scenario == sc) & (df.zone == "FR") & (df.annee == annee)].meteo.iloc[0]
    return Serie(jeu, sc, annee, meteo)


# --------------------------------------------------------------------------- modèle


@dataclass
class Site:
    """Un site d'une résolution : une configuration face à une série de prix, à un prix du CO₂ donné."""

    nom: str
    config: str
    serie: Serie
    co2: float | None = None  # €/t ; None : celui du scénario de la série
    stockage: str = "central"  # « central » (PEPS5) ou « bas » (SINTEF)
    infos: dict = field(default_factory=dict)  # recopié dans la ligne de résultats


def _composants(config: str, stockage: str) -> list:
    """Les composants d'une configuration ; ceux qu'elle n'a pas sont absents (aucune variable)."""
    out = []
    if "chaudiere_gaz" in CONFIGS[config]:
        out.append(ConversionTechnology(
            name="chaudiere_gaz", factor={VAPEUR: 1.0, "methane": -1 / V("gaz_rendement")}, invest_cost=V("gaz_invest"),
            fixed_cost=V("gaz_fixe"), variable_cost=V("gaz_variable"), life_span=int(V("gaz_duree")),
            finance_rate=V("taux")))
    if "chaudiere_elec" in CONFIGS[config]:
        out.append(ConversionTechnology(
            name="chaudiere_elec", factor={VAPEUR: 1.0, "electricity": -1 / V("elec_rendement")},
            invest_cost=V("elec_invest"), fixed_cost=V("elec_fixe"), variable_cost=V("elec_variable"),
            life_span=int(V("elec_duree")), finance_rate=V("taux")))
    if "stockage" in CONFIGS[config]:
        inv = V("sto_invest") if stockage == "central" else V("sto_invest_bas")
        out.append(StorageTechnology(
            name="stockage", factor_in={VAPEUR: -1 / V("sto_rendement")}, factor_out={VAPEUR: 1.0},
            factor_keep={VAPEUR: 0.0}, invest_cost_energy=inv, invest_cost_power=0.0,
            fixed_cost_energy=inv * V("sto_fixe") / V("sto_invest"), dissipation=0.0, life_span=int(V("sto_duree")),
            finance_rate=V("taux")))
    return out


def resoudre(sites: list[Site], quiet: bool = True) -> tuple[pd.DataFrame, dict]:
    """Résout tous les ``sites`` dans une seule résolution (même année cible) ; une ligne de résultats par site.

    Colonnes : coût de la vapeur (€/MWh), coût annuel (k€) et sa ventilation, capacités (MW, MWh), part de la vapeur
    produite à l'électricité, émissions (t/an), prix du gaz et du CO₂ appliqués. Renvoie aussi les temps et la taille
    de la résolution.
    """
    annees = {s.serie.annee for s in sites}
    if len(annees) != 1:
        raise ValueError(f"une seule année cible par résolution, pas {sorted(annees)}")
    annee = annees.pop()
    d = demande()
    cache, specs = {}, {}
    for s in sites:
        if s.serie.label not in cache:
            cache[s.serie.label] = s.serie.prix()
        gaz, co2 = gaz_et_co2(H, s.serie.jeu, s.serie.scenario, s.serie.annee)
        co2 = co2 if s.co2 is None else s.co2
        s.infos.update(gaz=gaz, co2=co2)
        # Le CO₂ est payé avec le gaz : prix effectif = gaz + CO₂ × facteur d'émission.
        specs[s.nom] = {"electricite": cache[s.serie.label], "achats": {"methane": gaz + co2 * V("facteur_co2_gaz")},
                        "demande": (VAPEUR, d)}
    durees = (int(V("gaz_duree")), int(V("elec_duree")), int(V("sto_duree")))
    model, areas = site_model("cas_E", specs, resources=["electricity", "methane", VAPEUR], year=annee, life_spans=durees)
    with model.context():
        for s in sites:
            for c in _composants(s.config, s.stockage):
                areas[s.nom].add_component(c)
    lp = solve_with_extra_constraints(model, quiet=quiet)
    return _lire(lp, sites, d), {**model.solve_times, "variables": int(lp.nvars), "contraintes": int(lp.ncons)}


def _cap(sol, var: str, dim: str, nom: str) -> pd.Series:
    if var not in sol or nom not in sol[var].coords[dim]:
        return pd.Series(dtype=float)
    da = sol[var].sel({dim: nom})
    return da.sum([x for x in da.dims if x != "area"]).to_pandas()


def _lire(lp, sites: list[Site], d: np.ndarray) -> pd.DataFrame:
    sol = lp.solution
    couts = site_costs(lp)
    vapeur = d.sum()
    cap = {k: _cap(sol, v, dim, n) for k, (v, dim, n) in {
        "gaz_mw": ("planning_conversion_power_capacity", "conversion_tech", "chaudiere_gaz"),
        "elec_mw": ("planning_conversion_power_capacity", "conversion_tech", "chaudiere_elec"),
        "stockage_mwh": ("planning_storage_energy_capacity", "storage_tech", "stockage")}.items()}
    prod = {n: _cap(sol, "operation_conversion_power", "conversion_tech", n) for n in ("chaudiere_gaz", "chaudiere_elec")}
    rows = []
    for s in sites:
        c = couts.loc[s.nom]
        g = float(prod["chaudiere_gaz"].get(s.nom, 0.0))
        e = float(prod["chaudiere_elec"].get(s.nom, 0.0))
        gaz_mwh = g / V("gaz_rendement")
        rows.append({
            "site": s.nom, "config": s.config, "jeu": s.serie.jeu, "scenario": s.serie.scenario, "annee": s.serie.annee,
            "meteo": s.serie.meteo, "stockage_cout": s.stockage, **s.infos,
            "cout_vapeur": float(c["total"]) / vapeur,  # €/MWh de vapeur
            "cout_keur": float(c["total"]) / 1e3,
            **{f"{k}_keur": float(v) / 1e3 for k, v in c.items() if k != "total"},
            **{k: float(v.get(s.nom, 0.0)) for k, v in cap.items()},
            "part_electrique": e / (e + g) if e + g > 0 else 0.0,  # vapeur produite (stockage compris) à l'électricité
            "electricite_mwh": e / V("elec_rendement"), "gaz_mwh": gaz_mwh,
            "emissions_t": gaz_mwh * V("facteur_co2_gaz"),
        })
    return pd.DataFrame(rows)


def sites_configs(serie: Serie, prefixe: str = "", configs=tuple(CONFIGS), famille: str | None = None, **kw) -> list[Site]:
    """Les configurations ``configs`` face à une même série : un site chacune (``famille`` : étiquette de la grille)."""
    return [Site(f"{prefixe}{c}", c, serie, infos={"famille": famille} if famille else {}, **kw) for c in configs]


if __name__ == "__main__":  # un point : TYNDP 2026 NT+, 2030, les cinq configurations
    import logging

    logging.disable(logging.WARNING)
    df, t = resoudre(sites_configs(central("tyndp2026", 2030)))
    print(df[["config", "cout_vapeur", "gaz_mw", "elec_mw", "stockage_mwh", "part_electrique", "emissions_t"]]
          .round(2).to_string(index=False))
    print({k: round(v, 1) if isinstance(v, float) else v for k, v in t.items()})
