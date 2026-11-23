"""Cas N — Un data center sur le réseau : quelles flexibilités, quel raccordement, et que fait le n-ième GW au
système ? Le modèle.

Deux étages, construits avec pommes_craft et résolus par HiGHS.

**Le site** (:func:`site`). Un data center de ``P`` = 100 MW de puissance raccordée demandée, à consommation plate
(``facteur_charge`` × P), preneur de prix face à une série horaire française publiée. Chaque configuration est un
site pommes (:func:`pommes_cases.blocks.site_model`) ; plusieurs configurations tiennent dans une résolution, chacune
avec sa série (la série telle que publiée, ou sans ses heures au plafond). Les leviers, tous de capacité imposée
(rien n'est construit) :

==================  ===============================================================================================
``groupes``         groupes de secours : couvrent toute la charge, au coût de marche de la série (carburant et CO₂
                    du scénario qui a fait les prix, :func:`cout_groupes`), dans un plafond d'heures pleine puissance
                    par an (crochet)
``onduleurs``       les onduleurs : quelques minutes d'autonomie engagées sur le marché, avec un coût d'usure par
                    MWh rendu (terme d'objectif posé par le crochet)
``batterie``        une batterie dédiée de 2 h (variante ; son coût est compté à part, en annuités)
``deplacable``      la part du calcul qui se reporte dans la journée : une batterie virtuelle sans pertes
``bridage``         le bridage du calcul, au coût du calcul perdu, jusqu'à ``bridage_part`` de la charge
``arret``           l'arrêt au-delà du bridage, au coût de la défaillance : il garde le problème faisable et dit
                    quand le site doit s'effacer en entier
==================  ===============================================================================================

Le site ne revend rien : ses leviers servent à acheter moins aux heures chères. Gain d'un levier = coût d'achat du
site rigide − coût du site avec le levier (achats, carburant, calcul perdu, usure compris), même série.

**Le raccordement flexible**, en trois couches. (a) *Demander juste* : le site demande P mais ne consomme que L ;
demander L au lieu de P évite (P − L) MW de renforcement sans aucune limitation. (b) *Flexibilité* : le crochet
borne l'import à C < L pendant les ``N`` heures de plus forte demande résiduelle française de la même année météo
(demande − PV − éolien ; la pointe nationale, connue d'avance, durées de Duke 2025) ; le cas dit qui couvre
l'écart, combien d'heures, à quel coût et avec quel CO₂. (c) *L'économie* : (L − C) MW de renforcement amont évité
(quotes-parts de la CRE) ou de part capacitaire pendant l'attente des travaux, et le TURPE seulement si les heures
limitées couvrent toutes ses heures de pointe (:func:`heures_pointe_turpe`).

**Le système** (:func:`france`). La France de 2035 de :mod:`pommes_cases.systeme_fr` (comme le cas L), à laquelle on
ajoute ``gw`` GW moyens de data centers : ``rigide`` (un ruban), ``groupes`` (le ruban, et des groupes qui couvrent
toute la charge au-dessus de leur coût, dans le plafond d'heures), ``flexible`` (le ruban, une part déplaçable dans
la journée et un bridage au coût du calcul perdu) ; en sensibilité, une capacité d'import réduite. La profondeur
demandée est le délestage horaire le plus fort du ruban rigide rapporté à sa taille. Sources et statuts :
``hypotheses.yaml``.
"""

from __future__ import annotations

import dataclasses
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd
import xarray as xr

ICI = Path(__file__).resolve().parent
REPO = ICI.parent
sys.path.insert(0, str(REPO))
from pommes_cases import systeme_fr as S  # noqa: E402
from pommes_cases.blocks import RESOURCE as ELEC, site_costs, site_model  # noqa: E402
from pommes_cases.hypotheses import load_hypotheses  # noqa: E402
from pommes_cases.prices import load_prices, price_sets  # noqa: E402
from pommes_cases.solve import solve_with_extra_constraints  # noqa: E402
from pommes_craft import ConversionTechnology, StorageTechnology  # noqa: E402

H = load_hypotheses(ICI / "hypotheses.yaml")
V = lambda k: float(H.value(k))  # noqa: E731
N = S.N_HOURS
P_MW = V("puissance_mw")
ANNEE_SYS = int(V("annee"))
L_MW = V("facteur_charge") * P_MW
PLAFOND = V("plafond")  # €/MWh : une heure à ce prix ou plus est « au plafond » (défaillance du modèle de prix)
LEVIERS = ("groupes", "onduleurs", "batterie", "deplacable", "bridage", "arret")
VIRTUELS = {"groupes": "groupes", "bridage": "bridage", "arret": "arret"}  # leviers qui « produisent » (MW retirés)
RENDEMENT = {"onduleurs": V("batterie_rendement"), "batterie": V("batterie_rendement"), "deplacable": 1.0}
_ETA_G = 1.0 / (V("groupes_conso_l_kwh") * V("gazole_pci_kwh_l"))
assert abs(_ETA_G - V("groupes_rendement")) < 1e-3, "groupes_rendement ne suit plus la consommation et le PCI"
assert abs(S.parc(2035)["co2_fioul"] / _ETA_G - V("groupes_co2")) < 0.01, "groupes_co2 ne suit plus le parc du TYNDP"


def cout_groupes(jeu: str, annee: int) -> float:
    """Coût de marche des groupes (€/MWh) avec le carburant et le CO₂ du scénario qui a fait la série de prix.

    Fioul des centrales du TYNDP 2026 NT+ de l'année (le prix du fioul du TYNDP 2024 n'est pas dans le dépôt : celui du
    TYNDP 2026 de la même année le remplace) ; CO₂ du TYNDP 2026 (jeux ``tyndp2026``, ``etage1_tyndp2026`` et toute
    autre série) ou du TYNDP 2024 (jeux ``tyndp2024``, ``fos_sur_mer``, qui en reprend les hypothèses).
    """
    a = annee if annee in (2030, 2035, 2040) else ANNEE_SYS
    p = S.parc(a)
    co2 = V(f"co2_tyndp2024_{a}") if jeu in ("tyndp2024", "fos_sur_mer") else p["prix_co2"]
    return p["prix_fioul"] / V("groupes_rendement") + V("groupes_co2") * co2


def sans_plafond(p: np.ndarray) -> np.ndarray:
    """Les heures au plafond (≥ ``PLAFOND``) ramenées au plus haut prix hors plafond de l'année (comme le cas A)."""
    hors = p[p < PLAFOND]
    return np.where(p >= PLAFOND, hors.max() if hors.size else PLAFOND, p)


# --------------------------------------------------------------------------- séries


class Serie:
    """Une série de prix française : jeu, scénario, année, année météo (None : celle par défaut du jeu)."""

    def __init__(self, jeu: str, scenario: str, annee: int, meteo: str | None = None):
        self.jeu, self.scenario, self.annee, self.meteo = jeu, scenario, annee, meteo

    @property
    def id(self) -> str:
        return f"{self.jeu}_{self.scenario}_{self.annee}"

    def prix(self) -> np.ndarray:
        return load_prices(self.jeu, self.scenario, "FR", self.annee, self.meteo)["import_price"].to_numpy().astype(float)

    def heures(self) -> tuple[int, str | None]:
        """Année et année météo qui donnent les heures limitées : celles de la série pour les jeux construits sur le
        TYNDP 2026 (mêmes années météo), sinon la France de 2035 du TYNDP 2026, année météo par défaut."""
        if self.jeu in ("tyndp2026", "etage1_tyndp2026"):
            return self.annee, self.meteo or price_sets()[self.jeu].default_meteo(self.annee)
        return ANNEE_SYS, None

    def groupes(self) -> float:
        return cout_groupes(self.jeu, self.annee)


SERIES = [Serie("tyndp2026", "NT+", 2030), Serie("tyndp2026", "NT+", 2035), Serie("tyndp2026", "NT+", 2040),
          Serie("tyndp2024", "NT", 2030), Serie("etage1_tyndp2026", "ppe_g30-d1075", 2035),
          Serie("fos_sur_mer", "reference", 2030)]
CENTRALE = SERIES[1]
SERIES_ETAGE1 = [Serie("etage1_tyndp2026", sc, 2035) for sc in ("ppe_g30-d1000", "ppe_g30-d1075", "tyndp_g30-d1075")]


def demande_residuelle(annee: int, meteo: str | None = None) -> np.ndarray:
    """Demande résiduelle française (MW) d'une année du TYNDP 2026 NT+ : demande native + VE − PV − éolien.

    ``meteo`` : par défaut l'année météo des prix ``tyndp2026`` de cette année (celle du jeu, par défaut). Sert à
    choisir les heures où le raccordement flexible est limité.
    """
    from pommes_cases.prices import price_sets

    meteo = meteo or price_sets()["tyndp2026"].default_meteo(annee)
    an = S.systeme(annee, meteo)
    p = S.parc(annee)
    vre = sum(an.cf[t] * p.get(f"capacite_{t}", 0.0) for t in S.VRE)
    return an.demande + S.ve_tyndp(annee) - vre


def heures_limitees(annee: int, n: int, meteo: str | None = None) -> np.ndarray:
    """Masque des ``n`` heures de plus forte demande résiduelle (booléens, 8 760)."""
    r = demande_residuelle(annee, meteo)
    m = np.zeros(N, bool)
    if n > 0:
        m[np.argsort(-r, kind="stable")[:n]] = True
    return m


def heures_pointe_turpe(annee: int) -> np.ndarray:
    """Masque des heures de pointe du TURPE 7 HTB : 9-11 h et 18-20 h, du lundi au vendredi, de décembre à février
    (CRE 2025-77, p. 149 ; jours fériés non retirés), sur le calendrier de l'année ``annee`` (8 760 h)."""
    t = pd.date_range(f"{annee}-01-01", periods=N, freq="h")
    h = t.hour
    return np.asarray(t.month.isin([12, 1, 2]) & (t.day_of_week < 5) & (((h >= 9) & (h < 11)) | ((h >= 18) & (h < 20))))


# --------------------------------------------------------------------------- étage site


class Config:
    """Une configuration du site : leviers présents, paramètres, raccordement."""

    def __init__(self, nom: str, leviers=(), *, facteur_charge: float | None = None, plafond_h: float | None = None,
                 calcul_perdu: float | None = None, raccordement: float = 1.0, limitation_h: int = 0,
                 sans_plafond: bool = False):
        self.nom, self.leviers, self.sans_plafond = nom, tuple(leviers), sans_plafond
        unknown = set(self.leviers) - set(LEVIERS)
        if unknown:
            raise ValueError(f"leviers inconnus : {unknown}")
        self.fc = V("facteur_charge") if facteur_charge is None else facteur_charge
        self.plafond_h = V("groupes_heures_ue") if plafond_h is None else plafond_h
        self.calcul_perdu = V("calcul_perdu") if calcul_perdu is None else calcul_perdu
        self.raccordement, self.limitation_h = raccordement, int(limitation_h)

    @property
    def charge(self) -> float:
        return self.fc * P_MW

    def as_dict(self) -> dict:
        return {"config": self.nom, "leviers": list(self.leviers), "facteur_charge": self.fc, "plafond_h": self.plafond_h,
                "calcul_perdu": self.calcul_perdu, "raccordement": self.raccordement, "limitation_h": self.limitation_h,
                "sans_plafond": self.sans_plafond}


def _fixe(nom: str, mw: float, **kw) -> ConversionTechnology:
    return ConversionTechnology(name=nom, life_span=1000, power_capacity_investment_min=mw,
                                power_capacity_investment_max=mw, **kw)


def _stock(nom: str, mw: float, mwh: float, rendement: float) -> StorageTechnology:
    return StorageTechnology(name=nom, factor_in={ELEC: -1.0}, factor_out={ELEC: rendement}, factor_keep={ELEC: 0.0},
                             dissipation=0.0, life_span=1000, power_capacity_investment_min=mw,
                             power_capacity_investment_max=mw, energy_capacity_investment_min=mwh,
                             energy_capacity_investment_max=mwh)


def ajouter_leviers(area, c: Config, cout_g: float) -> None:
    """Pose les leviers de ``c`` dans la zone du site (dans ``with model.context():``) ; ``cout_g`` : coût de marche
    des groupes (€/MWh)."""
    L = c.charge
    if "groupes" in c.leviers:
        area.add_component(_fixe("groupes", V("groupes_part") * L, factor={ELEC: 1.0}, variable_cost=cout_g))
    if "onduleurs" in c.leviers:
        area.add_component(_stock("onduleurs", L, L * V("onduleurs_minutes") / 60, V("batterie_rendement")))
    if "batterie" in c.leviers:
        mw = V("batterie_part") * P_MW
        area.add_component(_stock("batterie", mw, mw * V("batterie_heures"), V("batterie_rendement")))
    if "deplacable" in c.leviers:
        mw = V("deplacable_part") * L
        area.add_component(_stock("deplacable", mw, mw * V("deplacable_heures"), 1.0))
    if "bridage" in c.leviers:
        area.add_component(_fixe("bridage", V("bridage_part") * L, factor={ELEC: 1.0}, variable_cost=c.calcul_perdu))
    if "arret" in c.leviers:
        area.add_component(_fixe("arret", L, factor={ELEC: 1.0}, variable_cost=V("arret_cout")))


def crochet_site(configs: dict[str, Config], limitees: dict[str, np.ndarray]):
    """Pour chaque site : import ≤ P (≤ C aux heures limitées) ; heures pleine puissance des groupes ≤ plafond ;
    usure des onduleurs (``onduleurs_cyclage`` par MWh rendu) ajoutée à l'objectif."""

    def hook(lp, params):
        imp = lp.variables["operation_net_import_import"]
        conv = lp.variables["operation_conversion_power"]
        hours = params.hour.values
        avec_ond = [nom for nom, c in configs.items() if "onduleurs" in c.leviers]
        if avec_ond:
            out = lp.variables["operation_storage_power_out"].sel(area=avec_ond, storage_tech="onduleurs")
            lp.objective = lp.objective + V("onduleurs_cyclage") * RENDEMENT["onduleurs"] * out.sum()
        for nom, c in configs.items():
            x = imp.sel(area=nom, resource=ELEC)
            cap = np.full(N, P_MW)
            if c.raccordement < 1 and c.limitation_h > 0:
                cap[limitees[nom]] = c.raccordement * P_MW
            borne = xr.DataArray(cap, dims="hour", coords={"hour": hours})
            lp.add_constraints(x <= borne, name=f"raccordement_{nom}")
            if "groupes" in c.leviers:
                g = conv.sel(area=nom, conversion_tech="groupes").sum("hour")
                lp.add_constraints(g <= c.plafond_h * V("groupes_part") * c.charge, name=f"plafond_groupes_{nom}")

    return hook


def annuite(capex: float, duree: float, taux: float | None = None) -> float:
    taux = V("taux") if taux is None else taux
    return capex * taux / (1 - (1 + taux) ** -duree)


def cout_batterie_an() -> float:
    """Annuité et pas de coût fixe : la batterie dédiée de la variante (€/an)."""
    mw = V("batterie_part") * P_MW
    return annuite(mw * V("batterie_puissance") + mw * V("batterie_heures") * V("batterie_energie"), V("batterie_duree"))


def annuite_renforcement(eur_mw: float | None = None) -> float:
    """Annuité d'un MW de renforcement amont évité (€/MW/an), à ``taux`` sur ``duree_vie_reseau_ans``."""
    return annuite(V("renforcement_eur_mw") if eur_mw is None else eur_mw, V("duree_vie_reseau_ans"))


def economie_raccordement(mw: float, couverture_turpe: float = 0.0, eur_mw: float | None = None) -> float:
    """Ce qu'économise par an un site qui demande ``mw`` MW de moins en pointe (€/an) : annuité du renforcement amont
    évité, plus l'économie de TURPE (b₁ − b₂) seulement si les heures limitées couvrent toutes les heures de pointe
    du tarif (``couverture_turpe`` = 1) ; sinon le site doit souscrire la même puissance en pointe."""
    turpe = V("turpe_economie_pointe") * 1000 if couverture_turpe >= 1 - 1e-9 else 0.0
    return mw * (annuite_renforcement(eur_mw) + turpe)


def site(serie: Serie, configs: list[Config]) -> tuple[pd.DataFrame, dict]:
    """Les configurations ``configs`` du site face à la série ``serie``, en une résolution.

    Renvoie une ligne par configuration : coût total, par levier l'énergie retirée du réseau (MWh, stockages comptés
    après rendement), les heures de marche, le prix le plus bas auquel il a servi (prix de déclenchement), le CO₂ des
    groupes ; l'énergie de chaque levier pendant les heures limitées de chaque N (``<levier>_mwh_lim<N>``, pour
    attribuer l'écart par différence avec le site sans limitation) ; et, pour un raccordement limité, l'écart à
    couvrir, les MW des couches « demander juste » et « flexibilité », la couverture des heures de pointe du TURPE.
    """
    t0 = time.perf_counter()
    p0 = serie.prix()
    cg = serie.groupes()
    noms = {c.nom: c for c in configs}
    if len(noms) != len(configs):
        raise ValueError("noms de configuration en double")
    prix = {c.nom: sans_plafond(p0) if c.sans_plafond else p0 for c in configs}
    sites = {c.nom: {"electricite": prix[c.nom], "demande": (ELEC, np.full(N, c.charge))} for c in configs}
    model, areas = site_model(f"cas_N_{serie.id}", sites, resources=[ELEC], year=serie.annee, life_spans=(1000,))
    with model.context():
        for c in configs:
            ajouter_leviers(areas[c.nom], c, cg)
    annee_h, meteo_h = serie.heures()
    ns = sorted(set(int(n) for n in H.value("limitation_heures")) | {c.limitation_h for c in configs if c.limitation_h})
    masques = {n: heures_limitees(annee_h, n, meteo_h) for n in ns}
    pointe = heures_pointe_turpe(annee_h)
    limitees = {c.nom: masques[c.limitation_h] for c in configs if c.limitation_h}
    lp = solve_with_extra_constraints(model, crochet_site(noms, limitees))
    couts = site_costs(lp)
    sol = lp.solution
    conv = sol["operation_conversion_power"] if "operation_conversion_power" in sol else None
    sto_out = sol["operation_storage_power_out"] if "operation_storage_power_out" in sol else None
    sto_in = sol["operation_storage_power_in"] if "operation_storage_power_in" in sol else None
    imp = sol["operation_net_import_import"]
    rows = []
    for c in configs:
        p = prix[c.nom]
        x = imp.sel(area=c.nom, resource=ELEC).squeeze().values.astype(float)
        cout_rigide = float((p * c.charge).sum())
        row = {**c.as_dict(), "serie": serie.id, "charge_mw": c.charge, "energie_mwh": c.charge * N,
               "groupes_cout": cg, "h_plafond": int((p0 >= PLAFOND).sum()),
               "cout_rigide_eur": cout_rigide, "achats_eur": float((p * x).sum()), "import_max_mw": float(x.max())}
        cyclage = 0.0
        for lev in c.leviers:
            if lev in VIRTUELS:
                s_ = conv.sel(area=c.nom, conversion_tech=lev).squeeze().values.astype(float)
            else:
                o = sto_out.sel(area=c.nom, storage_tech=lev).squeeze().values.astype(float)
                s_ = RENDEMENT[lev] * o - sto_in.sel(area=c.nom, storage_tech=lev).squeeze().values.astype(float)
                if lev == "onduleurs":
                    cyclage = V("onduleurs_cyclage") * RENDEMENT[lev] * float(o.sum())
            pos = np.clip(s_, 0, None)
            actif = pos > 1e-3
            row[f"{lev}_mwh"] = float(pos.sum())
            row[f"{lev}_heures"] = int(actif.sum())
            row[f"{lev}_prix_declenchement"] = float(p[actif].min()) if actif.any() else None
            row[f"{lev}_prix_moyen"] = float((p * pos).sum() / pos.sum()) if actif.any() else None
            for n, m in masques.items():
                row[f"{lev}_mwh_lim{n}"] = float(pos[m].sum())
        row["cyclage_eur"] = cyclage
        row["cout_total_eur"] = float(couts.loc[c.nom, "total"]) + cyclage
        row["gain_eur"] = cout_rigide - row["cout_total_eur"]
        row["gain_eur_mwh_site"] = row["gain_eur"] / (c.charge * N)
        for n, m in masques.items():
            row[f"import_mwh_lim{n}"] = float(x[m].sum())
        row["groupes_heures_pleine"] = row.get("groupes_mwh", 0.0) / (V("groupes_part") * c.charge)
        row["co2_t"] = row.get("groupes_mwh", 0.0) * V("groupes_co2")
        lim = limitees.get(c.nom)
        if lim is not None and c.raccordement < 1:
            ecart = max(c.charge - c.raccordement * P_MW, 0.0)
            couv = float((lim & pointe).sum() / pointe.sum())
            row.update({"ecart_mw": ecart, "ecart_mwh": float(ecart * lim.sum()), "mw_juste": P_MW - c.charge,
                        "mw_flex": ecart, "couverture_pointe_turpe": couv,
                        "economie_turpe_eur": economie_raccordement(ecart, couv) - economie_raccordement(ecart, 0.0),
                        "economie_raccordement_eur": economie_raccordement(ecart, couv)})
        rows.append(row)
    info = {**model.solve_times, "variables": int(lp.nvars), "contraintes": int(lp.ncons),
            "total_s": time.perf_counter() - t0, "sites": len(configs)}
    return pd.DataFrame(rows), info


# --------------------------------------------------------------------------- étage système


CONFIGS_SYS = ("rigide", "groupes", "flexible")


def annees_systeme() -> tuple[dict[int, S.Annee], dict[int, np.ndarray]]:
    """Les trois années météo publiées de 2035 (une année d'exploitation chacune) et le prix horaire des voisins."""
    ve = S.ve_tyndp(ANNEE_SYS)
    an, pv = {}, {}
    for i, w in enumerate(S.ws_publies(ANNEE_SYS), start=1):
        d = S.horaire(ANNEE_SYS, w)["demande_native"].to_numpy(float) + ve
        an[i] = S.systeme(ANNEE_SYS, w, demande=d)
        an[i].infos.update({"ws": w})
        pv[i] = S.prix_voisins(ANNEE_SYS, w)
    return an, pv


def ajouter_dc(area, config: str, gw: float) -> None:
    """Les leviers des data centers dans la zone France (le ruban est une demande fixe, posée à part)."""
    mw = gw * 1000
    if config == "groupes":
        area.add_component(S._fixe("groupes_dc", V("groupes_part") * mw, factor={S.ELEC: 1.0},
                                   variable_cost=cout_groupes("tyndp2026", ANNEE_SYS)))
    elif config == "flexible":
        d = V("deplacable_part") * mw
        area.add_component(StorageTechnology(
            name="deplacable_dc", factor_in={S.ELEC: -1.0}, factor_out={S.ELEC: 1.0}, factor_keep={S.ELEC: 0.0},
            dissipation=0.0, life_span=1000, power_capacity_investment_min=d, power_capacity_investment_max=d,
            energy_capacity_investment_min=d * V("deplacable_heures"), energy_capacity_investment_max=d * V("deplacable_heures")))
        area.add_component(S._fixe("bridage_dc", V("bridage_part") * mw, factor={S.ELEC: 1.0},
                                   variable_cost=V("calcul_perdu")))
    elif config != "rigide":
        raise ValueError(f"configuration inconnue : {config!r}")


def crochet_groupes_sys(gw: float, plafond_h: float):
    def hook(lp, params):
        g = lp.variables["operation_conversion_power"].sel(area=S.ZONE, conversion_tech="groupes_dc").sum("hour")
        lp.add_constraints(g <= plafond_h * V("groupes_part") * gw * 1000, name="plafond_groupes_dc")
    return hook


def france(config: str, gw: float, plafond_h: float | None = None, import_part: float = 1.0) -> tuple[pd.DataFrame, dict]:
    """``gw`` GW moyens de data centers en configuration ``config`` dans la France de 2035 (3 années météo empilées) ;
    ``import_part`` : capacité d'import rapportée à celle du TYNDP (sensibilité).

    Renvoie une ligne par année météo (bilan de :func:`pommes_cases.systeme_fr.bilan`, plus les heures de rareté,
    l'énergie que les leviers ont retirée, la baisse la plus forte qu'ils ont fournie, la profondeur demandée — le
    délestage horaire le plus fort rapporté à la taille des data centers — et la marge à cette heure) et le temps.
    """
    t0 = time.perf_counter()
    plafond_h = V("groupes_heures_ue") if plafond_h is None else plafond_h
    an, pv = annees_systeme()
    for a in an.values():
        a.infos.update({"config": config, "gw": gw})
    ech = S.Echanges.tyndp(ANNEE_SYS, pv, V("pente"))
    if import_part != 1.0:
        ech = dataclasses.replace(ech, ntc_import_gw=ech.ntc_import_gw * import_part)
    fixe = {y: np.full(N, gw * 1000.0) for y in an} if gw > 0 else None
    flex = config != "rigide" and gw > 0
    m = S.france_model("cas_N", an, ANNEE_SYS, echanges=ech, valeur_h2=V("valeur_h2"), defaillance=V("defaillance"),
                       recharge_fixe=fixe, rendement_step=V("rendement_step"), rendement_batterie=V("rendement_batterie"),
                       ajouts=(lambda area, yo: ajouter_dc(area, config, gw)) if flex else None)
    crochet = S.hooks(S.exchange_hook(ech), S.lake_hook(an),
                      crochet_groupes_sys(gw, plafond_h) if flex and config == "groupes" else None)
    lp = solve_with_extra_constraints(m, crochet)
    b = S.bilan(m, lp)
    prix = S.prix_horaires(lp)
    conv = lp.solution["operation_conversion_power"].sel(area=S.ZONE)
    rows = []
    for y in an:
        pr = prix[y]
        c = conv.sel(year_op=y)
        techs = set(c.conversion_tech.values)
        retire = np.zeros(N)
        row = {"heures_rarete": int((pr >= V("seuil_rarete")).sum()), "prix_max": float(pr.max()),
               "prix_p99": float(np.percentile(pr, 99)), "import_part": import_part,
               "ntc_import_gw": ech.ntc_import_gw,
               "pointe_gw": float((an[y].demande + gw * 1000.0).max() / 1e3)}
        for t in ("groupes_dc", "bridage_dc"):
            if t in techs:
                s_ = c.sel(conversion_tech=t).values.astype(float)
                retire = retire + s_
                row[f"{t}_gwh"] = float(s_.sum() / 1e3)
                row[f"{t}_heures"] = int((s_ > 1).sum())
        if flex and config == "flexible":
            sto = lp.solution["operation_storage_power_out"].sel(area=S.ZONE, year_op=y, storage_tech="deplacable_dc").values \
                - lp.solution["operation_storage_power_in"].sel(area=S.ZONE, year_op=y, storage_tech="deplacable_dc").values
            retire = retire + np.clip(sto, 0, None)
            row["deplacable_dc_gwh"] = float(np.clip(sto, 0, None).sum() / 1e3)
        row["retire_gwh"] = float(retire.sum() / 1e3)
        ens = lp.solution["operation_load_shedding_power"].sel(area=S.ZONE, resource=S.ELEC, year_op=y).values.astype(float)
        if gw > 0:
            # la profondeur demandée : ce que le système ne peut pas servir à son heure la plus tendue, rapporté aux data
            # centers ; 1 − marge / GW, où la marge est ce qu'il peut encore leur servir à cette heure
            # (plafonnée à 100 % : au-delà, le système déleste aussi d'autres consommateurs)
            row["profondeur_max"] = float(min(ens.max(), gw * 1000) / (gw * 1000))
            row["marge_gw"] = float(max(gw - ens.max() / 1000, 0.0)) if ens.max() > 1 else None
            row["delestage_au_dela_gw"] = float(max(ens.max() - gw * 1000, 0.0) / 1000)
            row["heures_profondeur_90"] = int((ens >= V("profondeur_epri") * gw * 1000 - 1e-3).sum())
            # la baisse fournie : leviers et délestage qui reste, rapportés à la charge (configurations flexibles)
            row["baisse_max"] = float(min((retire + ens).max(), gw * 1000) / (gw * 1000))
            row["heures_baisse_90"] = int((retire + ens >= V("profondeur_epri") * gw * 1000 - 1e-3).sum())
        else:
            row.update({"profondeur_max": 0.0, "marge_gw": None, "delestage_au_dela_gw": float(ens.max() / 1000),
                        "heures_profondeur_90": 0, "baisse_max": 0.0, "heures_baisse_90": 0})
        row["co2_groupes_mt"] = row.get("groupes_dc_gwh", 0.0) * V("groupes_co2") / 1e3
        rows.append(row)
    df = pd.concat([b.reset_index(drop=True), pd.DataFrame(rows)], axis=1)
    df["co2_total_mt"] = df.co2_mt + df.co2_groupes_mt
    t = {**m.solve_times, "variables": int(lp.nvars), "contraintes": int(lp.ncons), "total_s": time.perf_counter() - t0}
    return df, t


if __name__ == "__main__":  # un point de chaque étage
    import logging

    logging.disable(logging.WARNING)
    cs = [Config("rigide"), Config("groupes", ["groupes"]), Config("tout", LEVIERS),
          Config("c60_n177", ["groupes", "onduleurs", "deplacable", "bridage", "arret"], raccordement=0.6, limitation_h=177)]
    df, info = site(CENTRALE, cs)
    print(f"groupes à {CENTRALE.groupes():.1f} €/MWh")
    print(df[["config", "gain_eur", "groupes_mwh", "co2_t", "arret_mwh"]].round(1).to_string(index=False), info)
    b, t = france("rigide", 4.0)
    print(b[["ws", "cout_objectif_meur", "prix_moyen", "heures_rarete", "defaillance_gwh", "profondeur_max"]].round(2).to_string(index=False), t)
