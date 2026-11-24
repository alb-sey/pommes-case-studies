"""La France et ses voisins dans un modèle pommes_craft multi-nœuds (TYNDP 2026 NT+, parc fixé).

Données : ``data/europe/`` (construit par ``data/construire_europe.py``), lues avec contrôle d'empreinte. Sept zones :
FR, BE, CH, DE, ES, IT (zone Nord) et GB. Chacune prend un **statut** dans :func:`modele` :

- ``"modele"`` — la zone est modélisée : demande, parc et dispatch horaire (comme :mod:`pommes_cases.systeme_fr`
  pour la France), son prix sort du modèle (dual de l'équilibre) ;
- ``"prix"`` — la zone est résumée par un **prix exogène** : elle achète et vend sans limite à ce prix, dans la limite
  des capacités d'échange avec les zones modélisées (c'est le modèle « France seule » quand seule FR est modélisée) ;
- ``"fixe"`` — la zone n'est pas dans le modèle : ses échanges avec les zones modélisées sont ceux du TYNDP, imposés.

Les échanges avec les pays hors des sept zones sont toujours ceux du TYNDP, imposés heure par heure. Les liaisons
entre zones sont un modèle de transport (capacité dans chaque sens, sans lois de Kirchhoff ni pertes).

Dans une zone modélisée : nucléaire (disponibilité hebdomadaire tirée de la production du TYNDP), centrales
thermiques une par une (combustible, CO₂, coût variable du CommonData ; turbines à hydrogène au prix ``valeur_h2``),
PV, éolien (facteurs de charge du PECD 2026 au même WS), lacs (énergie de chaque semaine), STEP, batteries,
effacements par bande de prix, électrolyseurs en tranches qui achètent sous leur seuil de prix (courbe de demande lue
dans les sorties du TYNDP), défaillance à 3 000 €/MWh, et, si on lui donne une capacité (clés ``capacite_fer_air``
et ``energie_fer_air``, absentes du TYNDP), un stockage de longue durée de type fer-air (cas G) ;
le reste (demande, recharge des VE, pompes à chaleur, fil de l'eau, autres productions) est pris tel quel dans le TYNDP.
Un WS hors des trois publiés par le TYNDP (scan des 30 WS, cas G) : facteurs de charge du PECD de ce WS, demande,
flux et lacs remplacés par la moyenne horaire des WS publiés (noté dans ``model.meta["ws_moyenne_horaire"]``).

Usage (voir le cas F) :

    from pommes_cases import europe as E
    from pommes_cases.solve import solve_with_extra_constraints
    m = E.modele("eu", 2035, ["WS037"])                                   # les sept zones modélisées
    lp = solve_with_extra_constraints(m, E.hooks(m))
    prix = E.prix_zones(m, lp)                                            # {zone: {year_op: 8 760 prix}}
    m2 = E.modele("fr", 2035, ["WS037"], statuts=E.statuts("FR"), ntc={("FR", "ES"): 6000})   # France seule

Ce que le modèle ne voit pas : réseau intérieur, contraintes dynamiques des centrales, réserves, aléas ; hydrogène à
valeur fixe (pas de réseau ni de stockage d'hydrogène), avec en option des **tranches de rareté** sur les turbines à
H₂ (:func:`tranches_h2`, ``raretes_h2``) pour les heures où le prix du H₂ s'envole (TYNDP 2040) ;
STEP à boucle ouverte sans leurs apports naturels ; prévision
parfaite. Piège de pommes (0.11) : une zone sans ``LoadShedding`` déleste gratuitement et sans limite — chaque zone
en a un, à zéro pour une zone au prix exogène.
"""

from __future__ import annotations

import tempfile
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd
import polars as pl
import xarray as xr
from pommes_craft import (Area, ConversionTechnology, Demand, EconomicHypothesis, Link, LoadShedding, NetImport,
                          Spillage, StorageTechnology, TimeStepManager, TransportTechnology)
from pommes_craft.core.model import EnergyModel

from ._donnees import IntegrityError, read_checked, resources
from .blocks import hourly_frame
from .meteo import load_meteo, ws_poids

REPO = Path(__file__).resolve().parent.parent
DIRS = (REPO / "data" / "europe",)
N_HOURS = 8760
ZONES = ("FR", "BE", "CH", "DE", "ES", "IT", "GB")
ELEC, H2 = "electricity", "hydrogene"
VRE = ("pv", "pv_toiture", "eolien_terrestre", "eolien_mer")
VALEUR_H2 = 60.0      # €/MWh d'H₂, la valeur calée de systeme_fr (VALEUR_H2_CALEE) ; le TYNDP 2035 : 58,3
RARETES_H2: tuple = ()  # tranches de rareté des turbines H₂ : [(part de la capacité, marge €/MWh H₂), ...] ; vide = aucune
DEFAILLANCE = 3000.0  # €/MWh
HURDLE = 0.01         # €/MWh par MWh transporté : départage les flux de sens opposés sans changer les prix
RENDEMENT_STEP = 0.75     # rendement d'un cycle (pompage puis turbinage)
RENDEMENT_BATTERIE = 0.9  # rendement d'un cycle
RENDEMENT_FER_AIR = 0.45  # rendement d'un cycle d'un stockage de 100 h fer-air (DOE 2023, cas G)
DISSIPATION_FER_AIR = 0.0  # part de l'énergie stockée perdue par heure (aucune donnée de système : 0)


class EuropeIntegrityError(IntegrityError):
    """Un fichier de ``data/europe/`` ne correspond pas à l'empreinte de son datapackage."""


def _lire(nom: str) -> pd.DataFrame:
    res = resources(DIRS, "europe")
    if nom not in res:
        raise KeyError(f"{nom} absent de data/europe (refaire : python data/construire_europe.py)")
    return read_checked(res[nom], EuropeIntegrityError)


def ws_publies(annee: int) -> list[str]:
    return list(ws_poids(annee))


def parc(annee: int, zone: str) -> dict[str, float]:
    """Les valeurs de ``eu_parc`` d'une zone (``"EU"`` : combustibles, CO₂, capacités d'échange) pour une année."""
    p = _lire("eu_parc")
    p = p[(p.annee == annee) & (p.zone == zone)]
    if p.empty:
        raise KeyError(f"eu_parc : rien pour {zone} {annee}")
    return dict(zip(p.cle, p.valeur))


def ntc_tyndp(annee: int) -> dict[tuple[str, str], float]:
    """Capacités d'échange (MW) entre les sept zones, dans chaque sens : ``{(de, vers): MW}``."""
    return {tuple(k.split("_")[1:]): v for k, v in parc(annee, "EU").items() if k.startswith("ntc_")}


def horaire(annee: int, meteo: str, zone: str) -> pd.DataFrame:
    h = _lire("eu_horaire")
    sel = h[(h.annee == annee) & (h.meteo == meteo) & (h.zone == zone)].sort_values("hour")
    if sel.empty:
        # WS hors des trois publiés (ex. scan des 30 WS du cas G) : moyenne heure par heure des WS publiés de la zone
        g = h[(h.annee == annee) & (h.zone == zone)]
        if g.empty:
            raise KeyError(f"eu_horaire : rien pour {zone} {annee} ; WS publiés : {ws_publies(annee)}")
        cols = [c for c in g.columns if c not in ("annee", "meteo", "zone", "hour")]
        sel = g.groupby("hour", sort=True)[cols].mean().reset_index()
    if len(sel) != N_HOURS:
        raise KeyError(f"eu_horaire : {len(sel)} heures pour {zone} {annee} {meteo} au lieu de {N_HOURS} ; "
                       f"WS publiés : {ws_publies(annee)}")
    return sel


def flux_tyndp(annee: int, meteo: str, de: str, vers: str) -> np.ndarray:
    """Flux horaire du TYNDP de ``de`` vers ``vers`` (MW, < 0 dans l'autre sens ; 0 sans liaison).

    WS hors des trois publiés : moyenne heure par heure des WS publiés de l'année."""
    f = _lire("eu_flux")
    sel = f[(f.annee == annee) & (f.meteo == meteo)].sort_values("hour")
    if sel.empty:
        g = f[f.annee == annee]
        cols = [c for c in g.columns if c not in ("annee", "meteo", "hour")]
        sel = g.groupby("hour", sort=True)[cols].mean().reset_index()
    a, b = sorted((de, vers))
    col = f"{a}>{b}"
    if col not in sel.columns:
        return np.zeros(N_HOURS)
    x = sel[col].to_numpy(float)
    return x if a == de else -x


def hebdo(annee: int, zone: str) -> pd.DataFrame:
    w = _lire("eu_hebdo")
    return w[(w.annee == annee) & (w.zone == zone)]


# --------------------------------------------------------------------------- entrées d'une zone


@dataclass
class EntreesZone:
    """Entrées horaires d'une zone modélisée pour une année d'exploitation (MW ; facteurs de charge par unité)."""

    demande_nette: np.ndarray      # demande + VE + PAC + export vers l'extérieur − productions prises telles quelles
    cf: dict[str, np.ndarray]
    nucleaire_dispo: np.ndarray
    lac_hebdo: np.ndarray          # MWh turbinables par semaine de 168 h (53 valeurs)


def entrees(annee: int, meteo: str, zone: str, statuts: dict[str, str]) -> EntreesZone:
    """La zone ``zone`` sous le WS ``meteo`` ; les échanges avec les zones au statut ``"fixe"`` sont imposés."""
    h = horaire(annee, meteo, zone)
    dem = (h.demande + h.ve + h.pac + h.export_ext - h.fixe).to_numpy(float)
    for z, s in statuts.items():
        if s == "fixe" and z != zone:
            dem = dem + flux_tyndp(annee, meteo, zone, z)
    m = load_meteo(zone, annee, meteo).to_pandas()
    p = parc(annee, zone)
    w = hebdo(annee, zone)
    cap = p.get("capacite_nucleaire", 0.0)
    dispo = np.ones(N_HOURS)
    if cap > 0:  # enveloppe : maximum de chaque semaine sur les WS publiés, rapporté à la capacité (comme systeme_fr)
        env = w.groupby("semaine").nucleaire_max.max().sort_index().to_numpy(float)
        dispo = np.clip(np.repeat(env, 168)[:N_HOURS] / cap, 0, 1)
    lac = w[w.meteo == meteo].sort_values("semaine").lac_mwh.to_numpy(float)
    if len(lac) == 0:  # WS hors des trois publiés : énergie hebdomadaire moyenne des WS publiés
        lac = w.groupby("semaine")["lac_mwh"].mean().sort_index().to_numpy(float)
    return EntreesZone(demande_nette=dem, cf={k: np.nan_to_num(m[k].to_numpy(float)) for k in VRE},
                       nucleaire_dispo=dispo, lac_hebdo=lac)


def statuts(*modelees: str, autres: str = "prix") -> dict[str, str]:
    """``statuts("FR", "ES")`` : FR et ES modélisées, les autres zones au statut ``autres``."""
    return {z: ("modele" if z in modelees else autres) for z in ZONES}


def prix_tyndp(annee: int, ws: list[str], zones=ZONES, jeu: str = "tyndp2026", scenario: str = "NT+") -> dict:
    """Prix exogènes des zones (``{zone: {year_op: 8 760 prix}}``, year_op = 1, 2… dans l'ordre de ``ws``)."""
    from .prices import load_prices

    return {z: {i: load_prices(jeu, scenario, z, annee, w)["import_price"].to_numpy().astype(float) for i, w in enumerate(ws, 1)}
            for z in zones}


# --------------------------------------------------------------------------- modèle


def _frame(year_ops: list[int], values: dict, column: str) -> pl.DataFrame:
    return pl.concat([hourly_frame(values[y], y, column) for y in year_ops])


def _fixe(nom: str, mw: float, **kw) -> ConversionTechnology:
    return ConversionTechnology(name=nom, life_span=1000, power_capacity_investment_min=mw,
                                power_capacity_investment_max=mw, **kw)


def couts_thermiques(p: dict, eu: dict, valeur_h2: float, prix_gaz: float | None = None,
                     prix_co2: float | None = None) -> dict[str, tuple[float, float]]:
    """``{centrale: (MW, coût variable €/MWh élec)}`` des centrales thermiques d'une zone."""
    gaz = eu["prix_gaz"] if prix_gaz is None else prix_gaz
    co2 = eu["prix_co2"] if prix_co2 is None else prix_co2
    out = {}
    for k, mw in p.items():
        if not (k.startswith("th:") and k.endswith(":mw")) or mw <= 0:
            continue
        slug = k.split(":")[1]
        comb = combustible_thermique(p, slug)
        prix = {"gaz": gaz, "hydrogene": valeur_h2}.get(comb, eu.get(f"prix_{comb}"))
        r = p[f"th:{slug}:rendement"]
        out[slug] = (mw, (prix + p[f"th:{slug}:co2"] * co2) / r + p[f"th:{slug}:variable"])
    return out


def combustible_thermique(p: dict, slug: str) -> str:
    """Le combustible d'une centrale thermique de ``eu_parc`` (``th:<slug>:combustible:<comb>``)."""
    return next(c.split(":")[-1] for c in p if c.startswith(f"th:{slug}:combustible:"))


def tranches_h2(p: dict, slug: str, mw: float, cout: float, valeur_h2: float,
                raretes: tuple = ()) -> list[tuple[str, float, float]]:
    """Les tranches d'une turbine à hydrogène : ``[(nom, MW, coût variable €/MWh élec)]``.

    Sans tranche de rareté (``raretes`` vide) : une seule tranche au coût ``cout`` (l'hydrogène à ``valeur_h2``).
    Avec ``raretes = [(part₁, marge₁), …]`` (Σ part ≤ 1) : la part ``1 − Σ part`` de la capacité brûle l'hydrogène à
    ``valeur_h2``, et chaque tranche ``i`` brûle à ``valeur_h2 + margeᵢ`` — les tranches de rareté, qui ne tournent
    que quand le système est à court de tout le reste et font monter le prix. Dans le TYNDP 2040, le prix du H₂ monte
    à 1 490 €/MWh en heures de rareté (soit des turbines H₂ à ≈ 2 830 €/MWh élec) : c'est cette marge que le modèle
    à parc fixé représente (en 2030/2035 le TYNDP n'a pas de rareté H₂ : prix du H₂ ≤ 76 / 161 €/MWh).
    """
    if not raretes or combustible_thermique(p, slug) != "hydrogene":
        return [(slug, mw, cout)]
    r = p[f"th:{slug}:rendement"]
    var = p[f"th:{slug}:variable"]
    out = [(slug, mw * (1.0 - sum(part for part, _ in raretes)), cout)]
    for i, (part, marge) in enumerate(raretes, start=1):
        out.append((f"{slug}_rarete{i}", mw * part, (valeur_h2 + marge) / r + var))
    return [(n, c, v) for n, c, v in out if c > 0]


def tranches_electrolyse(p: dict, valeur_h2: float, mode: str = "tyndp") -> list[tuple[float, float]]:
    """Tranches d'électrolyseurs ``[(part de la capacité, seuil €/MWh élec)]``.

    ``"tyndp"`` : la courbe de demande lue dans les sorties du TYNDP (``ely:k`` de ``eu_parc`` ; voir
    ``data/construire_europe.py``) ; ``"valeur"`` : une seule tranche au seuil ``valeur_h2 × rendement`` (hydrogène à
    valeur fixe, comme :mod:`pommes_cases.systeme_fr` — fait un plateau de prix à ce seuil).
    """
    if mode == "valeur" or "ely:1:part" not in p:
        return [(1.0, valeur_h2 * p["rendement_electrolyse"])]
    out, k = [], 1
    while f"ely:{k}:part" in p:
        out.append((p[f"ely:{k}:part"], p[f"ely:{k}:seuil"]))
        k += 1
    return out


def modele(name: str, annee: int, ws: list[str], *, statuts: dict[str, str] | None = None,
           prix: dict | None = None, ntc: dict | None = None, capacites: dict | None = None,
           valeur_h2: float = VALEUR_H2, electrolyse: str = "tyndp", defaillance: float = DEFAILLANCE,
           prix_gaz: float | None = None,
           prix_co2: float | None = None, ve=None, folder: Path | None = None,
           rendement_step: float = RENDEMENT_STEP, rendement_batterie: float = RENDEMENT_BATTERIE,
           hurdle: float = HURDLE, achat_h2: float | None = None,
           raretes_h2: tuple = RARETES_H2, rendement_fer_air: float = RENDEMENT_FER_AIR,
           dissipation_fer_air: float = DISSIPATION_FER_AIR) -> EnergyModel:
    """Le modèle multi-nœuds de ``annee``, une année d'exploitation par WS de ``ws`` (1, 2…).

    ``statuts`` : ``{zone: "modele" | "prix" | "fixe"}`` (défaut : les sept modélisées). ``prix`` : prix des zones au
    statut ``"prix"`` (``{zone: {year_op: 8 760 prix}}`` ; défaut : :func:`prix_tyndp`). ``ntc`` : capacités d'échange
    qui remplacent celles du TYNDP (``{(de, vers): MW}``). ``capacites`` : ``{zone: {clé de eu_parc: valeur}}``, par
    exemple ``{"FR": {"capacite_batterie": 5000, "capacite_batterie_gwh": 10000}}``. ``valeur_h2`` : prix de
    l'hydrogène brûlé par les turbines (€/MWh) ; ``electrolyse`` : courbe de demande des électrolyseurs
    (:func:`tranches_electrolyse`). ``prix_gaz`` et ``prix_co2`` remplacent ceux du TYNDP (€/MWh PCI, €/t). ``ve`` :
    ``(Flotte, année des profils)`` de :mod:`pommes_cases.systeme_fr` — la recharge des voitures françaises du TYNDP est
    retirée de la demande et remplacée par cette flotte, naturelle ou pilotée (cas B face à des voisins modélisés).
    ``rendement_step``, ``rendement_batterie`` : rendements d'un cycle ; ``hurdle`` : coût par MWh transporté (€/MWh),
    qui départage les flux de sens opposés. ``achat_h2`` : si donné, les zones modélisées peuvent importer de
    l'hydrogène à ce prix (€/MWh H₂) — pour une turbine de secours à hydrogène dont le combustible est exogène
    (cas G) ; sinon l'hydrogène ne peut que sortir (vente à 0) ou être produit par les électrolyseurs.
    ``raretes_h2`` : tranches de rareté des turbines à hydrogène, ``[(part de la capacité, marge €/MWh H₂), …]``
    (:func:`tranches_h2`), pour reproduire les heures de rareté où le prix du H₂ s'envole (TYNDP 2040) ; vide par
    défaut, les turbines H₂ brûlant à ``valeur_h2`` sans marge.
    ``rendement_fer_air``, ``dissipation_fer_air`` : rendement d'un cycle et perte horaire (part de l'énergie stockée)
    du stockage fer-air, présent seulement dans les zones dont ``capacites`` donne ``capacite_fer_air`` (MW électriques,
    en charge comme en décharge) et ``energie_fer_air`` (MWh électriques rendus) ; la borne de charge est un crochet
    (:func:`fer_air_hook`, compris dans :func:`hooks`).
    """
    st = {z: "modele" for z in ZONES} | (statuts or {})
    modelees = [z for z in ZONES if st[z] == "modele"]
    prixees = [z for z in ZONES if st[z] == "prix"]
    if not modelees:
        raise ValueError("aucune zone modélisée")
    year_ops = list(range(1, len(ws) + 1))
    if prixees and prix is None:
        prix = prix_tyndp(annee, ws, prixees)
    eu = parc(annee, "EU")
    lignes = ntc_tyndp(annee) | (ntc or {})
    folder = Path(tempfile.mkdtemp(prefix=f"pommes_{name}_")) if folder is None else folder
    pilotee = ve is not None and ve[0].pilotee
    model = EnergyModel(name=name, folder=folder, hours=list(range(N_HOURS)), year_ops=year_ops, year_invs=[1],
                        year_decs=[1001], modes=[], resources=[ELEC, H2] + (["ve"] if pilotee else []))
    entrees_z, areas, lacs, fer_air = {}, {}, [], {}
    with model.context():
        EconomicHypothesis("eco", discount_rate=0.0, year_ref=1, planning_step=1)
        TimeStepManager("pas", time_step_duration=1.0, operation_year_duration=float(N_HOURS))
        for z in modelees:
            p = parc(annee, z) | (capacites or {}).get(z, {})
            ez = {y: entrees(annee, w, z, st) for y, w in zip(year_ops, ws)}
            if ve is not None and z == "FR":
                from . import systeme_fr as SF
                nat = 0.0 if pilotee else SF.recharge_naturelle(*ve)
                for y, w in zip(year_ops, ws):
                    ez[y].demande_nette = ez[y].demande_nette - horaire(annee, w, z).ve.to_numpy(float) + nat
            entrees_z[z] = ez
            a = areas[z] = Area(z)
            a.add_component(Demand(name="demande", resource=ELEC,
                                   demand=_frame(year_ops, {y: ez[y].demande_nette for y in year_ops}, "demand")))
            a.add_component(LoadShedding(name="defaillance", resource=ELEC, cost=defaillance))
            a.add_component(Spillage(name="ecretement", resource=ELEC, cost=0.0, max_capacity=1e7))
            a.add_component(LoadShedding(name="delestage_h2", resource=H2, max_capacity=0.0))
            a.add_component(Spillage(name="ecretement_h2", resource=H2, max_capacity=0.0))
            if p.get("capacite_nucleaire", 0) > 0:
                cout = eu["prix_nucleaire"] / eu["rendement_nucleaire"] + eu["variable_nucleaire"]
                a.add_component(_fixe("nucleaire", p["capacite_nucleaire"], factor={ELEC: 1.0}, variable_cost=cout,
                                      availability=_frame(year_ops, {y: ez[y].nucleaire_dispo for y in year_ops},
                                                          "availability")))
            for slug, (mw, cout) in couts_thermiques(p, eu, valeur_h2, prix_gaz, prix_co2).items():
                for nom, cap, c in tranches_h2(p, slug, mw, cout, valeur_h2, raretes_h2):
                    a.add_component(_fixe(nom, cap, factor={ELEC: 1.0}, variable_cost=c))
            for t in VRE:
                if p.get(f"capacite_{t}", 0) > 0:
                    a.add_component(_fixe(t, p[f"capacite_{t}"], factor={ELEC: 1.0}, availability=_frame(
                        year_ops, {y: ez[y].cf[t] for y in year_ops}, "availability")))
            if p.get("capacite_lac", 0) > 0:
                a.add_component(_fixe("lac", p["capacite_lac"], factor={ELEC: 1.0}))
                lacs.append(z)
            # STEP et batteries : puissance et énergie en unités internes (l'électricité absorbée), rendement à la
            # sortie. Fer-air : puissance et énergie électriques rendues, d'où capacités internes ÷ rendement, et la
            # charge bornée à la même puissance électrique par fer_air_hook.
            fa_mw, fa_mwh = p.get("capacite_fer_air", 0), p.get("energie_fer_air", 0)
            if fa_mw > 0 and fa_mwh > 0:
                fer_air[z] = fa_mw
            for t, rend, mw, e, diss in (
                    ("step", rendement_step, p.get("capacite_step", 0), p.get("energie_step", 0), 0.0),
                    ("batterie", rendement_batterie, p.get("capacite_batterie", 0), p.get("capacite_batterie_gwh", 0), 0.0),
                    ("fer_air", rendement_fer_air, fa_mw / rendement_fer_air, fa_mwh / rendement_fer_air,
                     dissipation_fer_air)):
                if mw > 0 and e > 0:
                    a.add_component(StorageTechnology(
                        name=t, factor_in={ELEC: -1.0}, factor_out={ELEC: rend}, factor_keep={ELEC: 0.0},
                        dissipation=diss, life_span=1000, power_capacity_investment_min=mw,
                        power_capacity_investment_max=mw, energy_capacity_investment_min=e,
                        energy_capacity_investment_max=e))
            k = 1
            while f"dsr:{k}:mw" in p:
                a.add_component(_fixe(f"effacement_{k}", p[f"dsr:{k}:mw"], factor={ELEC: 1.0},
                                      variable_cost=p[f"dsr:{k}:prix"]))
                k += 1
            if p.get("capacite_electrolyse", 0) > 0:
                for k, (part, seuil) in enumerate(tranches_electrolyse(p, valeur_h2, electrolyse), start=1):
                    # la tranche achète l'électricité tant que son prix est sous ``seuil`` : coût variable −seuil,
                    # l'hydrogène produit sort par ``vente_h2`` à prix nul
                    a.add_component(_fixe(f"electrolyse_{k}", p["capacite_electrolyse"] * part, variable_cost=-seuil,
                                          factor={ELEC: -1.0, H2: p["rendement_electrolyse"]}))
            if achat_h2 is None:
                a.add_component(NetImport(name="vente_h2", resource=H2, export_price=0.0, max_yearly_energy_import=0.0))
            else:  # achat d'hydrogène exogène (turbine de secours du cas G)
                a.add_component(NetImport(name="vente_h2", resource=H2, import_price=float(achat_h2), export_price=0.0))
            a.add_component(NetImport(name="import_elec", resource=ELEC, max_yearly_energy_import=0.0,
                                      max_yearly_energy_export=0.0))
            if pilotee and z == "FR":
                from . import systeme_fr as SF
                a.add_component(LoadShedding(name="delestage_ve", resource="ve", max_capacity=0.0))
                a.add_component(Spillage(name="ecretement_ve", resource="ve", max_capacity=0.0))
                SF.add_ev(a, year_ops, ve[0], ve[1])
        for z in prixees:
            a = areas[z] = Area(z)
            pe = _frame(year_ops, prix[z], "import_price")
            a.add_component(NetImport(name="marche", resource=ELEC, import_price=pe,
                                      export_price=pe.rename({"import_price": "export_price"})))
            a.add_component(NetImport(name="import_h2", resource=H2, max_yearly_energy_import=0.0,
                                      max_yearly_energy_export=0.0))
            for r in (ELEC, H2):
                a.add_component(LoadShedding(name=f"delestage_{r}", resource=r, max_capacity=0.0))
                a.add_component(Spillage(name=f"ecretement_{r}", resource=r, max_capacity=0.0))
        liens = {}
        for (de, vers), mw in sorted(lignes.items()):
            if de not in areas or vers not in areas or (st[de] != "modele" and st[vers] != "modele"):
                continue
            tt = TransportTechnology(name="ligne", resource=ELEC, life_span=1000, invest_cost=0.0, fixed_cost=0.0,
                                     finance_rate=0.0, hurdle_costs=hurdle, power_capacity_investment_min=float(mw),
                                     power_capacity_investment_max=float(mw))
            lk = Link(name=f"{de}_{vers}", area_from=areas[de], area_to=areas[vers])
            lk.add_transport_technology(tt)
            liens[(de, vers)] = float(mw)
    model.meta = {"annee": annee, "ws": dict(zip(year_ops, ws)), "statuts": st, "entrees": entrees_z, "liens": liens, "lacs": lacs,
                  "fer_air": fer_air, "prix_exogenes": prix or {}, "poids": _poids(annee, ws),
                  "ws_moyenne_horaire": [w for w in ws if w not in ws_publies(annee)]}
    return model


def _poids(annee: int, ws: list[str]) -> dict[int, float]:
    """Poids des années d'exploitation : ceux du TYNDP si ``ws`` est l'ensemble des WS publiés, sinon égaux."""
    p = ws_poids(annee)
    if set(ws) == set(p):
        return {i: p[w] for i, w in enumerate(ws, 1)}
    return {i: 1 / len(ws) for i in range(1, len(ws) + 1)}


def lake_hook(model: EnergyModel):
    """Les lacs de chaque zone modélisée : énergie turbinée de chaque semaine bornée par celle du TYNDP (même WS)."""
    ez = model.meta["entrees"]

    def hook(lp, params):
        conv = lp.variables["operation_conversion_power"]
        semaine = xr.DataArray(np.arange(N_HOURS) // 168, dims="hour", coords={"hour": params.hour.values},
                               name="semaine")  # nommée : la dimension du groupby porte ce nom (sinon « group »)
        for z in model.meta["lacs"]:
            e = ez[z]
            prod = conv.sel(area=z, conversion_tech="lac")
            budget = xr.DataArray(np.array([e[int(y)].lac_hebdo for y in params.year_op.values]).T,
                                  dims=("semaine", "year_op"),
                                  coords={"semaine": np.arange(53), "year_op": params.year_op.values})
            lp.add_constraints(prod.groupby(semaine).sum() <= budget, name=f"lac_hebdo_{z}")

    return hook


def fer_air_hook(model: EnergyModel):
    """La charge du fer-air de chaque zone bornée à sa puissance électrique (``capacite_fer_air``), comme la décharge :
    la capacité de pommes, commune aux deux et en unités internes, vaut ``capacite_fer_air / rendement``."""
    fa = model.meta.get("fer_air", {})
    if not fa:
        return None

    def hook(lp, params):
        p_in = lp.variables["operation_storage_power_in"]
        for z, mw in fa.items():
            lp.add_constraints(p_in.sel(area=z, storage_tech="fer_air") <= mw, name=f"fer_air_charge_{z}")

    return hook


def hooks(model: EnergyModel, *autres):
    """Le crochet à passer à ``solve_with_extra_constraints`` : les lacs, la charge du fer-air, puis ``autres``."""
    fns = (lake_hook(model), fer_air_hook(model)) + autres

    def hook(lp, params):
        for f in fns:
            if f is not None:
                f(lp, params)
    return hook


# --------------------------------------------------------------------------- lecture des résultats


def prix_zones(model: EnergyModel, lp) -> dict[str, dict[int, np.ndarray]]:
    """Prix horaire de chaque zone (€/MWh) : dual de l'équilibre d'une zone modélisée, prix imposé sinon."""
    d = lp.dual["operation_adequacy_constraint"].sel(resource=ELEC)
    out = {}
    for z, s in model.meta["statuts"].items():
        if s == "modele":
            out[z] = {int(y): np.asarray(d.sel(area=z, year_op=y).values, float) for y in d.year_op.values}
        elif s == "prix":
            out[z] = model.meta["prix_exogenes"][z]
    return out


def flux(model: EnergyModel, lp) -> dict[tuple[str, str], dict[int, np.ndarray]]:
    """Flux net horaire (MW) sur chaque frontière modélisée, de ``de`` vers ``vers`` (``de < vers`` en ordre alphabétique)."""
    v = lp.solution["operation_transport_power"]
    dims = [d for d in v.dims if d not in ("hour", "year_op")]
    out = {}
    for (de, vers) in model.meta["liens"]:
        a, b = sorted((de, vers))
        if (a, b) in out:
            continue
        x = {}
        for y in v.year_op.values:
            sel = lambda s, t: _sel_lien(v, f"{s}_{t}", dims, y)  # noqa: E731
            x[int(y)] = sel(a, b) - sel(b, a)
        out[(a, b)] = x
    return out


def _sel_lien(v, nom: str, dims: list[str], y) -> np.ndarray:
    lk = [d for d in dims if "link" in d][0]
    if nom not in v[lk].values:
        return np.zeros(N_HOURS)
    x = v.sel({lk: nom, "year_op": y})
    for d in x.dims:
        if d != "hour":
            x = x.sum(d)
    return np.asarray(x.values, float)


def cout_total(lp) -> float:
    """Coût d'exploitation du système modélisé (€/an, toutes années d'exploitation additionnées), échanges au prix
    exogène compris : la valeur de l'objectif."""
    return float(lp.objective.value)


def couts_par_annee(model: EnergyModel, lp) -> dict[int, float]:
    """Coût d'exploitation par année d'exploitation (€), sommé sur toutes les zones (achats au prix exogène compris)."""
    t = lp.solution["annualised_totex"]
    return {int(y): float(t.sel(year_op=y).sum()) for y in t.year_op.values}


def rente_par_mw(p_de: np.ndarray, p_vers: np.ndarray) -> tuple[float, float]:
    """Rente de congestion d'un MW de capacité dans chaque sens (€/MW/an) : ``Σ (p_vers − p_de)⁺`` et ``Σ (p_de − p_vers)⁺``.

    Pour une capacité ``C`` dans chaque sens, la formule du TYNDP s'écrit ``C_de→vers × r1 + C_vers→de × r2``.
    """
    d = np.asarray(p_vers, float) - np.asarray(p_de, float)
    return float(np.clip(d, 0, None).sum()), float(np.clip(-d, 0, None).sum())


def bilan_zones(model: EnergyModel, lp) -> pd.DataFrame:
    """Une ligne par zone modélisée et par année d'exploitation : prix, demande, productions, échanges, défaillance."""
    sol = lp.solution
    conv = sol["operation_conversion_power"]
    shed = sol["operation_load_shedding_power"].sel(resource=ELEC)
    spill = sol["operation_spillage_power"].sel(resource=ELEC)
    prix = prix_zones(model, lp)
    fl = flux(model, lp)
    rows = []
    for z, ez in model.meta["entrees"].items():
        for y, e in ez.items():
            c = conv.sel(area=z, year_op=y)
            g = {t: c.sel(conversion_tech=t).values for t in c.conversion_tech.values
                 if np.isfinite(c.sel(conversion_tech=t).values).all()}
            th = [t for t in g if t.startswith(("gas_", "hard_", "lignite", "heavy_", "light_", "hydrogen_"))]
            ely = [t for t in g if t.startswith("electrolyse")]
            export = sum((x[y] if a == z else -x[y]) for (a, b), x in fl.items() if z in (a, b))
            pr = prix[z][y]
            rows.append({"zone": z, "year_op": y, "ws": model.meta["ws"][y], "prix_moyen": float(pr.mean()),
                         "prix_ecart_type": float(pr.std()), "heures_prix_bas": int((pr < 10).sum()),
                         "heures_prix_haut": int((pr >= 1000).sum()),
                         "demande_nette_twh": float(e.demande_nette.sum() / 1e6),
                         "nucleaire_twh": float(g.get("nucleaire", np.zeros(1)).sum() / 1e6),
                         "thermique_twh": float(sum(g[t].sum() for t in th) / 1e6),
                         "electrolyse_twh": float(sum(np.abs(g[t]).sum() for t in ely) / 1e6),
                         "export_net_twh": float(np.sum(export) / 1e6) if np.ndim(export) else 0.0,
                         "ecretement_twh": float(spill.sel(area=z, year_op=y).values.sum() / 1e6),
                         "defaillance_gwh": float(shed.sel(area=z, year_op=y).values.sum() / 1e3)})
    return pd.DataFrame(rows)
