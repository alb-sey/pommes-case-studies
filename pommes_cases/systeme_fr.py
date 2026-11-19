"""Le système électrique français d'une année cible, et une flotte de véhicules électriques, dans pommes_craft.

Données : ``data/systeme/`` (TYNDP 2026 NT+, CC BY 4.0, construit par ``data/construire_systeme.py``), lues avec
contrôle d'empreinte. Trois usages :

- :func:`systeme` — les entrées horaires d'une année d'exploitation : demande, facteurs de charge du WS
  (``pommes_cases.meteo``), disponibilité du nucléaire, hydraulique et autres productions ;
- :func:`france_model` — un dispatch horaire de la France, **parc fixé** (pas d'investissement) : nucléaire, gaz,
  fioul, PV, éolien, lacs (énergie hebdomadaire), STEP, batteries, effacements, électrolyseurs (qui achètent quand
  le prix est sous la valeur de l'hydrogène), délestage au coût de la défaillance, et les **échanges** résumés en
  une offre et une demande de l'Europe en paliers (:func:`exchange_hook`). Plusieurs années météo peuvent tenir
  dans une résolution : chacune est une année d'exploitation indépendante ;
- :func:`add_ev` — une flotte de VE pilotée (batterie de la flotte, recharge bornée par les véhicules branchés,
  conduite à servir) ; dans :func:`france_model` ou face à un prix exogène (:func:`price_taker_model`). Une flotte non
  pilotée est une demande fixe (:func:`recharge_naturelle`) : le profil « Fixed » du TYNDP, ou la recharge à
  l'arrivée (:func:`recharge_arrivee`), construite sur les mêmes profils de conduite et de branchement que la flotte
  pilotée.

Ce que le modèle ne voit pas (à dire sur la page de chaque cas) : réseau intérieur, contraintes dynamiques des
centrales (rampes, arrêts, minimum technique), réserves, aléas de disponibilité ; les voisins sont résumés par un prix
horaire et une pente ; prévision parfaite.

Piège de pommes (0.9.0, toujours là en 0.11.0) : dès qu'un ``NetImport`` existe, toute ressource sans ``NetImport`` à elle s'importe
gratuitement ; chaque ressource ajoutée (``ve``, ``hydrogene``) a donc son ``NetImport`` borné à zéro.
"""

from __future__ import annotations

import tempfile
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
import pandas as pd
import polars as pl
import xarray as xr
from pommes_craft import (Area, ConversionTechnology, Demand, EconomicHypothesis, LoadShedding, NetImport, Spillage,
                          StorageTechnology, TimeStepManager)
from pommes_craft.core.model import EnergyModel

from ._donnees import IntegrityError, read_checked, resources
from .blocks import hourly_frame
from .meteo import load_meteo

REPO = Path(__file__).resolve().parent.parent
DIRS = (REPO / "data" / "systeme",)
N_HOURS = 8760
ZONE = "FR"
ELEC, VE, H2 = "electricity", "ve", "hydrogene"
FIL_FIXE = ("fil_eau", "autres_enr", "autres_non_enr")  # productions prises telles quelles (MW)
VRE = ("pv", "pv_toiture", "eolien_terrestre", "eolien_mer")


class SystemeIntegrityError(IntegrityError):
    """Un fichier de ``data/systeme/`` ne correspond pas à l'empreinte de son datapackage."""


def _lire(nom: str) -> pd.DataFrame:
    res = resources(DIRS, "systeme")
    if nom not in res:
        raise KeyError(f"{nom} absent de data/systeme (refaire : python data/construire_systeme.py)")
    return read_checked(res[nom], SystemeIntegrityError)


def parc(annee: int) -> dict[str, float]:
    """Les valeurs de ``fr_parc`` d'une année cible : capacités (MW), prix, rendements, VE, COP…"""
    p = _lire("fr_parc")
    p = p[p.annee == annee]
    if p.empty:
        raise KeyError(f"fr_parc : rien pour {annee}")
    return dict(zip(p.cle, p.valeur))


def horaire(annee: int, meteo: str | None = None) -> pd.DataFrame:
    """Séries horaires du TYNDP 2026 NT+ pour la France (une ou les trois années météo publiées de ``annee``)."""
    h = _lire("fr_horaire")
    h = h[h.annee == annee]
    if meteo is not None:
        h = h[h.meteo == meteo]
    if h.empty:
        raise KeyError(f"fr_horaire : rien pour {annee} {meteo} ; WS publiés : {sorted(_lire('fr_horaire').meteo.unique())}")
    return h.sort_values(["meteo", "hour"])


def ws_publies(annee: int) -> list[str]:
    return sorted(horaire(annee).meteo.unique())


def profils_ve() -> pd.DataFrame:
    return _lire("fr_ve_profils")


# --------------------------------------------------------------------------- entrées d'une année


@dataclass
class Annee:
    """Entrées horaires d'une année d'exploitation (MW, ou par unité pour les facteurs de charge)."""

    demande: np.ndarray                      # demande fixe (hors VE et électrolyse)
    cf: dict[str, np.ndarray]                # pv, pv_toiture, eolien_terrestre, eolien_mer
    nucleaire_dispo: np.ndarray              # part de la capacité disponible
    fixe: np.ndarray                         # fil de l'eau + autres EnR + autres non EnR, injectés tels quels
    lac_hebdo: np.ndarray                    # énergie turbinable par semaine (MWh), semaines de 168 h
    temperature: np.ndarray | None = None
    infos: dict = field(default_factory=dict)


def _hebdo(x: np.ndarray) -> np.ndarray:
    return np.add.reduceat(x, np.arange(0, N_HOURS, 168))


def communs(annee: int) -> dict[str, np.ndarray]:
    """Hydraulique, autres productions et disponibilité du nucléaire : moyenne des trois WS publiés.

    La disponibilité du nucléaire est l'enveloppe hebdomadaire de sa production dans le TYNDP (maximum de chaque
    semaine, sur les trois WS, rapporté à la capacité) : elle porte le calendrier des arrêts pour maintenance. Le
    maximum sur les WS, et non la moyenne : une semaine douce d'un WS, le nucléaire y module sous sa disponibilité.
    """
    h = horaire(annee)
    cap = parc(annee)["capacite_nucleaire"]
    out = {"fixe": 0.0, "lac": 0.0, "nucleaire_dispo": 0.0}
    ws = ws_publies(annee)
    for w in ws:
        x = h[h.meteo == w]
        out["fixe"] = out["fixe"] + sum(x[c].to_numpy(float) for c in FIL_FIXE) / len(ws)
        out["lac"] = out["lac"] + x["lac"].to_numpy(float) / len(ws)
        nuc = x["nucleaire"].to_numpy(float)
        env = np.repeat(np.maximum.reduceat(nuc, np.arange(0, N_HOURS, 168)), 168)[:N_HOURS]
        out["nucleaire_dispo"] = np.maximum(out["nucleaire_dispo"], np.clip(env / cap, 0, 1))
    out["lac_hebdo"] = _hebdo(out.pop("lac"))
    return out


def ve_tyndp(annee: int) -> np.ndarray:
    """Recharge nette des VE dans le TYNDP (MW, moyenne des WS publiés) : la flotte du scénario, telle qu'il l'a pilotée."""
    h = horaire(annee)
    return (h.ve_charge - h.ve_decharge).groupby(h.hour).mean().to_numpy(float)


def systeme(annee: int, meteo: str, demande: np.ndarray | None = None) -> Annee:
    """L'année ``annee`` sous le scénario météo ``meteo`` : facteurs de charge et température du WS (PECD 2026).

    ``demande`` : demande fixe en MW (hors VE et électrolyse) ; par défaut, la demande native du TYNDP pour ce WS,
    qui n'existe que pour les trois WS publiés (les autres : la reconstruire, cas C).
    """
    m = load_meteo("FR", annee, meteo).to_pandas()
    if demande is None:
        demande = horaire(annee, meteo)["demande_native"].to_numpy(float)
    c = communs(annee)
    return Annee(demande=np.asarray(demande, float), cf={k: m[k].to_numpy(float) for k in VRE},
                 nucleaire_dispo=c["nucleaire_dispo"], fixe=c["fixe"], lac_hebdo=c["lac_hebdo"],
                 temperature=m["temperature"].to_numpy(float), infos={"annee": annee, "meteo": meteo})


# --------------------------------------------------------------------------- VE


@dataclass(frozen=True)
class Flotte:
    """Une flotte de voitures électriques (valeurs par véhicule ; défauts : TYNDP 2026 NT+ de l'année)."""

    vehicules: float                 # nombre de véhicules
    energie_kwh: float               # électricité soutirée par véhicule et par an (à la borne)
    borne_kw: float                  # puissance de charge moyenne par véhicule branché
    fenetre_kwh: float               # énergie de batterie que le pilotage peut décaler, par véhicule
    rendement: float = 0.94          # charge : kWh dans la batterie par kWh soutiré
    pilotee: bool = True
    profil: str = "tyndp"            # non pilotée : « tyndp » (profil Fixed du TYNDP) ou « arrivee » (recharge à l'arrivée)

    @classmethod
    def tyndp(cls, annee: int, vehicules: float | None = None, fenetre_kwh: float = 16.0, pilotee: bool = True,
              profil: str = "tyndp"):
        p = parc(annee)
        bk = p["ve_part_domicile"] * p["ve_borne_domicile_kw"] * p["ve_borne_domicile_par_ve"] + \
            (1 - p["ve_part_domicile"]) * p["ve_borne_rue_kw"] * p["ve_borne_rue_par_ve"]
        return cls(vehicules=p["ve_nombre"] if vehicules is None else vehicules,
                   energie_kwh=p["ve_energie"] * 1000 / p["ve_nombre"], borne_kw=bk, fenetre_kwh=fenetre_kwh,
                   rendement=p["ve_rendement_charge"], pilotee=pilotee, profil=profil)


def _jour0_donnees() -> int:
    """Le jour de la semaine du 1er janvier de l'année du TYNDP, déduit de sa demande native.

    Le TYNDP ne publie pas de calendrier, mais sa demande en a un : pour chaque année cible et chaque WS publié,
    la demande découpée en 52 semaines de 7 jours a ses deux jours les plus bas aux indices 5 et 6 (samedi et
    dimanche), donc l'année du TYNDP commence un lundi et ``jour0 = 0``. Levé si un WS contredit les autres, ou si
    le week-end n'est pas deux jours consécutifs.
    """
    paires = set()
    for annee in sorted(_lire("fr_horaire").annee.unique()):
        for w in ws_publies(annee):
            d = horaire(annee, w)["demande_native"].to_numpy(float)
            by = [d[:364 * 24].reshape(52, 7, 24)[:, j].mean() for j in range(7)]
            paires.add(frozenset(sorted(range(7), key=lambda j: by[j])[:2]))
    if len(paires) != 1:
        raise SystemeIntegrityError(f"fr_horaire : week-ends incohérents entre WS : {sorted(map(sorted, paires))}")
    paire, = paires
    samedis = [j for j in paire if (j + 1) % 7 in paire]  # le samedi est le jour suivi du dimanche
    if len(samedis) != 1:
        raise SystemeIntegrityError(f"fr_horaire : le week-end de la demande n'est pas deux jours consécutifs : {sorted(paire)}")
    return (5 - samedis[0]) % 7


def _calendrier(jour0: int = 0) -> tuple[np.ndarray, np.ndarray]:
    """(heure du jour, week-end) des 8 760 h ; ``jour0`` : jour de la semaine du 1er janvier (0 = lundi).
    Par défaut, le jour de départ déduit de la demande native du TYNDP (:func:`_jour0_donnees`) : pour chaque année
    et chaque WS publiés, les deux jours les plus bas de la semaine sont les indices 5 et 6, l'année du TYNDP commence
    un lundi (contrôlé par ``test_calendrier_tyndp``) — les week-ends de la conduite et des branchements des VE
    tombent alors sur ceux de la demande, des prix des voisins et du profil « Fixed »."""
    h = np.arange(N_HOURS)
    return h % 24, ((h // 24 + jour0) % 7) >= 5


def profils_flotte(annee: int) -> dict[str, np.ndarray]:
    """Profils horaires par véhicule, sur l'année : ``conduite`` (part de l'énergie annuelle), ``branche`` (part des
    véhicules branchés), ``naturelle`` (recharge non pilotée du TYNDP, part de l'énergie annuelle)."""
    pv = profils_ve().sort_values("heure")
    hd, we = _calendrier()
    cond = np.where(we, pv.conduite_weekend.to_numpy()[hd], pv.conduite_semaine.to_numpy()[hd])
    p = parc(annee)
    dom = p["ve_part_domicile"]
    # Domicile et rue, moitié navetteurs moitié non (le TYNDP ne publie pas la répartition).
    s = lambda a, b: 0.5 * (pv[a].to_numpy() + pv[b].to_numpy())  # noqa: E731
    branche = np.where(we, (dom * s("dom_nc_we", "dom_c_we") + (1 - dom) * s("rue_nc_we", "rue_c_we"))[hd],
                       (dom * s("dom_nc_s", "dom_c_s") + (1 - dom) * s("rue_nc_s", "rue_c_s"))[hd])
    nat = horaire(annee).groupby("hour")["ve_fixe"].mean().to_numpy(float)  # identique pour les 3 WS
    return {"conduite": cond / cond.sum(), "branche": branche, "naturelle": nat / nat.sum()}


def add_ev(area: Area, year_ops: list[int], flotte: Flotte, annee: int, nom: str = "ve") -> None:
    """Ajoute la flotte à ``area`` (dans ``with model.context():``) ; le modèle doit déclarer la ressource ``ve``.

    Flotte pilotée seulement (une flotte non pilotée est une demande fixe : :func:`recharge_naturelle`). La recharge
    (``recharge_<nom>``) est bornée heure par heure par les véhicules branchés ; la batterie de la flotte
    (``batterie_<nom>``, ``fenetre_kwh`` par véhicule) sert la conduite (``conduite_<nom>``). Même énergie à la borne
    dans les deux cas. Aucun véhicule ne réinjecte (pas de V2G).
    """
    if not flotte.pilotee:
        raise ValueError("flotte non pilotée : l'ajouter à la demande d'électricité (recharge_naturelle)")
    pr = profils_flotte(annee)
    mwh = flotte.vehicules * flotte.energie_kwh / 1000  # MWh soutirés par an
    area.add_component(Demand(name=f"conduite_{nom}", resource=VE,
                              demand=_frame(year_ops, mwh * flotte.rendement * pr["conduite"], "demand")))
    p_max = flotte.vehicules * flotte.borne_kw / 1000
    area.add_component(ConversionTechnology(
        name=f"recharge_{nom}", factor={ELEC: -1.0, VE: flotte.rendement}, life_span=1000,
        availability=_frame(year_ops, pr["branche"], "availability"),
        power_capacity_investment_min=p_max, power_capacity_investment_max=p_max))
    # Sans ce composant, pommes importerait la ressource « ve » gratuitement dès qu'un NetImport existe dans le modèle.
    area.add_component(NetImport(name=f"import_{nom}", resource=VE, max_yearly_energy_import=0.0,
                                 max_yearly_energy_export=0.0))
    e = flotte.vehicules * flotte.fenetre_kwh / 1000
    area.add_component(StorageTechnology(
        name=f"batterie_{nom}", factor_in={VE: -1.0}, factor_out={VE: 1.0}, factor_keep={VE: 0.0}, dissipation=0.0,
        life_span=1000, power_capacity_investment_min=p_max, power_capacity_investment_max=p_max,
        energy_capacity_investment_min=e, energy_capacity_investment_max=e))


def recharge_naturelle(flotte: Flotte, annee: int) -> np.ndarray:
    """Recharge non pilotée de la flotte (MW, 8 760 h), même énergie annuelle que la flotte pilotée.

    ``flotte.profil`` : « tyndp », le profil « Fixed » du TYNDP (pic à 13 h : il ne tient pas dans l'enveloppe des
    voitures branchées de :func:`add_ev`, ce n'est pas la même flotte) ; « arrivee », :func:`recharge_arrivee`.
    """
    if flotte.profil == "arrivee":
        return recharge_arrivee(flotte, annee)
    if flotte.profil != "tyndp":
        raise ValueError(f"profil de recharge inconnu : {flotte.profil!r}")
    return flotte.vehicules * flotte.energie_kwh / 1000 * profils_flotte(annee)["naturelle"]


def recharge_arrivee(flotte: Flotte, annee: int, details: bool = False):
    """Recharge à l'arrivée (MW, 8 760 h) : les voitures de la flotte pilotée de :func:`add_ev`, mêmes profils de
    conduite et de branchement, mêmes bornes, mais chacune charge dès qu'elle se branche, à la puissance de sa borne,
    jusqu'à avoir rendu l'énergie de ses trajets.

    Quatre groupes, comme dans :func:`profils_flotte` : domicile ou voirie, navetteurs ou non (moitié-moitié). Les
    arrivées d'un groupe sont les hausses de sa part de voitures branchées d'une heure à l'autre. L'énergie de conduite
    d'une journée (de 5 h à 5 h) est partagée également entre les arrivées de cette journée ; chaque cohorte charge à
    pleine puissance (7,4 kW à domicile, 16 kW en voirie pour une borne pour deux voitures : 8 kW, comme l'enveloppe de
    la flotte pilotée) jusqu'à avoir rendu sa part. Même énergie annuelle que la flotte pilotée.

    ``details=True`` renvoie aussi un dict : énergie maximale rendue par voiture à une arrivée (kWh), heures où la
    recharge dépasse l'enveloppe des voitures branchées de la flotte pilotée, amplitude de l'état de charge de la flotte
    (kWh par voiture, à comparer à la fenêtre du pilotage).
    """
    pv = profils_ve().sort_values("heure")
    hd, we = _calendrier()
    p = parc(annee)
    dom = p["ve_part_domicile"]
    kw = {"dom": p["ve_borne_domicile_kw"] * p["ve_borne_domicile_par_ve"], "rue": p["ve_borne_rue_kw"] * p["ve_borne_rue_par_ve"]}
    echelle = flotte.borne_kw / (dom * kw["dom"] + (1 - dom) * kw["rue"])  # une flotte aux bornes d'une autre année
    groupes = []  # (part de la flotte, kW par voiture, part branchée sur l'année)
    for lieu, part in (("dom", dom), ("rue", 1 - dom)):
        for nav in ("nc", "c"):
            b = np.where(we, pv[f"{lieu}_{nav}_we"].to_numpy()[hd], pv[f"{lieu}_{nav}_s"].to_numpy()[hd])
            groupes.append((0.5 * part, kw[lieu] * echelle, b))
    eta, n = flotte.rendement, flotte.vehicules
    conduite = n * flotte.energie_kwh / 1000 * eta * profils_flotte(annee)["conduite"]  # MWh tirés des batteries
    jour = ((np.arange(N_HOURS) - 5) % N_HOURS) // 24                                    # journées de 5 h à 5 h
    arrivees = [np.clip(b - np.roll(b, 1), 0, None) for _, _, b in groupes]             # part du groupe qui arrive
    par_voiture = sum(w * a for (w, _, _), a in zip(groupes, arrivees))                  # arrivées par voiture de la flotte
    e_jour = np.bincount(jour, conduite, 365) / (np.bincount(jour, par_voiture, 365) * n)  # MWh par voiture arrivée
    x = np.zeros(N_HOURS)
    for (w, k, _), a in zip(groupes, arrivees):
        for t in np.flatnonzero(a > 0):
            cohorte = w * a[t] * n                           # voitures
            reste = e_jour[jour[t]] / (k / 1000 * eta)       # heures de charge à pleine puissance
            h = 0
            while reste > 1e-12:
                x[(t + h) % N_HOURS] += cohorte * k / 1000 * min(1.0, reste)
                reste -= 1.0
                h += 1
    if not details:
        return x
    enveloppe = n * flotte.borne_kw / 1000 * profils_flotte(annee)["branche"]
    soc = np.cumsum(x * eta - conduite)
    return x, {"kwh_par_arrivee_max": float(e_jour.max() * 1000), "kwh_par_arrivee_moyen": float(e_jour.mean() * 1000),
               "heures_hors_enveloppe": int((x > enveloppe + 1e-6).sum()),
               "amplitude_soc_kwh": float((soc.max() - soc.min()) / n * 1000) if n else 0.0}


def _frame(year_ops: list[int], values, column: str) -> pl.DataFrame:
    """Un même profil (8 760 valeurs) ou un profil par année d'exploitation (``{year_op: valeurs}``)."""
    if isinstance(values, dict):
        return pl.concat([hourly_frame(values[y], y, column) for y in year_ops])
    return pl.concat([hourly_frame(values, y, column) for y in year_ops])


# --------------------------------------------------------------------------- modèles


def _modele(name: str, year_ops: list[int], resources_: list[str], folder: Path | None) -> EnergyModel:
    folder = Path(tempfile.mkdtemp(prefix=f"pommes_{name}_")) if folder is None else folder
    y0 = min(year_ops)
    model = EnergyModel(name=name, folder=folder, hours=list(range(N_HOURS)), year_ops=year_ops, year_invs=[y0],
                        year_decs=[y0 + 1000], modes=[], resources=resources_)
    with model.context():
        EconomicHypothesis("eco", discount_rate=0.0, year_ref=y0, planning_step=1)
        TimeStepManager("pas", time_step_duration=1.0, operation_year_duration=float(N_HOURS))
    return model


def _fixe(nom: str, mw: float, **kw) -> ConversionTechnology:
    """Une capacité existante, imposée (sans coût d'investissement)."""
    return ConversionTechnology(name=nom, life_span=1000, power_capacity_investment_min=mw,
                                power_capacity_investment_max=mw, **kw)


@dataclass(frozen=True)
class Echanges:
    """L'Europe vue de la France : ``ntc_import_gw`` et ``ntc_export_gw`` découpés en ``paliers`` ; le palier ``j``
    s'achète ``prix + pente·w·(j + ½)`` et se vend ``prix − pente·w·(j + ½)`` (``w`` : largeur du palier, ``pente``
    en €/MWh par GW). ``prix`` : constant (€/MWh) ou horaire par année d'exploitation (``{year_op: 8 760 prix}``, par
    exemple :func:`prix_voisins`). ``ntc = 0`` : France isolée."""

    prix: float | dict = 60.0
    pente: float = 4.0
    ntc_import_gw: float = 22.0   # 2035 ; Echanges.tyndp les lit dans le parc
    ntc_export_gw: float = 27.6
    paliers: int = 10

    @classmethod
    def tyndp(cls, annee: int, prix, pente: float, paliers: int = 10):
        """Capacités d'échange de la France du TYNDP 2026 (flux extrêmes de ses sorties), hors Irlande."""
        p = parc(annee)
        imp = sum(v for k, v in p.items() if k.startswith("ntc_import_") and not k.endswith("_IE")) / 1000
        exp = sum(v for k, v in p.items() if k.startswith("ntc_export_") and not k.endswith("_IE")) / 1000
        return cls(prix=prix, pente=pente, ntc_import_gw=imp, ntc_export_gw=exp, paliers=paliers)


VOISINS = {"BE": "BE", "CH": "CH", "DE": "DE", "ES": "ES", "IT": "IT", "UK": "GB"}  # frontière → zone des prix


def prix_voisins(annee: int, meteo: str, jeu: str = "tyndp2026", scenario: str = "NT+") -> np.ndarray:
    """Prix horaire « des voisins » : moyenne des prix des six voisins, pondérée par la capacité d'échange avec chacun."""
    from .prices import load_prices

    p = parc(annee)
    poids = {z: p[f"ntc_import_{f}"] + p[f"ntc_export_{f}"] for f, z in VOISINS.items()}
    tot = sum(poids.values())
    return sum(w / tot * load_prices(jeu, scenario, z, annee, meteo)["import_price"].to_numpy() for z, w in poids.items())


def prix_voisins_moyen(annee: int, jeu: str = "tyndp2026", scenario: str = "NT+") -> np.ndarray:
    """Prix des voisins moyenné heure par heure sur les WS publiés : pour une année météo française sans prix voisins."""
    ws = ws_publies(annee)
    return sum(prix_voisins(annee, w, jeu, scenario) for w in ws) / len(ws)


# Calés sur le TYNDP 2026 NT+ 2035 (3 WS publiés, flotte de VE du TYNDP non pilotée) : avec le prix horaire des
# voisins, le prix français du modèle suit celui du TYNDP (corrélation horaire 0,95 ; moyenne 49,6 contre 51,5 €/MWh),
# l'électrolyse aussi (34,7 contre 33,7 TWh) ; le solde exportateur est plus fort (41 contre 28 TWh).
PENTE_CALEE = 0.25       # €/MWh par GW échangé
VALEUR_H2_CALEE = 60.0   # €/MWh d'hydrogène


def france_model(name: str, annees: dict[int, Annee], annee_parc: int, *, echanges: Echanges = Echanges(),
                 valeur_h2: float | None = None, defaillance: float = 3000.0, capacites: dict | None = None,
                 ve: tuple[Flotte, int] | None = None, recharge_fixe: dict[int, np.ndarray] | None = None,
                 rendement_step: float = 0.75, rendement_batterie: float = 0.9,
                 ajouts=None, ressources: tuple[str, ...] = (),
                 folder: Path | None = None) -> EnergyModel:
    """Le dispatch de la France pour chaque année d'exploitation de ``annees`` (``{year_op: Annee}``).

    Parc, coûts et rendements de ``annee_parc`` (``fr_parc``), modifiables par ``capacites`` (``{clé de fr_parc:
    valeur}``). ``valeur_h2`` (€/MWh d'H₂) : les électrolyseurs consomment quand le prix de l'électricité est sous
    ``valeur_h2 × rendement`` ; ``None`` : pas d'électrolyseurs. ``defaillance`` : coût de l'énergie non servie
    (€/MWh). ``ve`` : ``(flotte, annee des profils)``. ``recharge_fixe`` : recharge non pilotée par année
    d'exploitation (``{year_op: MW}``), ajoutée à la demande (deux profils de recharge peuvent ainsi tenir dans une
    résolution). ``rendement_step``, ``rendement_batterie`` : rendements d'un cycle. Les échanges sont posés par
    :func:`exchange_hook`, à passer à ``solve_with_extra_constraints`` (avec :func:`lake_hook`). ``ajouts(area,
    year_ops)`` : des composants en plus, posés dans la zone France (cas L : industrie flexible) ; ``ressources`` : les
    ressources qu'ils déclarent (chacune doit avoir son ``NetImport``, borné à zéro au besoin : voir le piège plus haut).
    """
    p = {**parc(annee_parc), **(capacites or {})}
    year_ops = sorted(annees)
    res = [ELEC] + ([H2] if valeur_h2 is not None else []) + ([VE] if ve and ve[0].pilotee else []) + list(ressources)
    model = _modele(name, year_ops, res, folder)
    combustible = {"ccgt": "gaz", "ocgt": "gaz", "fioul": "fioul", "nucleaire": "nucleaire"}
    with model.context():
        a = Area(ZONE)
        naturelle = recharge_naturelle(ve[0], ve[1]) if ve and not ve[0].pilotee else 0.0
        fixe_ve = recharge_fixe or {}
        a.add_component(Demand(name="demande", resource=ELEC, demand=_frame(
            year_ops, {y: annees[y].demande + naturelle + fixe_ve.get(y, 0.0) - annees[y].fixe for y in year_ops}, "demand")))
        a.add_component(LoadShedding(name="defaillance", resource=ELEC, cost=defaillance))
        a.add_component(Spillage(name="ecretement", resource=ELEC, cost=0.0, max_capacity=1e6))
        for r in res[1:len(res) - len(ressources)]:
            a.add_component(LoadShedding(name=f"delestage_{r}", resource=r, max_capacity=0.0))
            a.add_component(Spillage(name=f"ecretement_{r}", resource=r, max_capacity=0.0))
        for t, c in combustible.items():
            if p.get(f"capacite_{t}", 0) <= 0:
                continue
            cout = (p[f"prix_{c}"] + p[f"co2_{t}"] * p["prix_co2"]) / p[f"rendement_{t}"] + p[f"variable_{t}"]
            kw = {"availability": _frame(year_ops, {y: annees[y].nucleaire_dispo for y in year_ops}, "availability")} \
                if t == "nucleaire" else {}
            a.add_component(_fixe(t, p[f"capacite_{t}"], factor={ELEC: 1.0}, variable_cost=cout, **kw))
        for t in VRE:
            if p.get(f"capacite_{t}", 0) > 0:
                a.add_component(_fixe(t, p[f"capacite_{t}"], factor={ELEC: 1.0},
                                      availability=_frame(year_ops, {y: annees[y].cf[t] for y in year_ops}, "availability")))
        a.add_component(_fixe("lac", p["capacite_lac"], factor={ELEC: 1.0}))
        if p.get("capacite_effacement", 0) > 0:
            a.add_component(_fixe("effacement", p["capacite_effacement"], factor={ELEC: 1.0},
                                  variable_cost=p["prix_effacement"]))
        for t, rend, e in (("step", rendement_step, p.get("energie_step", 0)),
                           ("batterie", rendement_batterie, p.get("capacite_batterie_gwh", 0))):
            mw = p.get(f"capacite_{t}", 0)
            if mw > 0:
                a.add_component(StorageTechnology(
                    name=t, factor_in={ELEC: -1.0}, factor_out={ELEC: rend}, factor_keep={ELEC: 0.0}, dissipation=0.0,
                    life_span=1000, power_capacity_investment_min=mw, power_capacity_investment_max=mw,
                    energy_capacity_investment_min=e, energy_capacity_investment_max=e))
        if valeur_h2 is not None and p.get("capacite_electrolyse", 0) > 0:
            a.add_component(_fixe("electrolyse", p["capacite_electrolyse"],
                                  factor={ELEC: -1.0, H2: p["rendement_electrolyse"]}))
            a.add_component(NetImport(name="vente_h2", resource=H2, export_price=float(valeur_h2),
                                      max_yearly_energy_import=0.0))
        if isinstance(echanges.prix, dict):
            pe = _frame(year_ops, echanges.prix, "import_price")
            a.add_component(NetImport(name="europe", resource=ELEC, import_price=pe,
                                      export_price=pe.rename({"import_price": "export_price"})))
        else:
            a.add_component(NetImport(name="europe", resource=ELEC, import_price=float(echanges.prix),
                                      export_price=float(echanges.prix)))
        if ve is not None and ve[0].pilotee:
            add_ev(a, year_ops, ve[0], ve[1])
        if ajouts is not None:
            ajouts(a, year_ops)
    model.meta = {"annees": annees, "echanges": echanges, "parc": p}
    return model


def price_taker_model(name: str, prix: dict[int, np.ndarray], flotte: Flotte, annee_profils: int,
                      folder: Path | None = None) -> EnergyModel:
    """Une flotte pilotée qui achète au prix exogène ``prix`` (``{year_op: 8 760 prix}``), sans rien revendre."""
    year_ops = sorted(prix)
    model = _modele(name, year_ops, [ELEC, VE], folder)
    with model.context():
        a = Area(ZONE)
        a.add_component(Demand(name="demande", resource=ELEC, demand=0.0))
        for r in (ELEC, VE):
            a.add_component(LoadShedding(name=f"delestage_{r}", resource=r, max_capacity=0.0))
            a.add_component(Spillage(name=f"ecretement_{r}", resource=r, max_capacity=0.0))
        a.add_component(NetImport(name="marche", resource=ELEC, import_price=_frame(year_ops, prix, "import_price"),
                                  max_yearly_energy_export=0.0))
        add_ev(a, year_ops, flotte, annee_profils)
    return model


# --------------------------------------------------------------------------- crochets (avant le solve)


def exchange_hook(echanges: Echanges):
    """Les échanges en paliers : imports et exports de ``europe`` découpés, chaque palier plus cher que le précédent."""

    def hook(lp, params):
        imp = lp.variables["operation_net_import_import"].sel(area=ZONE, resource=ELEC)
        exp = lp.variables["operation_net_import_export"].sel(area=ZONE, resource=ELEC)
        n = echanges.paliers
        j = np.arange(n)
        zero = xr.DataArray(np.zeros((n, N_HOURS, params.year_op.size)), dims=("palier", "hour", "year_op"),
                            coords={"palier": j, "hour": params.hour.values, "year_op": params.year_op.values})
        for var, ntc, nom in ((exp, echanges.ntc_export_gw, "export"), (imp, echanges.ntc_import_gw, "import")):
            if ntc <= 0:
                lp.add_constraints(var == 0, name=f"europe_{nom}_nul")
                continue
            w = ntc * 1000 / n
            palier = lp.add_variables(lower=zero, upper=zero + w, name=f"palier_{nom}")
            lp.add_constraints(var - palier.sum("palier") == 0, name=f"palier_{nom}_def")
            prime = xr.DataArray(echanges.pente / 1000 * w * (j + 0.5), dims="palier", coords={"palier": j})
            lp.objective = lp.objective + (prime * palier).sum()

    return hook


def lake_hook(annees: dict[int, Annee]):
    """Les lacs : énergie turbinée de chaque semaine bornée par celle du TYNDP (moyenne des WS publiés)."""

    def hook(lp, params):
        prod = lp.variables["operation_conversion_power"].sel(area=ZONE, conversion_tech="lac")
        semaine = xr.DataArray(np.arange(N_HOURS) // 168, dims="hour", coords={"hour": params.hour.values},
                               name="semaine")  # nommée : la dimension du groupby porte ce nom (sinon « group »)
        budget = xr.DataArray(np.array([annees[int(y)].lac_hebdo for y in params.year_op.values]).T,
                              dims=("semaine", "year_op"), coords={"semaine": np.arange(53), "year_op": params.year_op.values})
        lp.add_constraints(prod.groupby(semaine).sum() <= budget, name="lac_hebdo")

    return hook


def peak_hook(epsilon: float = 0.01):
    """Le délestage maximal de chaque année d'exploitation rendu unique : ``z_y ≥ délestage(h, y)`` pour toute heure,
    et ``epsilon·Σ z_y`` (€/MW) dans l'objectif.

    Le programme ne paie que l'énergie délestée : lacs et STEP déplacent le délestage d'une heure à l'autre à coût égal,
    et son maximum change d'une résolution à l'autre (de plus de 13 GW pour un hiver froid du cas C). Avec ce terme,
    parmi les dispatchs de coût minimal, le solveur prend celui qui déleste le moins fort : ``z_y`` est la capacité
    ferme qui manque pour ne rien délester. ``epsilon`` doit rester très en dessous de tout coût d'énergie (0,01 €/MW
    contre 3 000 €/MWh de défaillance) : le coût et l'énergie délestée ne bougent pas.
    """

    def hook(lp, params):
        ens = lp.variables["operation_load_shedding_power"].sel(area=ZONE, resource=ELEC)
        zero = xr.DataArray(np.zeros(params.year_op.size), dims="year_op", coords={"year_op": params.year_op.values})
        z = lp.add_variables(lower=zero, name="delestage_max")
        lp.add_constraints(ens - z <= 0, name="delestage_max_def")
        lp.objective = lp.objective + epsilon * z.sum()

    return hook


def recharge_peak_hook(nom: str = "recharge_ve", epsilon: float = 1.0):
    """La pointe de la recharge pilotée rendue unique : ``z_y ≥ recharge(h, y)`` pour toute heure, et ``epsilon·Σ z_y``
    (€/MW) dans l'objectif.

    Le programme ne voit que l'énergie et son prix : à coût égal, la flotte peut charger plus ou moins fort aux mêmes
    heures, et la pointe de la recharge change d'une résolution à l'autre sans que le coût bouge. Avec ce terme, le
    solveur prend, parmi les dispatchs de coût minimal, celui dont la pointe est la plus basse. ``epsilon`` reste très
    en dessous de tout coût d'énergie : il ne peut déplacer le coût de plus de ``epsilon × pointe`` (quelques dizaines
    de k€ pour 50 GW, contre des centaines de M€ de gain du pilotage).
    """

    def hook(lp, params):
        x = lp.variables["operation_conversion_power"].sel(area=ZONE, conversion_tech=nom)
        zero = xr.DataArray(np.zeros(params.year_op.size), dims="year_op", coords={"year_op": params.year_op.values})
        z = lp.add_variables(lower=zero, name="recharge_max")
        lp.add_constraints(x - z <= 0, name="recharge_max_def")
        lp.objective = lp.objective + epsilon * z.sum()

    return hook


def tac_hook(cout_fixe: float, cout_variable: float, defaillance: float):
    """Une turbine à combustion à investir dans chaque année d'exploitation, à la place du délestage.

    ``cap_y`` (MW) coûte ``cout_fixe`` €/MW/an ; elle produit ``g(h, y) ≤ cap_y`` au coût ``cout_variable`` (€/MWh),
    et seulement là où le système délesterait (``g ≤ délestage``) : chaque MWh qu'elle sert est payé ``cout_variable``
    au lieu de ``defaillance``. Le solveur choisit la capacité : il ne l'installe que pour les heures assez nombreuses
    (plus de ``cout_fixe / (defaillance − cout_variable)`` heures) ; au-delà, il déleste encore.
    """

    def hook(lp, params):
        ens = lp.variables["operation_load_shedding_power"].sel(area=ZONE, resource=ELEC)
        y = params.year_op.values
        cap = lp.add_variables(lower=xr.DataArray(np.zeros(len(y)), dims="year_op", coords={"year_op": y}),
                               name="tac_capacite")
        gen = lp.add_variables(lower=xr.zeros_like(ens.lower), name="tac_production")
        lp.add_constraints(gen - cap <= 0, name="tac_capacite_def")
        lp.add_constraints(gen - ens <= 0, name="tac_production_def")
        lp.objective = lp.objective + cout_fixe * cap.sum() + (cout_variable - defaillance) * gen.sum()

    return hook


def hooks(*fns):
    def hook(lp, params):
        for f in fns:
            if f is not None:
                f(lp, params)
    return hook


# --------------------------------------------------------------------------- lecture des résultats


def primes_echange(model: EnergyModel, lp) -> dict[int, float]:
    """Primes des paliers d'échange (€) que :func:`exchange_hook` ajoute à l'objectif, par année d'exploitation.

    ``annualised_totex`` de pommes ne les voit pas : il compte les échanges au prix des voisins, pas la pente. Le
    coût complet d'une année est ``annualised_totex + primes``.
    """
    ech = model.meta["echanges"]
    sol = lp.solution
    out = {int(y): 0.0 for y in model.meta["annees"]}
    j = np.arange(ech.paliers)
    for nom, ntc in (("palier_export", ech.ntc_export_gw), ("palier_import", ech.ntc_import_gw)):
        if ntc <= 0 or nom not in sol:
            continue
        w = ntc * 1000 / ech.paliers
        prime = xr.DataArray(ech.pente / 1000 * w * (j + 0.5), dims="palier", coords={"palier": sol[nom].palier.values})
        tot = (prime * sol[nom]).sum(["palier", "hour"])
        for y in out:
            out[y] += float(tot.sel(year_op=y).values)
    return out


def bilan(model: EnergyModel, lp) -> pd.DataFrame:
    """Une ligne par année d'exploitation : coûts, énergies, pointe, défaillance, prix, émissions.

    ``cout_systeme_meur`` : ``annualised_totex`` de pommes ; ``cout_objectif_meur`` : le même plus les primes des
    paliers d'échange (:func:`primes_echange`), le coût que le solveur minimise (hors autres crochets : ``peak_hook``,
    ``tac_hook``, ``recharge_peak_hook``).
    """
    sol = lp.solution
    meta = model.meta
    p, ech = meta["parc"], meta["echanges"]
    conv = sol["operation_conversion_power"].sel(area=ZONE)
    prix = prix_horaires(lp)
    primes = primes_echange(model, lp)
    rows = []
    for y, an in meta["annees"].items():
        c = conv.sel(year_op=y)
        g = {t: c.sel(conversion_tech=t).values for t in c.conversion_tech.values}
        imp = sol["operation_net_import_import"].sel(area=ZONE, resource=ELEC, year_op=y).values
        exp = sol["operation_net_import_export"].sel(area=ZONE, resource=ELEC, year_op=y).values
        ens = sol["operation_load_shedding_power"].sel(area=ZONE, resource=ELEC, year_op=y).values
        spill = sol["operation_spillage_power"].sel(area=ZONE, resource=ELEC, year_op=y).values
        co2 = sum(g[t].sum() * p[f"co2_{t}"] / p[f"rendement_{t}"] for t in ("ccgt", "ocgt", "fioul") if t in g)
        cout = float(sol["annualised_totex"].sel(area=ZONE, year_op=y).values)
        pr = prix[y]
        rows.append({
            "year_op": y, **an.infos,
            "cout_systeme_meur": cout / 1e6,
            "primes_echange_meur": primes[int(y)] / 1e6, "cout_objectif_meur": (cout + primes[int(y)]) / 1e6,
            "demande_twh": float(an.demande.sum() / 1e6), "pointe_demande_gw": float(an.demande.max() / 1e3),
            "defaillance_gwh": float(ens.sum() / 1e3), "heures_defaillance": int((ens > 1).sum()),
            "defaillance_max_gw": float(ens.max() / 1e3),
            "import_twh": float(imp.sum() / 1e6), "export_twh": float(exp.sum() / 1e6),
            "import_max_gw": float(imp.max() / 1e3), "ecretement_twh": float(spill.sum() / 1e6),
            "nucleaire_twh": float(g.get("nucleaire", np.zeros(1)).sum() / 1e6),
            "gaz_fioul_twh": float(sum(g[t].sum() for t in ("ccgt", "ocgt", "fioul") if t in g) / 1e6),
            "effacement_gwh": float(g.get("effacement", np.zeros(1)).sum() / 1e3),
            "electrolyse_twh": float(np.abs(g["electrolyse"]).sum() / 1e6) if "electrolyse" in g else 0.0,
            "co2_mt": float(co2 / 1e6),
            "prix_moyen": float(pr.mean()), "prix_pondere": float((pr * an.demande).sum() / an.demande.sum()),
            "heures_prix_bas": int((pr < 10).sum()), "heures_prix_haut": int((pr >= 1000).sum()),
        })
    return pd.DataFrame(rows)


def prix_horaires(lp) -> dict[int, np.ndarray]:
    """Coût marginal horaire de l'électricité en France (€/MWh), par année d'exploitation : dual de l'équilibre."""
    d = lp.dual["operation_adequacy_constraint"].sel(area=ZONE, resource=ELEC)
    return {int(y): np.asarray(d.sel(year_op=y).values, float) for y in d.year_op.values}
