"""Cas J — Produire l'hydrogène ou le fer réduit ailleurs dans le monde ?

Un site isolé, sans réseau, doit livrer de l'hydrogène en ruban (100 MW_H2, ≈ 26 kt/an). Il a ses propres panneaux
solaires et éoliennes, des batteries, un électrolyseur et des réservoirs d'hydrogène ; pommes choisit leurs tailles au
moindre coût annuel, face aux facteurs de charge horaires d'une année météo ERA5 du site (France, Maroc, Chili,
Australie : ``data/meteo/sites_era5``). Ce qui ne sert pas est écrêté : une capacité produit au plus son facteur de
charge, pas forcément autant.

**Variante fer** : le site livre du fer préréduit (DRI) d'un four à cuve à l'hydrogène, en ruban ; le four tourne
en ruban (sans stock) ou se module au-dessus d'une charge minimale, avec un stock de fer qui lisse la livraison.

**Variante réseau** : le site peut acheter de l'électricité à un réseau local, à prix plat.

Chaque configuration est une zone pommes indépendante ; une résolution en empile plusieurs (même année d'exploitation,
:data:`ANNEE` ; l'année météo ne sert qu'à choisir les profils). Le coût du capital (``wacc``) est le taux de
financement de tous les équipements du site : l'objectif est le coût d'une année, annuités comprises (actualisation
nulle entre années, comme les cas D et K).

Le **coût livré** en Europe (Rotterdam) s'ajoute après coup, par des coûts unitaires publiés : :func:`livraison`.
"""

from __future__ import annotations

import sys
import tempfile
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
import pandas as pd

ICI = Path(__file__).resolve().parent
REPO = ICI.parent
sys.path.insert(0, str(REPO))
from pommes_cases.blocks import N_HOURS, hourly_frame, site_costs  # noqa: E402
from pommes_cases.hypotheses import load_hypotheses  # noqa: E402
from pommes_cases.meteo import load_site  # noqa: E402
from pommes_cases.solve import solve_with_extra_constraints  # noqa: E402
from pommes_craft import (  # noqa: E402
    Area, ConversionTechnology, Demand, EconomicHypothesis, LoadShedding, NetImport, Spillage, StorageTechnology,
    TimeStepManager)
from pommes_craft.core.model import EnergyModel  # noqa: E402

H = load_hypotheses(ICI / "hypotheses.yaml")
V = lambda k: float(H.value(k))  # noqa: E731
SITES = ("france", "maroc", "chili", "australie")
ANNEES_METEO = tuple(int(a) for a in H.value("annees_meteo"))
ANNEE_REF = int(H.value("annee_ref"))
ANNEE = int(H.value("annee_couts"))  # année d'exploitation du modèle (millésime des coûts)
ELEC, H2, FER = "electricity", "hydrogen", "fer"
TECHS = ("pv", "eolien", "batterie")  # ce que le site peut construire pour produire et lisser son électricité
JOURS = 365


def demande_h2() -> float:
    """Hydrogène livré, MW_H2 (PCI), en ruban."""
    return V("demande")


def kg_par_an() -> float:
    return demande_h2() * N_HOURS * V("kg_par_mwh")


def fer_horaire() -> float:
    """Fer préréduit livré, t/h, en ruban."""
    return V("fer_production") * 1e6 / N_HOURS


def annuite(taux: float, duree: float) -> float:
    """Facteur d'annuité : coût annuel d'un euro investi, remboursé sur ``duree`` ans au taux ``taux``."""
    return taux / (1 - (1 + taux) ** -duree) if taux > 0 else 1 / duree


# --------------------------------------------------------------------------- modèle


@dataclass
class Site:
    """Une configuration : un site, une année météo, ce qu'il livre, ce qu'il peut construire, son coût du capital."""

    nom: str
    site: str
    meteo: int = ANNEE_REF
    produit: str = "h2"  # « h2 » ou « fer »
    techs: tuple = TECHS
    wacc: float | None = None  # None : le taux de référence
    reseau: float | None = None  # €/MWh : prix du réseau local (variante) ; None : site isolé
    four: str = "ruban"  # variante fer : « ruban » (four plat, pas de stock) ou « stock » (four modulable + stock)
    trace: bool = False  # garder les séries journalières (page)
    infos: dict = field(default_factory=dict)

    @property
    def taux(self) -> float:
        return V("taux") if self.wacc is None else float(self.wacc)


def profils(site: str, meteo: int) -> dict[str, np.ndarray]:
    """Facteurs de charge horaires (8 760) du PV et de l'éolien, nets des pertes du parc éolien."""
    p = load_site(site, meteo, year_op=ANNEE)
    return {"pv": p["fc_pv"].to_numpy(), "eolien": p["fc_eolien"].to_numpy() * (1 - V("pertes_eolien"))}


def _dispo(fc: np.ndarray):
    return hourly_frame(fc, ANNEE, "availability")


def _composants(s: Site, fc: dict[str, np.ndarray]) -> list:
    r = s.taux
    out = []
    if "pv" in s.techs:
        out.append(ConversionTechnology(name="pv", factor={ELEC: 1.0}, availability=_dispo(fc["pv"]),
                                        invest_cost=V("pv_invest"), fixed_cost=V("pv_fixe"),
                                        life_span=int(V("pv_duree")), finance_rate=r))
    if "eolien" in s.techs:
        out.append(ConversionTechnology(name="eolien", factor={ELEC: 1.0}, availability=_dispo(fc["eolien"]),
                                        invest_cost=V("eol_invest"), fixed_cost=V("eol_fixe"),
                                        life_span=int(V("eol_duree")), finance_rate=r))
    if "batterie" in s.techs:
        out.append(StorageTechnology(name="batterie", factor_in={ELEC: -1.0}, factor_out={ELEC: V("bat_rendement")},
                                     factor_keep={ELEC: 0.0}, invest_cost_power=V("bat_puissance"),
                                     invest_cost_energy=V("bat_energie"), fixed_cost_power=V("bat_fixe"),
                                     life_span=int(V("bat_duree")), finance_rate=r))
    out.append(ConversionTechnology(name="electrolyseur", factor={H2: 1.0, ELEC: -V("elec_conso")},
                                    invest_cost=V("elec_invest"), fixed_cost=V("elec_fixe"),
                                    life_span=int(V("elec_duree")), finance_rate=r, must_run=V("elec_min")))
    out.append(StorageTechnology(name="reservoir", factor_in={H2: -V("sto_pertes"), ELEC: -V("res_compression")},
                                 factor_out={H2: 1.0}, factor_keep={H2: 0.0}, invest_cost_energy=V("res_energie"),
                                 invest_cost_power=V("res_puissance"), fixed_cost_energy=V("res_fixe_energie"),
                                 fixed_cost_power=V("res_fixe_puissance"), life_span=int(V("res_duree")),
                                 finance_rate=r))
    if s.produit == "fer":
        d = fer_horaire()
        cap = dict(power_capacity_investment_min=d, power_capacity_investment_max=d) if s.four == "ruban" else {}
        inv = V("four_invest") * N_HOURS  # €/(t/an) → €/(t/h)
        out.append(ConversionTechnology(name="four", factor={FER: 1.0, H2: -V("h2_par_t_dri"), ELEC: -V("elec_dri")},
                                        invest_cost=inv, fixed_cost=V("four_fixe") * inv,
                                        life_span=int(V("four_duree")), finance_rate=r,
                                        must_run=0.0 if s.four == "ruban" else V("four_min"), **cap))
        if s.four == "stock":
            out.append(StorageTechnology(name="stock_fer", factor_in={FER: -1.0}, factor_out={FER: 1.0},
                                         factor_keep={FER: 0.0}, invest_cost_energy=V("stock_fer_invest"),
                                         invest_cost_power=0.0, life_span=int(V("stock_fer_duree")),
                                         finance_rate=r))
    return out


def _durees(sites: list[Site]) -> list[int]:
    d = {V(k) for k in ("pv_duree", "eol_duree", "bat_duree", "elec_duree", "res_duree")}
    if any(s.produit == "fer" for s in sites):
        d |= {V("four_duree"), V("stock_fer_duree")}
    return sorted({ANNEE + int(x) for x in d})


def resoudre(sites: list[Site], quiet: bool = True) -> tuple[pd.DataFrame, dict]:
    """Résout toutes les configurations ``sites`` dans une seule résolution ; une ligne de résultats par site."""
    noms = [s.nom for s in sites]
    if len(set(noms)) != len(noms):
        raise ValueError("noms de sites en double dans la résolution")
    ressources = [ELEC, H2] + ([FER] if any(s.produit == "fer" for s in sites) else [])
    folder = Path(tempfile.mkdtemp(prefix="pommes_cas_J_"))
    model = EnergyModel(name="cas_J", folder=folder, hours=list(range(N_HOURS)), year_ops=[ANNEE], year_invs=[ANNEE],
                        year_decs=_durees(sites), modes=[], resources=ressources)
    fcs = {}
    with model.context():
        EconomicHypothesis("eco", discount_rate=0.0, year_ref=ANNEE, planning_step=1)
        TimeStepManager("pas", time_step_duration=1.0, operation_year_duration=float(N_HOURS))
        for s in sites:
            fc = fcs.setdefault((s.site, s.meteo), profils(s.site, s.meteo))
            a = Area(s.nom)
            if s.produit == "fer":
                a.add_component(Demand(name="demande", resource=FER, demand=float(fer_horaire())))
            else:
                a.add_component(Demand(name="demande", resource=H2, demand=demande_h2()))
            for r in ressources:
                a.add_component(LoadShedding(name=f"delestage_{r}", resource=r, max_capacity=0.0))
                a.add_component(Spillage(name=f"ecretement_{r}", resource=r, max_capacity=0.0))
            # un NetImport par ressource et par zone, même nul : dès qu'une zone de la résolution en a un, pommes
            # ouvre aux autres un import gratuit et illimité de la même ressource
            for r in ressources:
                if r == ELEC and s.reseau is not None:
                    a.add_component(NetImport(name="reseau", resource=ELEC, import_price=float(s.reseau),
                                              max_yearly_energy_export=0.0))
                else:
                    a.add_component(NetImport(name=f"import_{r}", resource=r, max_yearly_energy_import=0.0,
                                              max_yearly_energy_export=0.0))
            for c in _composants(s, fc):
                a.add_component(c)
    lp = solve_with_extra_constraints(model, None, quiet=quiet)
    return _lire(lp, sites, fcs), {**model.solve_times, "variables": int(lp.nvars), "contraintes": int(lp.ncons)}


# --------------------------------------------------------------------------- lecture


def _cap(sol, var: str, dim: str, nom: str, tech: str) -> float:
    if var not in sol or tech not in sol[var].coords[dim]:
        return 0.0
    return float(sol[var].sel({dim: tech, "area": nom}).sum())


def _serie(sol, var: str, dim: str, nom: str, tech: str) -> np.ndarray:
    if var not in sol or tech not in sol[var].coords[dim]:
        return np.zeros(N_HOURS)
    da = sol[var].sel({dim: tech, "area": nom})
    return da.sum([d for d in da.dims if d != "hour"]).values.ravel()


def journalier(x: np.ndarray, how: str = "mean") -> list[float]:
    """8 760 valeurs → 365 moyennes (ou dernières valeurs, ``how="last"``) journalières."""
    j = np.asarray(x, dtype=float).reshape(JOURS, 24)
    return (j[:, -1] if how == "last" else j.mean(axis=1)).tolist()


def _lire(lp, sites: list[Site], fcs) -> pd.DataFrame:
    sol = lp.solution
    couts = site_costs(lp)
    conv, sto = ("planning_conversion_power_capacity", "conversion_tech"), ("planning_storage_power_capacity",
                                                                           "storage_tech")
    rows = []
    for s in sites:
        n = s.nom
        fc = fcs[(s.site, s.meteo)]
        c = couts.loc[n]
        cap = {t: _cap(sol, *conv, n, t) for t in ("pv", "eolien", "electrolyseur", "four")}
        cap.update({f"{t}_mw": _cap(sol, *sto, n, t) for t in ("batterie", "reservoir", "stock_fer")})
        e_cap = {t: _cap(sol, "planning_storage_energy_capacity", "storage_tech", n, t)
                 for t in ("batterie", "reservoir", "stock_fer")}
        prod = {t: _serie(sol, "operation_conversion_power", "conversion_tech", n, t) for t in ("pv", "eolien",
                                                                                                "electrolyseur")}
        dispo = {t: fc[t] * cap[t] for t in ("pv", "eolien")}
        productible = float(sum(v.sum() for v in dispo.values()))
        produit = float(prod["pv"].sum() + prod["eolien"].sum())
        imp = (_serie(sol, "operation_net_import_import", "resource", n, ELEC) if s.reseau is not None
               else np.zeros(N_HOURS))
        if s.produit == "fer":
            unite, quantite = "t", fer_horaire() * N_HOURS
        else:
            unite, quantite = "kg", kg_par_an()
        h2_h = demande_h2() if s.produit == "h2" else fer_horaire() * V("h2_par_t_dri")  # MW_H2 moyen consommé
        row = {
            "site": s.site, "config": n.split("|", 1)[-1], "meteo": s.meteo, "produit": s.produit,
            "techs": "+".join(s.techs), "wacc": s.taux, "reseau": s.reseau, "four": s.four if s.produit == "fer" else None,
            **s.infos, "unite": unite,
            "cout": float(c["total"]) / quantite,  # €/kg d'H₂ ou €/t de fer, hors boulettes et transport
            **{f"{k}_u": float(v) / quantite for k, v in c.items() if k != "total"},
            "pv_mw": cap["pv"], "eolien_mw": cap["eolien"], "electrolyseur_mw_h2": cap["electrolyseur"],
            "electrolyseur_mw_e": cap["electrolyseur"] * V("elec_conso"), "four_t_h": cap["four"],
            "batterie_mw": cap["batterie_mw"], "batterie_mwh": e_cap["batterie"],
            "reservoir_mw": cap["reservoir_mw"], "reservoir_mwh": e_cap["reservoir"],
            "reservoir_h": e_cap["reservoir"] / h2_h, "reservoir_t": e_cap["reservoir"] * V("kg_par_mwh") / 1000,
            "stock_fer_t": e_cap["stock_fer"], "stock_fer_j": e_cap["stock_fer"] / max(fer_horaire(), 1e-9) / 24,
            "fc_pv": float(fc["pv"].mean()), "fc_eolien": float(fc["eolien"].mean()),
            "facteur_charge_electrolyseur": float(prod["electrolyseur"].mean() / cap["electrolyseur"])
            if cap["electrolyseur"] > 1e-6 else 0.0,
            "ecretement": 1 - produit / productible if productible > 1e-6 else 0.0,
            "part_pv": float(prod["pv"].sum() / max(produit + imp.sum(), 1e-9)),
            "part_reseau": float(imp.sum() / max(produit + imp.sum(), 1e-9)),
            "reseau_mwh": float(imp.sum()), "reseau_mw_max": float(imp.max()),
            "elec_mwh": produit + float(imp.sum()),
            # coût moyen de l'électricité du site : PV, éolien, batteries et achats au réseau, par MWh utilisé
            "cout_elec": float(sum(c.get(k, 0.0) for k in ("invest_pv", "exploit_pv", "invest_eolien", "exploit_eolien",
                                                          "invest_batterie", "exploit_batterie", "achat_electricity"))
                               / max(produit + imp.sum(), 1e-9)),
        }
        if s.trace:
            lvl = _serie(sol, "operation_storage_level", "storage_tech", n, "reservoir")
            row.update(j_pv=np.round(journalier(prod["pv"]), 1).tolist(),
                       j_eolien=np.round(journalier(prod["eolien"]), 1).tolist(),
                       j_electrolyseur=np.round(journalier(prod["electrolyseur"]), 1).tolist(),
                       j_reservoir=np.round(np.asarray(journalier(lvl, "last")) / h2_h, 2).tolist())
        rows.append(row)
    return pd.DataFrame(rows)


# --------------------------------------------------------------------------- livraison en Europe

PCI_KG = 33.33  # kWh par kg d'hydrogène (PCI) : 1 000 / kg_par_mwh
NIVEAUX = ("bas", "haut")  # paramètres optimistes et pessimistes d'IRENA (2022) pour 2030
CHAINES = ("gazoduc", "ammoniac_craque", "hydrogene_liquide", "ammoniac")


def _lh(k: str, niveau: str) -> float:
    """Une hypothèse à deux valeurs (bas, haut), ou à une seule."""
    v = H.value(k)
    return float(v[NIVEAUX.index(niveau)]) if isinstance(v, list) else float(v)


def _usine(capex_usd_kw: float, taux: float) -> float:
    """€ par kg d'hydrogène traité par une usine de conversion en ruban : annuité et coût fixe, par kW de PCI."""
    an = capex_usd_kw * V("usd_eur") * (annuite(taux, V("conversion_om_duree")) + V("nh3_om"))
    return an * PCI_KG / N_HOURS


def fret_vrac(site: str) -> float:
    """€ par tonne de vrac (boulettes ou fer briqueté) du site à Rotterdam : rail, ports, affrètement, carburant."""
    if site == "france":
        return 0.0
    mer, terre = float(H.value("distances_mer")[site]), float(H.value("distances_terre")[site])
    carburant = V("fret_carburant") * mer / 1.852 * V("fret_nh3_prix") / V("fret_cargaison")
    return V("usd_eur") * (V("fret_rail") * terre + 2 * V("fret_port") + V("fret_vrac") * mer + carburant)


def chaines_h2(site: str, cout_h2: float, cout_elec: float, taux: float, niveau: str = "bas") -> dict[str, dict]:
    """Coût livré à Rotterdam d'un kg d'hydrogène produit à ``cout_h2`` €/kg, par chaîne, décomposé (€/kg livré).

    ``cout_elec`` : coût de l'électricité du site (€/MWh), qui alimente la synthèse et la liquéfaction ; ``taux`` : coût
    du capital du pays d'origine. ``m`` : kg produits par kg livré (pertes de la chaîne). La France consomme sur
    place ; ``ammoniac`` est de l'ammoniac livré tel quel (en kg d'hydrogène contenu), pour un usage d'ammoniac.
    """
    if site == "france":
        return {"sur_place": {"m": 1.0, "production": cout_h2, "conversion": 0.0, "transport": 0.0, "reconversion": 0.0}}
    usd, pe = V("usd_eur"), V("prix_elec_europe") / 1000
    mer, terre = float(H.value("distances_mer")[site]), float(H.value("distances_terre")[site])
    vers_port = V("gazoduc") * usd * terre / 1000  # hydrogène du site au port, par gazoduc
    synthese = synthese_france(cout_elec, taux, niveau)  # même usine, au coût du capital et à l'électricité du site
    out = {}
    if site == "maroc":
        out["gazoduc"] = {"m": 1.0, "production": cout_h2, "conversion": 0.0,
                          "transport": V("gazoduc") * usd * (terre + V("gazoduc_longueur")) / 1000, "reconversion": 0.0}
    # ammoniac craqué : la chaleur du craqueur brûle une partie de l'ammoniac arrivé
    m = 1 / V("craquage_recuperation") + _lh("craquage_chaleur", niveau) / (V("nh3_rendement") * PCI_KG)
    out["ammoniac_craque"] = {"m": m, "production": m * cout_h2, "conversion": m * synthese,
                              "transport": m * (vers_port + V("navire_nh3") * usd * mer / 1000),
                              "reconversion": _usine(_lh("craquage_capex", niveau), V("wacc_europe"))
                              + V("craquage_elec") * pe}
    jours = mer / (V("vitesse_navire") * 1.852 * 24)
    m = 1 / (1 - V("lh2_evaporation") * jours)
    out["hydrogene_liquide"] = {"m": m, "production": m * cout_h2,
                                "conversion": m * (_usine(_lh("lh2_capex", niveau), taux)
                                                   + _lh("lh2_elec", niveau) * cout_elec / 1000),
                                "transport": m * (vers_port + V("navire_lh2") * usd * mer / 1000),
                                "reconversion": _lh("lh2_regaz_elec", niveau) * pe}
    out["ammoniac"] = {"m": 1.0, "production": cout_h2, "conversion": synthese,
                       "transport": vers_port + V("navire_nh3") * usd * mer / 1000, "reconversion": 0.0}
    return out


def synthese_france(cout_elec: float, taux: float, niveau: str = "bas") -> float:
    """€ par kg d'hydrogène changé en ammoniac (investissement par kW d'ammoniac produit, électricité du site)."""
    return _usine(_lh("nh3_capex", niveau), taux) * V("nh3_rendement") + V("nh3_elec") * cout_elec / 1000


def livraison(res: pd.DataFrame) -> pd.DataFrame:
    """Coût livré à Rotterdam de chaque ligne d'hydrogène de ``res`` (site isolé, PV + éolien + batteries), par chaîne.

    Une ligne par configuration, chaîne et niveau (``bas``/``haut`` : paramètres optimistes et pessimistes d'IRENA
    2022 pour 2030) : postes en €/kg livré, ``total`` ; ``ammoniac`` est comparé à l'ammoniac fait en France
    (``ref_france``) au même coût du capital et à la même année météo.
    """
    h2 = res[(res.produit == "h2") & res.reseau.isna() & (res.techs == "+".join(TECHS))]
    fr = h2[h2.site == "france"].set_index(["famille", "meteo", "wacc"])
    rows = []
    for r in h2.itertuples():
        for niveau in NIVEAUX:
            for chaine, p in chaines_h2(r.site, r.cout, r.cout_elec, r.wacc, niveau).items():
                ref = None
                key = (r.famille, r.meteo, r.wacc)
                if chaine == "ammoniac" and key in fr.index:
                    f = fr.loc[key]
                    ref = float(f.cout + synthese_france(f.cout_elec, r.wacc, niveau))
                rows.append({"site": r.site, "famille": r.famille, "meteo": r.meteo, "wacc": r.wacc, "chaine": chaine,
                             "niveau": niveau, **p, "total": p["production"] + p["conversion"] + p["transport"]
                             + p["reconversion"], "ref_france": ref})
    return pd.DataFrame(rows)


def fer_livre(res: pd.DataFrame, livr: pd.DataFrame) -> pd.DataFrame:
    """€ par tonne de fer préréduit rendu en Europe, par pays d'origine, variante de four et route.

    * ``fer_importe`` : le fer est fait sur le site et voyage (1 t), puis réchauffé au four électrique ;
    * ``h2_importe`` : l'hydrogène voyage (la moins chère de ses chaînes), le four est en Europe, les boulettes
      voyagent (1,4 t) ;
    * ``fer_france`` : fer du site français isolé, boulettes venues du même pays d'origine.

    Mêmes boulettes au même prix partout (rendues au port d'origine) ; année météo de référence.
    """
    fer = res[res.produit == "fer"].set_index(["site", "four"])
    pe, b = V("prix_elec_europe"), V("boulettes_t") * V("boulettes_prix")
    kg_t = V("h2_par_t_dri") * V("kg_par_mwh")
    four_eu = V("four_invest") * (annuite(V("wacc_europe"), V("four_duree")) + V("four_fixe"))
    rows = []
    for (site, four), r in fer.iterrows():
        if site == "france":
            continue
        fr = fer.loc[("france", four)]
        for niveau in NIVEAUX:
            l = livr[(livr.site == site) & (livr.famille == "meteo") & (livr.meteo == ANNEE_REF) & (livr.niveau == niveau)
                     & (livr.chaine != "ammoniac")]
            best = l.loc[l.total.idxmin()]
            routes = {
                "fer_importe": {"site": r.cout, "boulettes": b, "electricite_europe": V("rechauffage_hbi") * pe,
                                "transport": fret_vrac(site)},
                "h2_importe": {"site": 0.0, "hydrogene": kg_t * best.total, "four_europe": four_eu,
                               "electricite_europe": V("elec_dri") * pe, "boulettes": b,
                               "transport": V("boulettes_t") * fret_vrac(site)},
                "fer_france": {"site": fr.cout, "boulettes": b, "transport": V("boulettes_t") * fret_vrac(site)},
            }
            for route, p in routes.items():
                rows.append({"origine": site, "four": four, "niveau": niveau, "route": route,
                             "chaine_h2": best.chaine if route == "h2_importe" else None, **p, "total": sum(p.values())})
    return pd.DataFrame(rows).fillna({"site": 0.0, "hydrogene": 0.0, "four_europe": 0.0, "electricite_europe": 0.0})


if __name__ == "__main__":  # les quatre sites, année météo de référence, coût du capital de référence
    import logging

    logging.disable(logging.WARNING)
    df, t = resoudre([Site(s, s) for s in SITES])
    print(df[["site", "cout", "pv_mw", "eolien_mw", "batterie_mwh", "electrolyseur_mw_e", "reservoir_h",
              "facteur_charge_electrolyseur", "ecretement", "part_pv"]].round(3).to_string(index=False))
    print({k: round(v, 1) if isinstance(v, float) else v for k, v in t.items()})
