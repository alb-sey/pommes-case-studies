"""Cas I — e-kérosène en France : l'électricité, les heures ou la règle ? Le modèle.

Une usine archétype en France produit **100 kt/an d'e-kérosène** par Fischer-Tropsch : électricité au prix horaire
d'une série française d'un jeu de prix publié, électrolyseur, réservoir d'hydrogène tampon, une source de CO₂
(biogénique ou cimenterie achetée, ou captage dans l'air sur place), et la synthèse. Chaque configuration est un
site pommes indépendant, dimensionné au moindre coût annuel (annuités, exploitation, achats).

**Les trois leviers de la question** (:data:`CONFIGS` et le champ ``co2`` de :class:`Site`) :

- **le prix de l'électricité** : les séries centrales 2030 et 2040 des quatre jeux publiés (comme le cas D) ;
- **les heures de fonctionnement** : usine en ruban (demande horaire plate), ou livraison annuelle fixe avec profil
  libre, ou au plus ``fc × 8 760`` heures à pleine puissance (``fc`` = 0,75 / 0,5 / 0,25 imposés ; crochet avant le
  solve) ;
- **la règle RFNBO** (règlement délégué (UE) 2023/1184) : sans règle, corrélation mensuelle, ou horaire. **Le code
  de la règle est repris du cas D** (:func:`D_electrolyseur.model.crochet_regle`, importé tel quel, pas recopié) :
  sous la règle, le site construit un PPA (PV + éolien terrestre, profils PECD, ``must_run = 1``), payé au plus
  haut du coût complet et de la valeur de marché, plafonné à 2 fois la consommation de l'électrolyseur, et
  revend le surplus au prix horaire.

Ressources : ``electricity`` (MWh), ``hydrogen`` (MWh_H2 PCI, comme le cas D), ``co2`` (t), ``kerosene`` (t).
Coût du litre : coût annuel total ÷ la production, × masse volumique ÷ 1 000. Sources et simplifications :
``hypotheses.yaml``.
"""

from __future__ import annotations

import importlib.util
import sys
import tempfile
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
import pandas as pd

ICI = Path(__file__).resolve().parent
REPO = ICI.parent
sys.path.insert(0, str(REPO))
from pommes_cases import prices  # noqa: E402
from pommes_cases.blocks import N_HOURS, hourly_frame, site_costs  # noqa: E402
from pommes_cases.combustibles import gaz_et_co2  # noqa: E402
from pommes_cases.hypotheses import load_hypotheses  # noqa: E402
from pommes_cases.meteo import availability, load_meteo  # noqa: E402
from pommes_cases.solve import solve_with_extra_constraints  # noqa: E402
from pommes_craft import (  # noqa: E402
    Area, ConversionTechnology, Demand, EconomicHypothesis, LoadShedding, NetImport, Spillage, StorageTechnology,
    TimeStepManager)
from pommes_craft.core.model import EnergyModel  # noqa: E402

# La règle RFNBO et les séries de prix : le code du cas D, repris (pas recopié).
_spec = importlib.util.spec_from_file_location("model_cas_D", REPO / "D_electrolyseur" / "model.py")
D = importlib.util.module_from_spec(_spec)
sys.modules["model_cas_D"] = D
_spec.loader.exec_module(D)
crochet_regle = D.crochet_regle  # hook(lp, params) : la règle, site par site (voir D_electrolyseur/model.py)
Serie = D.Serie
central = D.central

H = load_hypotheses(ICI / "hypotheses.yaml")
V = lambda k: float(H.value(k))  # noqa: E731

ELEC, H2, CO2, KER = "electricity", "hydrogen", "co2", "kerosene"
ELEC_TECH, RES, FT, DAC, STOCK = "electrolyseur", "reservoir", "ft", "dac", "stock_co2"
PPA = ("pv", "eolien")
ORIGINES_CO2 = ("biogenique", "cimenterie", "dac")

#: configuration → composants, règle (None, « mensuelle », « horaire »), part RFNBO exigée, profil de production
#: (("ruban", 1.0) : demande horaire plate, l'usine tourne 8 760 h ; ("libre", 0) : livraison annuelle seule, profil
#: choisi par pommes ; ("heures", fc) : livraison annuelle + au plus fc × 8 760 h à pleine puissance)
CONFIGS = {
    "base": (frozenset({ELEC_TECH, RES, FT}), None, 0.0, ("ruban", 1.0)),
    "libre": (frozenset({ELEC_TECH, RES, FT}), None, 0.0, ("libre", 0.0)),
    "h75": (frozenset({ELEC_TECH, RES, FT}), None, 0.0, ("heures", 0.75)),
    "h50": (frozenset({ELEC_TECH, RES, FT}), None, 0.0, ("heures", 0.50)),
    "h25": (frozenset({ELEC_TECH, RES, FT}), None, 0.0, ("heures", 0.25)),
    "rfnbo_mensuelle": (frozenset({ELEC_TECH, RES, FT, *PPA}), "mensuelle", 1.0, ("ruban", 1.0)),
    "rfnbo_horaire": (frozenset({ELEC_TECH, RES, FT, *PPA}), "horaire", 1.0, ("ruban", 1.0)),
}


# --------------------------------------------------------------------------- données


def demande_t_h() -> float:
    """Production d'e-kérosène du site, t/h, en ruban."""
    return V("demande_kt") * 1000.0 / N_HOURS


def demande_t_an() -> float:
    return V("demande_kt") * 1000.0


def h2_mwh_par_t() -> float:
    """MWh_H2 (PCI) par tonne de kérosène : 0,62 t H₂ × 1 000 kg/t ÷ 30 kg/MWh."""
    return V("h2_par_t") * 1000.0 / V("kg_par_mwh")


def conso(annee: int) -> float:
    """MWh d'électricité par MWh d'hydrogène pour un électrolyseur mis en service en ``annee`` (comme le cas D)."""
    return V(f"elec_conso_{annee}")


def prix_co2(origine: str) -> float:
    """€/t de CO₂ acheté : captage + transport-stockage (biogénique ou cimenterie) ; 0 si DAC sur place."""
    if origine == "dac":
        return 0.0
    return V(f"prix_co2_{origine}")


def annuite(taux: float, duree: float) -> float:
    """Facteur d'annuité : coût annuel d'un euro investi, remboursé sur ``duree`` ans au taux ``taux``."""
    return taux / (1 - (1 + taux) ** -duree) if taux else 1 / duree


def prix_ppa(k: str, cf: np.ndarray, p: np.ndarray) -> float:
    """Coût annuel d'un MW sous PPA (€/MW/an) : le plus haut du coût complet et de la valeur de marché (convention du cas D)."""
    complet = annuite(V("taux"), V(f"{k}_duree")) * V(f"{k}_invest") + V(f"{k}_fixe")
    marche = float((p * cf).sum())
    return max(complet, marche)


# --------------------------------------------------------------------------- modèle


@dataclass
class Site:
    """Un site d'une résolution : une configuration, une origine de CO₂, face à une série de prix."""

    nom: str
    config: str
    serie: Serie
    co2: str = "cimenterie"  # « biogenique », « cimenterie » (achat) ou « dac » (sur place)
    infos: dict = field(default_factory=dict)  # recopié dans la ligne de résultats

    @property
    def techs(self) -> frozenset:
        return CONFIGS[self.config][0]

    @property
    def regle(self) -> str | None:
        return CONFIGS[self.config][1]

    @property
    def profil(self) -> tuple:
        return CONFIGS[self.config][3]

    @property
    def fc(self) -> float:
        return self.profil[1]


def _composants(s: Site, profils, p: np.ndarray) -> list:
    a, r = s.serie.annee, V("taux")
    techs = s.techs
    out = []
    if ELEC_TECH in techs:
        inv = V(f"elec_invest_{a}")
        out.append(ConversionTechnology(
            name=ELEC_TECH, factor={H2: 1.0, ELEC: -conso(a)}, invest_cost=inv, fixed_cost=V("elec_fixe"),
            life_span=int(V("elec_duree")), finance_rate=r, must_run=0.0))
    if RES in techs:
        out.append(StorageTechnology(
            name=RES, factor_in={H2: -V("sto_pertes"), ELEC: -V("res_compression")}, factor_out={H2: 1.0},
            factor_keep={H2: 0.0}, invest_cost_energy=V("res_energie"), invest_cost_power=V("res_puissance"),
            fixed_cost_energy=V("res_fixe_energie"), fixed_cost_power=V("res_fixe_puissance"),
            life_span=int(V("res_duree")), finance_rate=r))
    if FT in techs:  # la synthèse : €/t/an → €/(t/h) (× 8 760 h/an), comme le four du cas J
        out.append(ConversionTechnology(
            name=FT, factor={KER: 1.0, H2: -h2_mwh_par_t(), CO2: -V("co2_par_t"), ELEC: -V("ft_elec_mwh")},
            invest_cost=V("ft_invest") * N_HOURS, fixed_cost=V("ft_fixe") * N_HOURS,
            life_span=int(V("ft_duree")), finance_rate=r))
    if s.co2 == "dac":
        out.append(ConversionTechnology(
            name=DAC, factor={CO2: 1.0, ELEC: -V("dac_elec")}, invest_cost=V("dac_invest") * N_HOURS,
            fixed_cost=V("dac_fixe") * N_HOURS, variable_cost=V("co2_transport_stockage"),
            life_span=int(V("dac_duree")), finance_rate=r))
        out.append(StorageTechnology(
            name=STOCK, factor_in={CO2: -1.0}, factor_out={CO2: 1.0}, factor_keep={CO2: 0.0},
            invest_cost_energy=V("stock_co2_invest"), invest_cost_power=0.0, life_span=int(V("ft_duree")),
            finance_rate=r))
    for nom, k, col in (("pv", "pv", "pv"), ("eolien", "eol", "eolien_terrestre")):
        if nom in techs:  # le PPA : un coût annuel par MW contracté, sans investissement (convention du cas D)
            cf = profils[col].to_numpy()
            out.append(ConversionTechnology(
                name=nom, factor={ELEC: 1.0}, invest_cost=0.0,
                fixed_cost=prix_ppa(k, cf, p) + V("ppa_epsilon"), life_span=int(V(f"{k}_duree")), must_run=1.0,
                availability=availability(profils, col)))
    return out


def crochet(sites: list[Site], regles: dict):
    """Le crochet avant le solve : la règle RFNBO (code du cas D) + le profil de production de la synthèse.

    - profil « ruban » : la demande horaire plate est un composant ``Demand`` (posée dans :func:`resoudre`) ;
    - sinon : livraison annuelle ``Σ_t FT_t ≥ demande``, et pour un profil « heures » au plus ``fc × 8 760`` heures à
      pleine puissance (``Σ_t FT_t ≤ fc × 8 760 × capacité``, la capacité étant une variable de planification).
    """
    hook_regle = crochet_regle(regles) if regles else None

    def hook(lp, params):
        if hook_regle is not None:
            hook_regle(lp, params)
        for i, s in enumerate(sites):
            if s.profil[0] == "ruban":
                continue
            ft = lp.variables["operation_conversion_power"].sel(area=s.nom, conversion_tech=FT, drop=True)
            lp.add_constraints(ft.sum() >= demande_t_h() * N_HOURS, name=f"livraison_{i}")
            if s.profil[0] == "heures":
                annee = s.serie.annee
                cap = lp.variables["planning_conversion_power_capacity"].sel(
                    area=s.nom, conversion_tech=FT, year_dec=annee + int(V("ft_duree")), drop=True)
                lp.add_constraints(ft.sum() <= s.fc * N_HOURS * cap, name=f"heures_max_{i}")

    return hook


def resoudre(sites: list[Site], quiet: bool = True) -> tuple[pd.DataFrame, dict]:
    """Résout tous les ``sites`` dans une seule résolution (même année cible) ; une ligne de résultats par site."""
    annees = {s.serie.annee for s in sites}
    if len(annees) != 1:
        raise ValueError(f"une seule année cible par résolution, pas {sorted(annees)}")
    annee = annees.pop()
    noms = [s.nom for s in sites]
    if len(set(noms)) != len(noms):
        raise ValueError("noms de sites en double dans la résolution")
    ressources = [ELEC, H2, CO2, KER]
    cache, profils, regles = {}, {}, {}
    for s in sites:
        if s.serie.label not in cache:
            cache[s.serie.label] = s.serie.prix()
            profils[s.serie.label] = load_meteo("FR", annee, s.serie.meteo_pecd())
        p = cache[s.serie.label]
        gaz, co2_scenario = gaz_et_co2(H, s.serie.jeu, s.serie.scenario, annee)
        part = CONFIGS[s.config][2]
        s.infos.update(jeu=s.serie.jeu, scenario=s.serie.scenario, annee=annee, meteo=s.serie.meteo,
                       co2_scenario=co2_scenario, regle=s.regle or "aucune", part_exigee=part, fc=s.fc,
                       prix_co2_achat=prix_co2(s.co2), seuil_prix_bas=max(V("seuil_fixe"), V("seuil_quota") * co2_scenario))
        if s.regle:
            bon = (p <= V("seuil_fixe")) | (p < V("seuil_quota") * co2_scenario)
            s.infos["heures_prix_bas"] = int(bon.sum())
            regles[s.nom] = {"regle": s.regle, "part": part, "conso": conso(annee), "bon_marche": bon,
                             "ppa_max": V("ppa_volume_max"), "demande_mwh": demande_t_an() * h2_mwh_par_t()}
    durees = {int(V(k)) for k in ("elec_duree", "res_duree", "ft_duree")}
    if any(s.co2 == "dac" for s in sites):
        durees.add(int(V("dac_duree")))
    if any(set(PPA) <= s.techs for s in sites):
        durees |= {int(V("pv_duree")), int(V("eol_duree"))}
    model = EnergyModel(name="cas_I", folder=Path(tempfile.mkdtemp(prefix="pommes_cas_I_")), hours=list(range(N_HOURS)),
                        year_ops=[annee], year_invs=[annee], year_decs=sorted({annee + d for d in durees}), modes=[],
                        resources=ressources)
    with model.context():
        EconomicHypothesis("eco", discount_rate=0.0, year_ref=annee, planning_step=1)
        TimeStepManager("pas", time_step_duration=1.0, operation_year_duration=float(N_HOURS))
        for s in sites:
            p = cache[s.serie.label]
            a = Area(s.nom)
            if s.profil[0] == "ruban":  # demande horaire plate : l'usine tourne 8 760 h à sa capacité
                a.add_component(Demand(name="demande", resource=KER, demand=float(demande_t_h())))
            for r in ressources:
                a.add_component(LoadShedding(name=f"delestage_{r}", resource=r, max_capacity=0.0))
                if r == KER and s.profil[0] != "ruban":
                    # profil libre : la livraison annuelle est dans le crochet, le surplus est écrêté
                    a.add_component(Spillage(name=f"ecretement_{r}", resource=r, max_capacity=1e12))
                else:
                    a.add_component(Spillage(name=f"ecretement_{r}", resource=r, max_capacity=0.0))
            # un NetImport par ressource et par zone, même nul : dès qu'une zone a un NetImport, pommes ouvre aux
            # autres un import gratuit et illimité de la même ressource
            pframe = hourly_frame(p, annee, "import_price")
            if s.regle:  # le surplus du PPA est revendu au prix horaire
                a.add_component(NetImport(name="achat_electricity", resource=ELEC, import_price=pframe,
                                          export_price=pframe.rename({"import_price": "export_price"})))
            else:
                a.add_component(NetImport(name="achat_electricity", resource=ELEC, import_price=pframe,
                                          max_yearly_energy_export=0.0))
            a.add_component(NetImport(name="import_h2", resource=H2, max_yearly_energy_import=0.0,
                                      max_yearly_energy_export=0.0))
            if s.co2 == "dac":
                a.add_component(NetImport(name="import_co2", resource=CO2, max_yearly_energy_import=0.0,
                                          max_yearly_energy_export=0.0))
            else:
                a.add_component(NetImport(name="achat_co2", resource=CO2, import_price=prix_co2(s.co2),
                                          max_yearly_energy_export=0.0))
            a.add_component(NetImport(name="import_ker", resource=KER, max_yearly_energy_import=0.0,
                                      max_yearly_energy_export=0.0))
            for c in _composants(s, profils[s.serie.label], p):
                a.add_component(c)
    lp = solve_with_extra_constraints(model, crochet(sites, regles), quiet=quiet)
    return _lire(lp, sites, cache, annee), {**model.solve_times, "variables": int(lp.nvars),
                                            "contraintes": int(lp.ncons)}


# --------------------------------------------------------------------------- lecture


def _cap(sol, var: str, dim: str, nom: str, tech: str) -> float:
    if var not in sol or tech not in sol[var].coords[dim] or nom not in sol[var].coords["area"]:
        return 0.0
    return float(sol[var].sel({dim: tech, "area": nom}).sum())


def _serie(sol, var: str, dim: str, nom: str, tech: str) -> np.ndarray:
    """Série horaire (8 760) de la variable ``var`` pour le site ``nom`` et le composant ``tech``."""
    if var not in sol or tech not in sol[var].coords[dim] or nom not in sol[var].coords["area"]:
        return np.zeros(N_HOURS)
    da = sol[var].sel({dim: tech, "area": nom})
    return da.sum([d for d in da.dims if d != "hour"]).values.ravel()


def _lire(lp, sites, cache, annee) -> pd.DataFrame:
    sol = lp.solution
    couts = site_costs(lp)
    t_an = demande_t_an()
    conv, sto = ("planning_conversion_power_capacity", "conversion_tech"), ("planning_storage_energy_capacity", "storage_tech")
    rows = []
    avec_regle = [s.nom for s in sites if s.regle]  # même ordre que les variables q du crochet du cas D
    for s in sites:
        n = s.nom
        p = cache[s.serie.label]
        c = couts.loc[n]
        ft_h = _serie(sol, "operation_conversion_power", "conversion_tech", n, FT)
        p_elec = _serie(sol, "operation_conversion_power", "conversion_tech", n, ELEC_TECH)
        cap_ft = _cap(sol, *conv, n, FT)
        cap_elec = _cap(sol, *conv, n, ELEC_TECH)
        imp = _serie(sol, "operation_net_import_import", "resource", n, ELEC)
        q = float(sol[f"rfnbo_q_{avec_regle.index(n)}"].sum()) if n in avec_regle else None
        ppa = sum(float(_serie(sol, "operation_conversion_power", "conversion_tech", n, t).sum()) for t in PPA)
        h2_mwh = float(p_elec.sum())  # MWh_H2 produits
        achat_co2 = float(_serie(sol, "operation_net_import_import", "resource", n, CO2).sum())
        prod_co2 = float(_serie(sol, "operation_conversion_power", "conversion_tech", n, DAC).sum())
        row = {
            "site": n, "config": s.config, "co2": s.co2, **s.infos,
            "cout_t": float(c["total"]) / t_an,  # €/t d'e-kérosène
            "cout_l": float(c["total"]) / t_an * V("densite_kerosene") / 1000.0,  # €/L
            "cout_meur": float(c["total"]) / 1e6,
            **{f"{k}_u": float(v) / t_an for k, v in c.items() if k != "total"},  # €/t, par poste
            "electrolyseur_mw_h2": cap_elec, "electrolyseur_mw_e": cap_elec * conso(annee),
            "reservoir_mwh": _cap(sol, *sto, n, RES),
            "ft_t_h": cap_ft, "pv_mw": _cap(sol, *conv, n, "pv"), "eolien_mw": _cap(sol, *conv, n, "eolien"),
            "dac_t_h": _cap(sol, *conv, n, DAC), "stock_co2_t": _cap(sol, *sto, n, STOCK),
            "facteur_charge_ft": float(ft_h.sum() / (cap_ft * N_HOURS)) if cap_ft > 1e-9 else 0.0,
            "facteur_charge_electrolyseur": float(p_elec.mean() / cap_elec) if cap_elec > 1e-9 else 0.0,
            "elec_mwh": float(imp.sum()),
            "prix_moyen_paye": float((p * imp).sum() / imp.sum()) if imp.sum() > 1e-9 else None,
            "prix_moyen": float(p.mean()),
            "h2_mwh": h2_mwh, "co2_t": achat_co2 + prod_co2,
            "part_rfnbo": (q / conso(annee) / (t_an * h2_mwh_par_t())) if q is not None else 0.0,
            "ppa_mwh": ppa, "ppa_sur_conso": ppa / (conso(annee) * h2_mwh) if h2_mwh > 1e-9 and ppa > 0 else 0.0,
        }
        rows.append(row)
    return pd.DataFrame(rows)


def sites_configs(serie: Serie, prefixe: str = "", configs=tuple(CONFIGS), co2: str = "cimenterie",
                  famille: str | None = None) -> list[Site]:
    """Les configurations ``configs`` face à une même série et une même origine de CO₂ : un site chacune."""
    return [Site(f"{prefixe}{c}", c, serie, co2=co2, infos={"famille": famille} if famille else {}) for c in configs]


if __name__ == "__main__":  # un point : TYNDP 2026 NT+, 2030, base (cimenterie) et règle horaire
    import logging

    logging.disable(logging.WARNING)
    c = central("tyndp2026", 2030)
    df, t = resoudre(sites_configs(c, "central|", ("base", "rfnbo_horaire")))
    print(df[["config", "co2", "regle", "cout_t", "cout_l", "electrolyseur_mw_h2", "reservoir_mwh", "pv_mw",
              "eolien_mw", "facteur_charge_ft", "prix_moyen_paye", "part_rfnbo", "ppa_sur_conso"]]
          .round(3).to_string(index=False))
    print({k: round(v, 1) if isinstance(v, float) else v for k, v in t.items()})
