"""Cas M — port : jusqu'où électrifier les quais (shore power) ? Le modèle.

Un port, cinq années d'exploitation (2030, 2035, 2040, 2045, 2050), une résolution pommes (pommes_craft + HiGHS).
Chaque année, des escales tirées par ``escales.py`` font à chaque poste à quai une demande horaire d'électricité de
bord. Chaque poste la sert par son **shore power** (OPS, capacité en MW à construire, comme les postes de Saeedi et
al. 2026, éq. 13 : au-delà de la puissance du poste, le reste vient des groupes du navire) ou par les **groupes
auxiliaires du navire au MGO**. L'électricité du port vient du réseau, dans la limite du raccordement existant et de
son **renforcement** (MW à construire), et, en variante, d'une centrale **PV** et d'une **batterie** sur le site.
pommes choisit les investissements de chaque année (``year_inv``), qui restent en service toute leur durée de vie.

Objectif : la somme, sur les cinq années, du coût annuel (annuités au coût du capital, coûts fixes, électricité,
MGO) plus le prix du CO₂ fois les émissions (réseau et groupes). Faire varier ce prix trace le front coût total
annualisé (ATC) – émissions totales annualisées (ATE). Variante réglementaire : une part minimale de la demande à
quai servie par le shore power chaque année (AFIR art. 9 : 90 % des escales concernées dès 2030).

Les navires en rade (aucun poste libre) restent sur leurs groupes : leur coût et leurs émissions sont ajoutés hors
optimisation, dans le scénario comme dans le contrefactuel « tout aux groupes » qui sert de référence.

Ålesund suit les données et les hypothèses du projet ORION (porteur du cas) : escales publiées sur Zenodo (scénario
« stagnation », ``escales.depuis_zenodo``), raccordement de 32 MW pour tout le port, consommation propre du port
comprise, tarifs du gestionnaire de réseau Linja (acheminement, taxe, tarif de puissance sur la pointe mensuelle),
PV et batterie à ses coûts. Mindelo garde ses hypothèses au jugé et son générateur d'escales.
"""

from __future__ import annotations

import hashlib
import json
import sys
import tempfile
from pathlib import Path

import numpy as np
import pandas as pd
import polars as pl
import xarray as xr

ICI = Path(__file__).resolve().parent
REPO = ICI.parent
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(ICI))
import escales as E  # noqa: E402
from pommes_cases.hypotheses import load_hypotheses  # noqa: E402
from pommes_cases.prices import load_prices  # noqa: E402
from pommes_cases.solve import solve_with_extra_constraints  # noqa: E402
from pommes_craft import (Area, ConversionTechnology, Demand, EconomicHypothesis, LoadShedding, NetImport,  # noqa: E402
                          Spillage, StorageTechnology, TimeStepManager)
from pommes_craft.core.model import EnergyModel  # noqa: E402

H = load_hypotheses(ICI / "hypotheses.yaml")
V = lambda k: float(H.value(k))  # noqa: E731
IDS = {h["id"] for _, h in H}


def Vp(port: str, k: str) -> float:
    """La valeur propre au port (``<port>_<k>``) si elle existe, sinon la valeur commune ``<k>``."""
    return V(f"{port}_{k}") if f"{port}_{k}" in IDS else V(k)

N_HOURS = 8760
ANNEES = [2030, 2035, 2040, 2045, 2050]
ZONE = "port"
ELEC, RESEAU, MGO = "electricite", "reseau", "mgo"
PORTS = ("alesund", "mindelo")
NOMS = {"alesund": "Ålesund", "mindelo": "Mindelo"}


# --------------------------------------------------------------------------- données

def pv_profil(port: str) -> np.ndarray:
    """Facteur de charge horaire du PV (PVGIS, ``donnees/``), après contrôle de l'empreinte."""
    f = ICI / "donnees" / "pv_pvgis.csv"
    attendu = json.loads((ICI / "donnees" / "sources.json").read_text(encoding="utf-8"))["pv_pvgis.csv"]["sha256"]
    if hashlib.sha256(f.read_bytes()).hexdigest() != attendu:
        raise ValueError(f"{f.name} ne correspond pas à son empreinte (donnees/sources.json) : relancer construire_donnees.py")
    return pd.read_csv(f)[port].to_numpy(dtype=float)


def prix_reseau(port: str) -> dict[int, np.ndarray]:
    """Prix d'achat de l'électricité du réseau, hors CO₂, par année d'exploitation (€/MWh, 8 760 valeurs).

    Ålesund : coût marginal du TYNDP 2026 NT+ en Norvège centre (NO3 ; 2045 et 2050 reprennent 2040, dernière année
    publiée), plus un tarif d'acheminement. Mindelo : pas de marché de gros, un tarif plat.
    """
    if port == "alesund":  # Linja 2024 : acheminement, plus une taxe sur l'électricité réduite de janvier à mars
        serie = {a: load_prices("tyndp2026_no3", "NT+", "NO3", a)["import_price"].to_numpy() for a in (2030, 2035, 2040)}
        taxe = np.where(mois_des_heures(2030) <= 3, V("alesund_taxe_hiver_eur_mwh"), V("alesund_taxe_eur_mwh"))
        return {y: serie[min(y, 2040)] + V("alesund_acheminement_eur_mwh") + taxe for y in ANNEES}
    return {y: np.full(N_HOURS, V("mindelo_tarif_eur_mwh")) for y in ANNEES}


def calendrier(annee: int) -> pd.DatetimeIndex:
    """Les 8 760 heures de l'année, en heure d'hiver, sans le 29 février (convention des prix, du PV et des escales)."""
    t = pd.date_range(f"{annee}-01-01", f"{annee + 1}-01-01", freq="h", inclusive="left")
    return t[~((t.month == 2) & (t.day == 29))]


def mois_des_heures(annee: int) -> np.ndarray:
    return np.asarray(calendrier(annee).month)


def heures_pointe(annee: int) -> np.ndarray:
    """Masque des heures où Linja mesure la pointe mensuelle : du lundi au vendredi, de 6 h à 23 h (fériés non retirés)."""
    t = calendrier(annee)
    h0, h1 = (int(x) for x in H.value("alesund_fenetre_pointe_h"))
    return np.asarray((t.day_of_week < 5) & (t.hour >= h0) & (t.hour < h1))


def tarif_puissance_mois() -> np.ndarray:
    """€/MW de pointe, mois par mois (janvier à décembre) : tarif d'hiver d'octobre à mars, d'été d'avril à septembre."""
    m = np.arange(1, 13)
    return np.where((m >= 4) & (m <= 9), V("alesund_tarif_puissance_ete"), V("alesund_tarif_puissance_hiver"))


def conso_port(port: str, annee: int) -> np.ndarray:
    """Consommation propre du port (MW, 8 760 valeurs), servie par le même raccordement ; des zéros si le cas n'en a pas.

    Ålesund : le profil horaire 2024 du projet ORION (``donnees/alesund_orion/``, colonne ``residual_load_kWh``),
    après contrôle de l'empreinte, sans le 29 février, répété chaque année comme dans le projet. Le profil est décalé de
    quelques jours pour que les jours de la semaine tombent juste (le tarif de puissance ne compte que les jours
    ouvrés). Ses heures sont prises en heure d'hiver (UTC+1) : la série n'a ni trou ni doublon aux changements d'heure,
    et son facteur de charge PV suit celui de PVGIS ramené à UTC+1 sans décalage.
    """
    if f"{port}_conso_port_mw" not in IDS:
        return np.zeros(N_HOURS)
    f = ICI / "donnees" / "alesund_orion" / "fixed_2024.csv"
    attendu = json.loads((ICI / "donnees" / "sources.json").read_text(encoding="utf-8"))["alesund_orion/fixed_2024.csv"]["sha256"]
    if hashlib.sha256(f.read_bytes()).hexdigest() != attendu:
        raise ValueError(f"{f.name} ne correspond pas à son empreinte (donnees/sources.json) : relancer construire_donnees.py conso")
    d = pd.read_csv(f, parse_dates=["Date"])
    mw = d.loc[~((d.Date.dt.month == 2) & (d.Date.dt.day == 29)), "residual_load_kWh"].to_numpy(dtype=float) / 1000
    if abs(mw.mean() / V(f"{port}_conso_port_mw") - 1) > 0.01:
        raise ValueError(f"profil de {f.name} : moyenne {mw.mean():.3f} MW, hypotheses.yaml dit {V(f'{port}_conso_port_mw')}")
    jours = (calendrier(annee)[0].day_of_week - calendrier(2024)[0].day_of_week) % 7
    return np.roll(mw, -24 * jours)


def co2_mgo_t_mwh() -> float:
    """t CO₂ par MWh de MGO (contenu énergétique)."""
    return V("saeedi_co2_mgo_kg_t") / 1000 / V("saeedi_pci_mgo_mwh_t")


def prix_mgo_eur_mwh() -> float:
    return V("saeedi_prix_mgo_eur_t") / V("saeedi_pci_mgo_mwh_t")


def demandes(port: str, graine: int = 1, trafic: float = 1.0) -> dict[int, tuple[np.ndarray, np.ndarray, dict]]:
    """``{année: (demande par poste, demande en rade, résumé)}`` tirées par ``escales.py``."""
    out = {}
    if port == "alesund":  # les escales publiées par le projet ORION (Zenodo)
        postes = int(H.value("alesund_postes"))
        for y in ANNEES:
            e = E.depuis_zenodo(y, postes, graine, trafic)
            q, rade = E.profils(e, postes)
            out[y] = (q, rade, E.resume(e))
        return out
    t = E.Trafic.depuis(H, port, trafic)
    for y in ANNEES:
        e = E.tirer(t, port, y, graine)
        q, rade = E.profils(e, t.postes)
        out[y] = (q, rade, E.resume(e))
    return out


def _frame(values: dict[int, np.ndarray], col: str) -> pl.DataFrame:
    return pl.concat([pl.DataFrame({"hour": np.arange(N_HOURS), "year_op": np.full(N_HOURS, y),
                                    col: np.asarray(v, dtype=float)}) for y, v in values.items()]).with_columns(
        pl.col("hour", "year_op").cast(pl.Int64))


# --------------------------------------------------------------------------- modèle

def construire(port: str, dem: dict, *, prix_co2: float, capex_mult: float = 1.0, pv: bool | None = None,
               batterie: bool = True):
    """Le modèle pommes du port ; renvoie ``(model, ressources des postes)``."""
    pv = True if pv is None else pv
    postes = dem[ANNEES[0]][0].shape[0]
    quais = [f"quai_{k + 1}" for k in range(postes)]
    vies = {"ops": int(V("duree_vie_quai_ans")), "raccordement": int(V("duree_vie_reseau_ans")),
            "pv": int(Vp(port, "pv_duree")), "batterie": int(Vp(port, "bat_duree")), "aux": 100}
    r = V("wacc")
    model = EnergyModel(name=f"cas_M_{port}", folder=Path(tempfile.mkdtemp(prefix=f"pommes_M_{port}_")),
                        hours=list(range(N_HOURS)), year_ops=ANNEES, year_invs=ANNEES,
                        year_decs=sorted({y + v for y in ANNEES for v in vies.values()}), modes=[],
                        resources=[ELEC, RESEAU, MGO, *quais])
    ef_reseau = V(f"{port}_co2_reseau_g_kwh") / 1000  # t/MWh
    with model.context():
        EconomicHypothesis("eco", discount_rate=0.0, year_ref=ANNEES[0], planning_step=1)
        TimeStepManager("pas", time_step_duration=1.0, operation_year_duration=float(N_HOURS))
        a = Area(ZONE)
        for res in (ELEC, RESEAU, MGO, *quais):
            a.add_component(LoadShedding(name=f"delestage_{res}", resource=res, max_capacity=0.0))
            a.add_component(Spillage(name=f"ecretement_{res}", resource=res, max_capacity=0.0))
        # Achats : le réseau (au prix horaire + CO₂) et le MGO ; aucune autre ressource ne s'achète (piège de pommes :
        # une ressource sans NetImport à elle s'importerait gratuitement).
        prix = {y: p + prix_co2 * ef_reseau for y, p in prix_reseau(port).items()}
        a.add_component(NetImport(name="achat_reseau", resource=RESEAU, import_price=_frame(prix, "import_price"),
                                  max_yearly_energy_export=0.0))
        a.add_component(NetImport(name="achat_mgo", resource=MGO, import_price=prix_mgo_eur_mwh() + prix_co2 * co2_mgo_t_mwh(),
                                  max_yearly_energy_export=0.0))
        for res in (ELEC, *quais):
            a.add_component(NetImport(name=f"achat_{res}", resource=res, max_yearly_energy_import=0.0,
                                      max_yearly_energy_export=0.0))
        if f"{port}_conso_port_mw" in IDS:  # la consommation propre du port passe par le même raccordement
            a.add_component(Demand(name="conso_port", resource=ELEC,
                                   demand=_frame({y: conso_port(port, y) for y in ANNEES}, "demand")))
        # Raccordement au réseau : l'existant (gratuit, posé en 2030) et le renforcement (à construire).
        a.add_component(ConversionTechnology(
            name="raccordement_existant", factor={RESEAU: -1.0, ELEC: 1.0}, invest_cost=0.0,
            life_span=vies["raccordement"], power_capacity_investment_max={y: (V(f"{port}_raccordement_mw") if y == ANNEES[0]
                                                                              else 0.0) for y in ANNEES}))
        a.add_component(ConversionTechnology(
            name="renforcement", factor={RESEAU: -1.0, ELEC: 1.0}, invest_cost=V("renforcement_eur_mw"),
            life_span=vies["raccordement"], finance_rate=r))
        if pv:
            a.add_component(ConversionTechnology(
                name="pv", factor={ELEC: 1.0}, availability=_frame({y: pv_profil(port) for y in ANNEES}, "availability"),
                invest_cost=Vp(port, "pv_invest"), fixed_cost=Vp(port, "pv_fixe"), life_span=vies["pv"], finance_rate=r))
        if batterie and f"{port}_bat_ratio_h" in IDS:  # Ålesund : batterie de 4 h, coûts par MWh (projet ORION)
            a.add_component(StorageTechnology(
                name="batterie", factor_in={ELEC: -1.0 / V(f"{port}_bat_rendement_charge")},
                factor_out={ELEC: V(f"{port}_bat_rendement_decharge")}, factor_keep={ELEC: 0.0},
                invest_cost_energy=V(f"{port}_bat_energie"), fixed_cost_energy=V(f"{port}_bat_fixe_energie"),
                energy_to_power_ratio=V(f"{port}_bat_ratio_h"), life_span=vies["batterie"], finance_rate=r))
        elif batterie:
            a.add_component(StorageTechnology(
                name="batterie", factor_in={ELEC: -1.0}, factor_out={ELEC: V("bat_rendement")}, factor_keep={ELEC: 0.0},
                invest_cost_power=V("bat_puissance"), invest_cost_energy=V("bat_energie"),
                fixed_cost_power=V("bat_fixe"), life_span=vies["batterie"], finance_rate=r))
        # Chaque poste : son shore power (l'existant, gratuit, et le neuf, à construire) et les groupes des navires
        # (déjà à bord : capacité gratuite).
        existant = [float(x) for x in H.value(f"{port}_ops_existant_mw")]
        for k, q in enumerate(quais):
            if existant[k] > 0:
                a.add_component(ConversionTechnology(
                    name=f"ops_existant_{q}", factor={ELEC: -1.0, q: 1.0}, invest_cost=0.0, fixed_cost=V("fixe_quai_mw_an"),
                    life_span=vies["ops"], power_capacity_investment_min={y: existant[k] if y == ANNEES[0] else 0.0
                                                                          for y in ANNEES},
                    power_capacity_investment_max={y: existant[k] if y == ANNEES[0] else 0.0 for y in ANNEES}))
            a.add_component(Demand(name=f"demande_{q}", resource=q,
                                   demand=_frame({y: dem[y][0][k] for y in ANNEES}, "demand")))
            a.add_component(ConversionTechnology(
                name=f"ops_{q}", factor={ELEC: -1.0, q: 1.0}, invest_cost=V("capex_quai_mw") * 1e6 * capex_mult,  # M€/MW → €/MW
                fixed_cost=V("fixe_quai_mw_an"), life_span=vies["ops"], finance_rate=r))
            a.add_component(ConversionTechnology(
                name=f"aux_{q}", factor={MGO: -1.0 / V("saeedi_rendement_groupe_diesel"), q: 1.0}, invest_cost=0.0,
                life_span=vies["aux"]))
    return model, quais


def hook_part_ops(part: float, quais: list[str]):
    """Variante réglementaire : chaque année, les groupes ne servent pas plus de ``1 − part`` de la demande à quai."""

    def hook(lp, params):
        x = lp.variables["operation_conversion_power"].sel(area=ZONE)
        aux = x.sel(conversion_tech=[f"aux_{q}" for q in quais]).sum(["conversion_tech", "hour"])  # noqa: E501
        dem = params["demand"].sel(area=ZONE, resource=quais).sum(["resource", "hour"])
        lp.add_constraints(aux <= (1 - part) * dem, name="part_ops_min")

    return hook


def hook_tarifs(port: str):
    """Ce que pommes n'écrit pas : à Ålesund, le tarif de puissance de Linja (une pointe par mois, mesurée sur les
    heures ouvrées de 6 h à 23 h, payée au tarif du mois) et le coût variable de la batterie par MWh déchargé."""
    if port != "alesund":
        return None

    def hook(lp, params):
        y = params.year_op.values
        soutirage = lp.variables["operation_net_import_import"].sel(area=ZONE, resource=RESEAU)  # hour × year_op
        heures = soutirage.coords["hour"].values
        fenetre = xr.DataArray(np.stack([heures_pointe(a) for a in y], axis=1), dims=("hour", "year_op"),
                               coords={"hour": heures, "year_op": y})
        zero = xr.DataArray(np.zeros((12, len(y))), dims=("mois", "year_op"), coords={"mois": np.arange(1, 13), "year_op": y})
        pointe = lp.add_variables(lower=zero, name="pointe_mensuelle")
        mois = mois_des_heures(2030)
        for m in range(1, 13):  # une contrainte par heure du mois ; hors fenêtre, elle se réduit à pointe ≥ 0
            h = heures[mois == m]
            lp.add_constraints(soutirage.sel(hour=h).where(fenetre.sel(hour=h)) - pointe.sel(mois=m, drop=True) <= 0,
                               name=f"pointe_mois_{m}")
        tarif = xr.DataArray(tarif_puissance_mois(), dims="mois", coords={"mois": np.arange(1, 13)})
        lp.objective = lp.objective + (tarif * pointe).sum()
        if "operation_storage_power_out" in lp.variables:
            out = lp.variables["operation_storage_power_out"].sel(area=ZONE, storage_tech="batterie")
            lp.objective = lp.objective + V("alesund_bat_variable") * V("alesund_bat_rendement_decharge") * out.sum()

    return hook


def hooks(*fns):
    fns = [f for f in fns if f is not None]
    return (lambda lp, params: [f(lp, params) for f in fns]) if fns else None


def cout_puissance(soutirage: np.ndarray, annee: int) -> float:
    """Tarif de puissance d'une année pour un soutirage horaire (MW) : Σ_mois tarif × pointe du mois."""
    mois, fen = mois_des_heures(annee), heures_pointe(annee)
    tarif = tarif_puissance_mois()
    return float(sum(tarif[m - 1] * soutirage[(mois == m) & fen].max(initial=0.0) for m in range(1, 13)))


# --------------------------------------------------------------------------- résolution et lecture

def _par_an(da, dims_keep=("year_op",)):
    return da.sum([d for d in da.dims if d not in dims_keep])


def run(port: str = "alesund", prix_co2: float | None = None, *, capex_mult: float = 1.0, graine: int = 1,
        trafic: float = 1.0, pv: bool | None = None, batterie: bool = True, part_ops_min: float | None = None,
        extrait: bool = False) -> dict:
    """Résout le cas pour un port ; renvoie ce que lisent la grille, la page et le notebook."""
    prix_co2 = V("prix_co2_central") if prix_co2 is None else prix_co2
    dem = demandes(port, graine, trafic)
    model, quais = construire(port, dem, prix_co2=prix_co2, capex_mult=capex_mult, pv=pv, batterie=batterie)
    lp = solve_with_extra_constraints(model, hooks(hook_part_ops(part_ops_min, quais) if part_ops_min else None,
                                                   hook_tarifs(port)))
    s = lp.solution
    cap = s["operation_conversion_power_capacity"].sel(area=ZONE).to_pandas()  # conversion_tech × year_op
    flux = _par_an(s["operation_conversion_power"].sel(area=ZONE), ("conversion_tech", "year_op")).to_pandas()
    imp = s["operation_net_import_import"].sel(area=ZONE).sum("hour").to_pandas()  # resource × year_op
    ef_r, ef_m = V(f"{port}_co2_reseau_g_kwh") / 1000, co2_mgo_t_mwh()
    eta = V("saeedi_rendement_groupe_diesel")
    prix_m = prix_mgo_eur_mwh()
    couts = s["annualised_totex"].sel(area=ZONE).to_pandas()  # par year_op, CO₂ compris (dans les prix)
    prix_r = prix_reseau(port)
    abonnement = V(f"{port}_abonnement_eur_an") if f"{port}_abonnement_eur_an" in IDS else 0.0
    soutirage = s["operation_net_import_import"].sel(area=ZONE, resource=RESEAU)
    sortie_bat = (s["operation_storage_power_out"].sel(area=ZONE, storage_tech="batterie").sum("hour").to_pandas()
                  if "operation_storage_power_out" in s and port == "alesund" else None)
    ops_q = {q: [t for t in (f"ops_{q}", f"ops_existant_{q}") if t in cap.index] for q in quais}
    ops = [t for q in quais for t in ops_q[q]]
    annees = []
    for y in ANNEES:
        q, rade, res = dem[y]
        rade_mwh = float(rade.sum())
        e_res, e_mgo = float(imp.loc[RESEAU, y]), float(imp.loc[MGO, y])
        co2 = e_res * ef_r + (e_mgo + rade_mwh / eta) * ef_m
        cout = float(couts.loc[y]) - prix_co2 * (e_res * ef_r + e_mgo * ef_m) + rade_mwh / eta * prix_m
        dem_tot = float(q.sum()) + rade_mwh
        co2_0 = dem_tot / eta * ef_m
        # Hors pommes : tarif de puissance, coût variable de la batterie, abonnement ; au contrefactuel, le port
        # achète quand même sa consommation propre (énergie, puissance, abonnement), et en émet le CO₂.
        puissance = cout_puissance(soutirage.sel(year_op=y).values, y) if port == "alesund" else 0.0
        bat_var = (V("alesund_bat_variable") * V("alesund_bat_rendement_decharge") * float(sortie_bat.loc[y])
                   if sortie_bat is not None else 0.0)
        cout += puissance + bat_var + abonnement
        conso = conso_port(port, y)
        conso_mwh = float(conso.sum())
        cout_0 = (dem_tot / eta * prix_m + float((prix_r[y] * conso).sum()) + abonnement
                  + (cout_puissance(conso, y) if port == "alesund" else 0.0))
        co2_0 += conso_mwh * ef_r
        annees.append({
            "annee": y, "escales": res["escales"], "en_rade": res["en_rade"], "demande_mwh": dem_tot,
            "rade_mwh": rade_mwh, "pointe_mw": float(q.sum(axis=0).max()),
            "ops_mw": [round(float(cap.loc[ops_q[q], y].sum()), 2) for q in quais], "ops_total_mw": float(cap.loc[ops, y].sum()),
            "ops_neuf_mw": float(cap.loc[[f"ops_{q}" for q in quais], y].sum()),
            "reseau_mw": float(cap.loc["raccordement_existant", y] + cap.loc["renforcement", y]),
            "renforcement_mw": float(cap.loc["renforcement", y]),
            "pv_mw": float(cap.loc["pv", y]) if "pv" in cap.index else 0.0,
            "ops_mwh": float(flux.loc[ops, y].sum()), "aux_mwh": float(flux.loc[[f"aux_{k}" for k in quais], y].sum()),
            "pv_mwh": float(flux.loc["pv", y]) if "pv" in flux.index else 0.0, "reseau_mwh": e_res,
            "cout_meur": cout / 1e6, "co2_t": co2, "cout_0_meur": cout_0 / 1e6, "co2_0_t": co2_0,
            "tarif_puissance_meur": puissance / 1e6, "pointe_reseau_mw": float(soutirage.sel(year_op=y).max()),
            "conso_port_mwh": conso_mwh,
        })
        annees[-1]["part_ops"] = annees[-1]["ops_mwh"] / dem_tot if dem_tot else 0.0
    if "operation_storage_power_capacity" in s:
        sp = s["operation_storage_power_capacity"].sel(area=ZONE).to_pandas()
        se = s["operation_storage_energy_capacity"].sel(area=ZONE).to_pandas()
        for a in annees:
            a["batterie_mw"], a["batterie_mwh"] = float(sp.loc["batterie", a["annee"]]), float(se.loc["batterie", a["annee"]])
    d = pd.DataFrame(annees)
    atc, ate, atc0, ate0 = d.cout_meur.mean(), d.co2_t.mean(), d.cout_0_meur.mean(), d.co2_0_t.mean()
    out = {"port": port, "prix_co2": prix_co2, "capex_mult": capex_mult, "graine": graine, "trafic": trafic,
           "pv": bool(True if pv is None else pv), "batterie": batterie, "part_ops_min": part_ops_min,
           "postes": len(quais), "atc_meur": atc, "ate_t": ate, "atc_0_meur": atc0, "ate_0_t": ate0,
           "cout_tonne_evitee": (atc - atc0) * 1e6 / (ate0 - ate) if ate0 - ate > 1 else None,
           "annees": annees, **model.solve_times,
           "taille": {"colonnes": int(lp.nvars), "lignes": int(lp.ncons)}}
    if extrait:  # une semaine chargée de 2040, pour la page : demande à quai, shore power, groupes, PV, réseau
        y = 2040
        q = dem[y][0].sum(axis=0)
        h0 = int(np.argmax(np.convolve(q, np.ones(168), "valid")))
        sl = slice(h0, h0 + 168)
        x = s["operation_conversion_power"].sel(area=ZONE, year_op=y)
        g = lambda techs: x.sel(conversion_tech=[t for t in techs if t in x.conversion_tech.values]).sum(
            "conversion_tech").values[sl].round(2).tolist()
        out["semaine"] = {"annee": y, "heure_0": h0, "demande": q[sl].round(2).tolist(), "ops": g(ops),
                          "aux": g([f"aux_{k}" for k in quais]), "pv": g(["pv"]),
                          "reseau": g(["raccordement_existant", "renforcement"])}
    return out


if __name__ == "__main__":
    import logging
    logging.disable(logging.WARNING)
    for p in PORTS:
        r = run(p)
        print(p, f"ATC {r['atc_meur']:.2f} M€/an, ATE {r['ate_t']:.0f} t/an (sans OPS : {r['atc_0_meur']:.2f}, "
                 f"{r['ate_0_t']:.0f}) ; {r['resolution_s']:.1f} s, {r['taille']}")
        for a in r["annees"]:
            print("  ", a["annee"], a["escales"], "OPS", a["ops_mw"], "réseau", round(a["reseau_mw"], 1), "PV",
                  round(a["pv_mw"], 1), "part", round(a["part_ops"], 2))
