"""Cas D — Électrolyseur : hybridation, stockage, et que coûte la corrélation horaire de 2030 ? Le modèle.

Un site archétype consomme 100 MW d'hydrogène en ruban, produit aujourd'hui par un vaporeformeur au gaz. Chaque
configuration est un site pommes indépendant (:func:`pommes_cases.blocks.site_model`), dimensionné au moindre coût
annuel : annuités, exploitation, achats d'électricité (au prix horaire d'une série française d'un jeu de prix), de
gaz et de CO₂ (du scénario de cette série), moins la revente du surplus d'un PPA.

Deux familles de configurations (:data:`CONFIGS`) :

- **hybridation et stockage, sans règle** : reformeur seul ; électrolyseur seul, avec réservoirs ou avec une cavité
  saline ; électrolyseur et reformeur gardé en appoint, avec ou sans réservoirs. L'électricité est celle du réseau ;
- **la règle de l'hydrogène renouvelable** (RFNBO, règlement délégué (UE) 2023/1184) : tout (100 %) l'hydrogène, ou
  la part de RED III (42 % en 2030, 60 % en 2040), doit être renouvelable. L'électricité ne compte comme renouvelable
  que si elle est couverte par un PPA (PV au sol et éolien terrestre en France, dimensionnés par pommes) **dans le
  même mois** (règle jusqu'en 2029) ou **dans la même heure** (dès 2030), sauf aux heures où le prix est sous le
  seuil de la clause de prix bas. Le site achète toute la production du PPA (``must_run = 1`` : production égale à
  la disponibilité, rien n'est écrêté) et revend au prix horaire ce qu'il n'utilise pas.

pommes ne sait pas écrire la règle : :func:`crochet_regle` l'ajoute avant le solve (variables d'électricité
« qualifiée » ``q_t``, contraintes mensuelles ou horaires). Sources et simplifications : ``hypotheses.yaml``.
"""

from __future__ import annotations

import sys
import warnings
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
import pandas as pd
import xarray as xr

ICI = Path(__file__).resolve().parent
REPO = ICI.parent
sys.path.insert(0, str(REPO))
from pommes_cases import prices  # noqa: E402
from pommes_cases.blocks import N_HOURS, site_costs, site_model  # noqa: E402
from pommes_cases.combustibles import gaz_et_co2  # noqa: E402
from pommes_cases.hypotheses import load_hypotheses  # noqa: E402
from pommes_cases.meteo import availability, load_meteo, meteo_des_prix  # noqa: E402
from pommes_cases.solve import solve_with_extra_constraints  # noqa: E402
from pommes_craft import ConversionTechnology, StorageTechnology  # noqa: E402

H = load_hypotheses(ICI / "hypotheses.yaml")
V = lambda k: float(H.value(k))  # noqa: E731
H2 = "hydrogen"
PPA = ("pv", "eolien")
_ELEC, _SMR, _RES, _CAV = "electrolyseur", "reformeur", "reservoir", "cavite"

#: configuration → composants, règle (None, « mensuelle », « horaire », « horaire_sans_clause »), part RFNBO exigée
#: (1.0 : tout ; « red3 » : la part de RED III de l'année, lue dans hypotheses.yaml par :func:`part_exigee`)
CONFIGS = {
    "reformeur": ({_SMR}, None, 0.0),
    "electrolyseur": ({_ELEC}, None, 0.0),
    "electrolyseur_reservoir": ({_ELEC, _RES}, None, 0.0),
    "electrolyseur_cavite": ({_ELEC, _CAV}, None, 0.0),
    "hybride": ({_ELEC, _SMR}, None, 0.0),
    "hybride_reservoir": ({_ELEC, _SMR, _RES}, None, 0.0),
    "rfnbo_mensuelle": ({_ELEC, _RES, *PPA}, "mensuelle", 1.0),
    "rfnbo_horaire": ({_ELEC, _RES, *PPA}, "horaire", 1.0),
    "rfnbo_horaire_sans_clause": ({_ELEC, _RES, *PPA}, "horaire_sans_clause", 1.0),
    "rfnbo_horaire_cavite": ({_ELEC, _CAV, *PPA}, "horaire", 1.0),
    "rfnbo_red3_mensuelle": ({_ELEC, _SMR, _RES, *PPA}, "mensuelle", "red3"),
    "rfnbo_red3_horaire": ({_ELEC, _SMR, _RES, *PPA}, "horaire", "red3"),
}
SANS_REGLE = [c for c, (_, r, _) in CONFIGS.items() if r is None]
AVEC_REGLE = [c for c, (_, r, _) in CONFIGS.items() if r is not None]
# Mois civil de chaque heure (année de 365 jours commençant le 1er janvier à 0 h)
MOIS = np.repeat(np.arange(12), np.array([31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31]) * 24)


# --------------------------------------------------------------------------- données


@dataclass(frozen=True)
class Serie:
    """Une série de prix français d'un jeu : ``jeu, scenario, annee, meteo`` (comme ``load_prices``).

    ``plafond`` (€/MWh) : variante où les prix sont écrêtés à cette valeur (les heures de défaillance du modèle de
    prix, à 1 000-3 000 €/MWh, ramenées au plafond) ; ``None`` : la série telle que publiée.
    """

    jeu: str
    scenario: str
    annee: int
    meteo: str | None = None
    plafond: float | None = None

    @property
    def label(self) -> str:
        return f"{self.jeu}|{self.scenario}|{self.annee}|{self.meteo}|{self.plafond}"

    def prix(self) -> np.ndarray:
        p = prices.load_prices(self.jeu, self.scenario, "FR", self.annee, self.meteo)["import_price"].to_numpy()
        return p if self.plafond is None else np.minimum(p, self.plafond)

    def plafonnee(self, plafond: float) -> "Serie":
        return Serie(self.jeu, self.scenario, self.annee, self.meteo, plafond)

    def meteo_pecd(self) -> str:
        """Le scénario météo des facteurs de charge : celui des prix, ou le défaut si le jeu n'en a pas (avertit)."""
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            return meteo_des_prix(self.jeu, self.annee, self.meteo if self.jeu in ("tyndp2026", "etage1_tyndp2026") else None)


def central(jeu: str, annee: int) -> Serie:
    """La série centrale d'un jeu (``prices.CENTRAL``), avec son année météo."""
    c = prices.CENTRAL[jeu]
    sc, meteo = c[annee] if isinstance(c, dict) else c
    meteo = meteo or prices.price_sets()[jeu].default_meteo(annee)
    if meteo is None:  # jeu à une seule année météo (fos-sur-mer : « inconnue »)
        df = prices.read_set(jeu)
        meteo = df[(df.scenario == sc) & (df.zone == "FR") & (df.annee == annee)].meteo.iloc[0]
    return Serie(jeu, sc, annee, meteo)


def seuil_prix_bas(co2: float) -> float:
    """Seuil de la clause de prix bas (art. 6) : une heure y est si prix ≤ 20 €/MWh ou prix < 0,36 × quota."""
    return max(V("seuil_fixe"), V("seuil_quota") * co2)


def conso(annee: int) -> float:
    """MWh d'électricité par MWh d'hydrogène pour un électrolyseur mis en service en ``annee``."""
    return V(f"elec_conso_{annee}")


def part_exigee(config: str, annee: int) -> float:
    """Part d'hydrogène renouvelable exigée du site : 1 (tout), la part de RED III de l'année (art. 22 bis), ou 0."""
    part = CONFIGS[config][2]
    return V(f"part_rfnbo_{annee}") if part == "red3" else float(part)


# --------------------------------------------------------------------------- modèle


@dataclass
class Site:
    """Un site d'une résolution : une configuration face à une série de prix."""

    nom: str
    config: str
    serie: Serie
    capex: str = "annee"  # « annee » : millésime de l'année cible ; « bas » : millésime 2050 du TYNDP
    ppa_max: float | None = None  # plafond du PPA (× la consommation de l'électrolyseur) ; None : hypotheses.yaml
    infos: dict = field(default_factory=dict)  # recopié dans la ligne de résultats


def annuite(taux: float, duree: float) -> float:
    """Facteur d'annuité : coût annuel d'un euro investi, remboursé sur ``duree`` ans au taux ``taux``."""
    return taux / (1 - (1 + taux) ** -duree) if taux else 1 / duree


def prix_ppa(k: str, cf: np.ndarray, p: np.ndarray) -> tuple[float, float, float]:
    """Coût annuel d'un MW sous PPA (€/MW/an) : le plus haut du coût complet et de la valeur de marché.

    Renvoie aussi le coût complet et la valeur de marché, en €/MWh produit.
    """
    complet = annuite(V("taux"), V(f"{k}_duree")) * V(f"{k}_invest") + V(f"{k}_fixe")
    marche = float((p * cf).sum())
    return max(complet, marche), complet / cf.sum(), marche / cf.sum()


def _composants(s: Site, profils, p: np.ndarray) -> list:
    techs, _, _ = CONFIGS[s.config]
    a, d = s.serie.annee, V("demande")
    out = []
    if _ELEC in techs:
        inv = V("elec_invest_bas") if s.capex == "bas" else V(f"elec_invest_{a}")
        out.append(ConversionTechnology(
            name=_ELEC, factor={H2: 1.0, "electricity": -conso(a)}, invest_cost=inv, fixed_cost=V("elec_fixe"),
            life_span=int(V("elec_duree")), finance_rate=V("taux"), must_run=V("elec_min")))
    if _SMR in techs:  # existant : pas d'investissement ; on paie le coût fixe de ce qu'on garde
        out.append(ConversionTechnology(
            name=_SMR, factor={H2: 1.0, "methane": -V("smr_gaz")}, invest_cost=0.0, fixed_cost=V("smr_fixe"),
            life_span=int(V("elec_duree")), finance_rate=V("taux"), must_run=V("smr_min"), ramp_up=V("smr_rampe"),
            ramp_down=V("smr_rampe"), power_capacity_investment_max=d))
    for nom, k in ((_RES, "res"), (_CAV, "cav")):
        if nom in techs:
            out.append(StorageTechnology(
                name=nom, factor_in={H2: -V("sto_pertes"), "electricity": -V(f"{k}_compression")}, factor_out={H2: 1.0},
                factor_keep={H2: 0.0}, invest_cost_energy=V(f"{k}_energie"), invest_cost_power=V(f"{k}_puissance"),
                fixed_cost_energy=V(f"{k}_fixe_energie"), fixed_cost_power=V(f"{k}_fixe_puissance"),
                life_span=int(V(f"{k}_duree")), finance_rate=V("taux")))
    for nom, k, col in (("pv", "pv", "pv"), ("eolien", "eol", "eolien_terrestre")):
        if nom in techs:  # le PPA : un coût annuel par MW contracté (prix_ppa), sans investissement
            cf = profils[col].to_numpy()
            cout, complet, marche = prix_ppa(k, cf, p)
            s.infos.update({f"{nom}_cout_complet": complet, f"{nom}_valeur_marche": marche, f"{nom}_cf": float(cf.mean())})
            # must_run = 1 : production = capacité × disponibilité à chaque heure (pommes écrit une égalité), le site
            # achète toute la production ; ppa_epsilon départage les tailles à coût net nul (règle mensuelle)
            out.append(ConversionTechnology(
                name=nom, factor={"electricity": 1.0}, invest_cost=0.0, fixed_cost=cout + V("ppa_epsilon"),
                life_span=int(V(f"{k}_duree")), must_run=1.0, availability=availability(profils, col)))
    return out


def crochet_regle(regles: dict[str, dict]):
    """Crochet de :func:`pommes_cases.solve.solve_with_extra_constraints` : la règle RFNBO, site par site.

    ``regles`` : ``{site: {"regle", "part", "conso", "bon_marche" (8 760 booléens), "demande_mwh"}}``. Pour chaque
    site, ``q_t`` (MWh) est l'électricité de l'électrolyseur comptée comme renouvelable :

    - ``q_t ≤ conso × P_t`` (l'électrolyseur la consomme) ;
    - ``Σ_t q_t ≤ Σ_t R_t`` (le PPA en a produit au moins autant sur l'année ; ``R_t`` : production PV + éolien) ;
    - règle « mensuelle » : ``Σ_{t∈m, t∉B} q_t ≤ Σ_{t∈m} R_t`` pour chaque mois civil ``m`` ;
    - règle « horaire » : ``q_t ≤ R_t`` à chaque heure ``t ∉ B`` ; « horaire_sans_clause » : à chaque heure ;

    ``B`` : les heures de la clause de prix bas (art. 6 : la corrélation temporelle y est « toujours réputée
    respectée », sous la règle mensuelle comme sous la règle horaire) ;
    - ``Σ_t q_t / conso ≥ part × demande`` : la part d'hydrogène renouvelable exigée ;
    - ``Σ_t R_t ≤ ppa_max × conso × Σ_t P_t`` : le PPA ne produit pas plus de ``ppa_max`` fois ce que consomme
      l'électrolyseur (sans ce plafond, un PV ou un éolien rentable sur le marché serait construit sans limite).
      PV et éolien étant imposés (``must_run = 1``), ``R_t`` est l'énergie disponible du contrat : le plafond porte
      sur tout ce que le site achète.
    """

    def hook(lp, params):
        pw = lp.variables["operation_conversion_power"]
        for i, (site, r) in enumerate(regles.items()):
            # drop=True : sans quoi chaque terme garde sa coordonnée conversion_tech, que linopy 0.10 voit en conflit
            P = pw.sel(area=site, conversion_tech=_ELEC, drop=True)
            R = pw.sel(area=site, conversion_tech="pv", drop=True) + pw.sel(area=site, conversion_tech="eolien", drop=True)
            q = lp.add_variables(lower=xr.zeros_like(P.lower, dtype=float), name=f"rfnbo_q_{i}")
            lp.add_constraints(q - r["conso"] * P <= 0, name=f"rfnbo_conso_{i}")
            lp.add_constraints(q.sum() - R.sum() <= 0, name=f"rfnbo_volume_{i}")
            lp.add_constraints(R.sum() - r["ppa_max"] * r["conso"] * P.sum() <= 0, name=f"ppa_plafond_{i}")
            # Heures soumises à la corrélation : toutes, sauf celles de la clause de prix bas (sauf « sans_clause »)
            garde = np.ones(N_HOURS, bool) if r["regle"].endswith("sans_clause") else ~r["bon_marche"]
            garde = xr.DataArray(garde.astype(float), dims="hour", coords={"hour": P.coords["hour"]})
            if r["regle"] == "mensuelle":
                mois = xr.DataArray(MOIS, dims="hour", coords={"hour": P.coords["hour"]})
                lp.add_constraints((q * garde).groupby(mois).sum() - R.groupby(mois).sum() <= 0, name=f"rfnbo_mois_{i}")
            else:
                lp.add_constraints(q - R <= 0, name=f"rfnbo_heure_{i}", mask=(garde > 0).broadcast_like(P.lower))
            lp.add_constraints(q.sum() >= r["conso"] * r["part"] * r["demande_mwh"], name=f"rfnbo_part_{i}")

    return hook


def resoudre(sites: list[Site], quiet: bool = True) -> tuple[pd.DataFrame, dict]:
    """Résout tous les ``sites`` dans une seule résolution (même année cible) ; une ligne de résultats par site."""
    annees = {s.serie.annee for s in sites}
    if len(annees) != 1:
        raise ValueError(f"une seule année cible par résolution, pas {sorted(annees)}")
    annee = annees.pop()
    d = np.full(N_HOURS, V("demande"))
    cache, specs, regles, profils = {}, {}, {}, {}
    for s in sites:
        if s.serie.label not in cache:
            cache[s.serie.label] = s.serie.prix()
            profils[s.serie.label] = load_meteo("FR", annee, s.serie.meteo_pecd())
        p = cache[s.serie.label]
        gaz, co2 = gaz_et_co2(H, s.serie.jeu, s.serie.scenario, annee)
        techs, regle, _ = CONFIGS[s.config]
        part = part_exigee(s.config, annee)
        ppa_max = V("ppa_volume_max") if s.ppa_max is None else s.ppa_max
        s.infos.update(gaz=gaz, co2=co2, seuil_prix_bas=seuil_prix_bas(co2), meteo_pecd=s.serie.meteo_pecd(),
                       regle=regle or "aucune", part_exigee=part, prix_plafond=s.serie.plafond,
                       ppa_max=ppa_max if techs & set(PPA) else None)
        specs[s.nom] = {"electricite": p, "achats": {"methane": gaz + co2 * V("facteur_co2_gaz")},
                        "demande": (H2, d), "revente": bool(techs & set(PPA))}
        if regle:
            bon = (p <= V("seuil_fixe")) | (p < V("seuil_quota") * co2)
            regles[s.nom] = {"regle": regle, "part": part, "conso": conso(annee), "bon_marche": bon, "ppa_max": ppa_max,
                             "demande_mwh": float(d.sum())}
            s.infos["heures_prix_bas"] = int(bon.sum())
    durees = tuple(int(V(k)) for k in ("elec_duree", "res_duree", "cav_duree", "pv_duree", "eol_duree"))
    model, areas = site_model("cas_D", specs, resources=["electricity", "methane", H2], year=annee, life_spans=durees)
    with model.context():
        for s in sites:
            for c in _composants(s, profils[s.serie.label], cache[s.serie.label]):
                areas[s.nom].add_component(c)
    lp = solve_with_extra_constraints(model, crochet_regle(regles) if regles else None, quiet=quiet)
    return _lire(lp, sites, d, cache, annee), {**model.solve_times, "variables": int(lp.nvars),
                                              "contraintes": int(lp.ncons)}


def _par_site(sol, var: str, dim: str, nom: str) -> pd.Series:
    if var not in sol or nom not in sol[var].coords[dim]:
        return pd.Series(dtype=float)
    da = sol[var].sel({dim: nom})
    return da.sum([x for x in da.dims if x != "area"]).to_pandas()


def _lire(lp, sites, d, cache, annee) -> pd.DataFrame:
    sol = lp.solution
    couts = site_costs(lp)
    kg = d.sum() * V("kg_par_mwh")
    get = lambda var, dim, n: _par_site(sol, var, dim, n)  # noqa: E731
    cap = {"electrolyseur_mw_h2": get("planning_conversion_power_capacity", "conversion_tech", _ELEC),
           "reformeur_mw": get("planning_conversion_power_capacity", "conversion_tech", _SMR),
           "pv_mw": get("planning_conversion_power_capacity", "conversion_tech", "pv"),
           "eolien_mw": get("planning_conversion_power_capacity", "conversion_tech", "eolien"),
           "reservoir_mwh": get("planning_storage_energy_capacity", "storage_tech", _RES),
           "cavite_mwh": get("planning_storage_energy_capacity", "storage_tech", _CAV)}
    prod = {n: get("operation_conversion_power", "conversion_tech", n) for n in (_ELEC, _SMR, "pv", "eolien")}
    pw = sol["operation_conversion_power"]
    avec_regle = [x.nom for x in sites if CONFIGS[x.config][1]]  # même ordre que les variables q du crochet
    rows = []
    for s in sites:
        c = couts.loc[s.nom]
        e, g = float(prod[_ELEC].get(s.nom, 0.0)), float(prod[_SMR].get(s.nom, 0.0))
        P = pw.sel(area=s.nom, conversion_tech=_ELEC).values.ravel() if _ELEC in CONFIGS[s.config][0] else np.zeros(N_HOURS)
        p = cache[s.serie.label]
        e_mwh = P * conso(annee)
        q = float(sol[f"rfnbo_q_{avec_regle.index(s.nom)}"].sum()) if s.nom in avec_regle else None
        # PPA : énergie produite (Σ R_t) et disponible (capacité × Σ disponibilité) ; égales avec must_run = 1
        ppa = sum(float(prod[n].get(s.nom, 0.0)) for n in PPA)
        ppa_dispo = sum(float(cap[f"{n}_mw"].get(s.nom, 0.0)) * s.infos.get(f"{n}_cf", 0.0) * N_HOURS for n in PPA)
        rows.append({
            "site": s.nom, "config": s.config, "jeu": s.serie.jeu, "scenario": s.serie.scenario, "annee": annee,
            "meteo": s.serie.meteo, "capex": s.capex, **s.infos,
            "cout_kg": float(c["total"]) / kg,  # €/kg d'hydrogène
            "cout_meur": float(c["total"]) / 1e6,
            **{f"{k}_meur": float(v) / 1e6 for k, v in c.items() if k != "total"},
            **{k: float(v.get(s.nom, 0.0)) for k, v in cap.items()},
            "electrolyseur_mw_e": float(cap["electrolyseur_mw_h2"].get(s.nom, 0.0)) * conso(annee),
            "part_electrolytique": e / (e + g) if e + g > 0 else 0.0,
            "part_rfnbo": (q / conso(annee) / d.sum()) if q is not None else 0.0,
            "facteur_charge": float(P.mean() / P.max()) if P.max() > 0 else 0.0,
            "prix_moyen_paye": float((p * e_mwh).sum() / e_mwh.sum()) if e_mwh.sum() > 0 else None,
            "prix_moyen": float(p.mean()),
            "emissions_kt": g * V("smr_gaz") * V("facteur_co2_gaz") / 1e3,  # émissions directes du reformeur
            "ppa_mwh": ppa, "ppa_dispo_mwh": ppa_dispo,
            "ppa_sur_conso": ppa / e_mwh.sum() if e_mwh.sum() > 0 and ppa > 0 else 0.0,
            "heures_plafonnees": int((p >= s.serie.plafond).sum()) if s.serie.plafond is not None else 0,
        })
    return pd.DataFrame(rows)


def sites_configs(serie: Serie, prefixe: str = "", configs=tuple(CONFIGS), famille: str | None = None, **kw) -> list[Site]:
    """Les configurations ``configs`` face à une même série : un site chacune (``famille`` : étiquette de la grille)."""
    return [Site(f"{prefixe}{c}", c, serie, infos={"famille": famille} if famille else {}, **kw) for c in configs]


if __name__ == "__main__":  # un point : TYNDP 2026 NT+, 2030, toutes les configurations
    import logging

    logging.disable(logging.WARNING)
    df, t = resoudre(sites_configs(central("tyndp2026", 2030)))
    print(df[["config", "cout_kg", "electrolyseur_mw_e", "reformeur_mw", "reservoir_mwh", "cavite_mwh", "pv_mw",
              "eolien_mw", "part_electrolytique", "part_rfnbo", "facteur_charge", "prix_moyen_paye"]]
          .round(2).to_string(index=False))
    print({k: round(v, 1) if isinstance(v, float) else v for k, v in t.items()})
