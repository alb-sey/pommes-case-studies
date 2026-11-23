"""Construit ``data/systeme/`` : le système électrique français du TYNDP 2026 NT+, pour les cas B et C.

Trois fichiers, inscrits dans ``data/systeme/datapackage.json`` (source, licence, SHA-256) ; le lecteur est
``pommes_cases.systeme_fr`` :

- ``fr_horaire.parquet`` : pour 2030, 2035 et 2040 et les trois scénarios météo (WS) publiés de chaque année, les
  séries horaires françaises des sorties du modèle de marché du TYNDP 2026 NT+ (demande native, recharge des VE,
  électrolyse, production nucléaire, hydraulique, autres productions, solde des échanges, coût marginal) ;
- ``fr_parc.parquet`` : capacités installées en France, prix des combustibles et du CO₂, rendements et facteurs
  d'émission, effacements, électrolyseurs, paramètres de la flotte de VE, coefficients du COP des pompes à chaleur ;
- ``fr_ve_profils.parquet`` : profils journaliers de conduite et de connexion des VE (semaine, week-end).

Sources (ENTSO-E & ENTSOG, TYNDP 2026 Scenarios, version provisoire du 10/06/2026, CC BY 4.0) lues dans
``Code/Data/Data_TYNDP2026`` : sorties horaires converties par ``tyndp2026 hourly`` (paquet public
https://git.persee.minesparis.psl.eu/energy-alternatives/tyndp2026), PEMMDB et CommonData convertis par
``tyndp2026 pemmdb`` et ``tyndp2026 fuels``, classeurs ``Electric-Vehicle/*.xlsx`` et ``Heat/COP_<année>.xlsx``
(COP lu dans sa conversion Parquet ``output/derived/demande_ws_thermo/cop_TY<année>.parquet`` quand elle existe).

    python data/construire_systeme.py                      # depuis Code/Data/Data_TYNDP2026
    python data/construire_systeme.py --data <dossier>     # autre emplacement du paquet TYNDP 2026
"""

from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
from pathlib import Path

import numpy as np
import openpyxl
import pandas as pd

ICI = Path(__file__).resolve().parent
SORTIE = ICI / "systeme"
REPO = ICI.parent
N_HOURS = 8760
DATA = Path.home() / "Documents" / "Code" / "Data" / "Data_TYNDP2026"
ANNEES = (2030, 2035, 2040)
WS_PUBLIES = {2030: ("WS003", "WS021", "WS029"), 2035: ("WS032", "WS037", "WS059"), 2040: ("WS065", "WS071", "WS077")}
SOURCE = "ENTSO-E & ENTSOG, TYNDP 2026 Scenarios, National Trends + (version provisoire du 10/06/2026)"
LICENCE = "CC-BY-4.0"
ATTRIBUTION = "« TYNDP 2026 Scenarios », ENTSO-E & ENTSOG (version provisoire, juin 2026), CC BY 4.0"
URL = "https://2026.entsos-tyndp-scenarios.eu/download/"

# Séries horaires gardées : nom → (zone, catégorie commençant par…, élément contenant…) ; plusieurs entrées s'additionnent.
SERIES = {
    "demande_native": [("FR00", "Native Demand", ""), ("FR00RETE", "Native Demand", "")],
    "ve_fixe": [("FR00", "EV charge", "Fixed"), ("FR00RETE", "EV charge", "Fixed")],
    "ve_charge": [("FR00", "EV charge", ""), ("FR00RETE", "EV charge", "")],
    "ve_decharge": [("FR00", "EV discharge", ""), ("FR00RETE", "EV discharge", "")],
    "electrolyse": [("FR00", "Electrolyzers to H2", "")],
    "pac_hybride": [("FR00RETE", "CH4 Heat Pump (load)", "")],
    "nucleaire": [("FR00", "Nuclear", "")],
    "fil_eau": [("FR00", "Run-of-River", "")],
    "lac": [("FR00", "Reservoir", "")],
    "step_turbine": [("FR00", "Pump Storage - Open Loop (turbine)", ""), ("FR00", "Pump Storage - Closed Loop (turbine)", "")],
    "step_pompe": [("FR00", "Pump Storage - Open Loop (pump)", ""), ("FR00", "Pump Storage - Closed Loop (pump)", "")],
    "autres_enr": [("FR00", "Others renewable", "")],
    "autres_non_enr": [("FR00", "Others non-renewable", "")],
    "gaz": [("FR00", "Gas ", "")],
    "fioul": [("FR00", "Light oil", "")],
    "effacement": [("FR00", "Demand Side Response", "")],
    "pv": [("FR00", "Solar (Photovoltaic)", "")],
    "pv_toiture": [("FR00RETE", "Solar (Photovoltaic)", "")],
    "eolien_terrestre": [("FR00", "Wind Onshore", "")],
    "eolien_mer": [("FR00", "Wind Offshore", "")],
    "batterie": [("FR00", "Battery Storage discharge", "")],
    "solde_export": [("FR00", "Balance", ""), ("FR00RETE", "Balance", "")],
    "defaillance": [("FR00", "Energy Not Served", ""), ("FR00RETE", "Energy Not Served", "")],
    "ecretement": [("FR00", "RES curtailment", ""), ("FR00RETE", "RES curtailment", "")],
    "prix": [("FR00", "Marginal Cost", "")],
}

# Capacités installées (sorties horaires, onglet « installed ») : nom → (zone, item) ; plusieurs s'additionnent.
CAPACITES = {
    "nucleaire": [("FR00", "Nuclear")],
    "ccgt": [("FR00", "Gas CCGT new"), ("FR00", "Gas CCGT present 1"), ("FR00", "Gas CCGT present 2")],
    "ocgt": [("FR00", "Gas OCGT new"), ("FR00", "Gas OCGT old")],
    "fioul": [("FR00", "Light oil")],
    "fil_eau": [("FR00", "Run-of-River")],
    "lac": [("FR00", "Reservoir")],
    "step": [("FR00", "Pump Storage - Open Loop (turbine)"), ("FR00", "Pump Storage - Closed Loop (turbine)")],
    "eolien_terrestre": [("FR00", "Wind Onshore")],
    "eolien_mer": [("FR00", "Wind Offshore")],
    "pv": [("FR00", "Solar (Photovoltaic)")],
    "pv_toiture": [("FR00RETE", "Solar (Photovoltaic)")],
    "autres_enr": [("FR00", "Others renewable")],
    "autres_non_enr": [("FR00", "Others non-renewable")],
    "effacement": [("FR00", "Demand Side Response")],
    "electrolyse": [("FR00", "Electrolyzers P2G")],
    "batterie": [("FR00", "Li-Ion Battery Capacity")],
    "batterie_gwh": [("FR00", "Li-Ion Battery Volume")],
}
# Rendement (PCI) et facteur d'émission (kg/GJ) des centrales, CommonData du TYNDP 2026.
CENTRALES = {"ccgt": ("Gas", "CCGT present 2"), "ocgt": ("Gas", "OCGT new"), "fioul": ("Light oil", "-"),
             "nucleaire": ("Nuclear", "-")}
COMBUSTIBLES = {"gaz": "Natural Gas", "fioul": "Light oil", "nucleaire": "Nuclear"}


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def horaire(data: Path) -> pd.DataFrame:
    out = []
    for ty in ANNEES:
        cat = pd.read_parquet(data / "output" / "hourly" / f"series_TY{ty}.parquet")
        for ws in WS_PUBLIES[ty]:
            v = pd.read_parquet(data / "output" / "hourly" / "values" / f"TY{ty}" / ws / "FR.parquet")
            if len(v) != N_HOURS:
                raise ValueError(f"TY{ty} {ws} : {len(v)} heures")
            c = cat[(cat.ws == ws) & (cat.country == "FR")]
            ligne = {"annee": ty, "meteo": ws, "hour": np.arange(N_HOURS)}
            for nom, regles in SERIES.items():
                total = np.zeros(N_HOURS)
                for zone, debut, contient in regles:
                    sel = c[c.sheet.isin(("E-Market", "Prosumer")) & (c.zone == zone) & c.category.str.startswith(debut)
                            & c.element.str.contains(contient, regex=False)]
                    for s in sel.series:
                        total += v[str(s)].to_numpy(dtype=float)
                ligne[nom] = np.round(total, 1 if nom != "prix" else 3)
            out.append(pd.DataFrame(ligne))
    df = pd.concat(out, ignore_index=True)
    df["annee"] = df["annee"].astype("int16")
    df["hour"] = df["hour"].astype("int16")
    for c in SERIES:
        df[c] = df[c].astype("float32")
    return df


def parc(data: Path) -> pd.DataFrame:
    rows = []

    def add(annee, cle, valeur, unite, source):
        rows.append({"annee": annee, "cle": cle, "valeur": float(valeur), "unite": unite, "source": source})

    fuels = pd.read_parquet(data / "output" / "fuels.parquet")
    common = pd.read_parquet(data / "output" / "commondata.parquet")
    for ty in ANNEES:
        inst = pd.read_parquet(data / "output" / "hourly" / f"installed_TY{ty}.parquet")
        inst = inst[(inst.country == "FR") & (inst.ws == WS_PUBLIES[ty][0])]
        for nom, regles in CAPACITES.items():
            v = sum(inst[(inst.zone == z) & (inst["item"] == it)]["value"].sum() for z, it in regles)
            add(ty, f"capacite_{nom}", v * 1000, "MWh" if nom.endswith("_gwh") else "MW",
                "sorties horaires du TYNDP 2026 NT+, capacités installées (installed_TY)")
        cap = pd.read_parquet(data / "output" / "pemmdb" / f"TY{ty}" / "capacities.parquet")
        cap = cap[cap.node == "FR00"]
        step = cap[cap["item"].str.contains("Pump Storage") & cap["item"].str.contains("reservoir capacity")]
        add(ty, "energie_step", step.value_mw.sum(), "MWh", "PEMMDB du TYNDP 2026, onglet Hydro (réservoirs des STEP)")
        lac = cap[cap["item"] == "Reservoir - Total reservoir capacity"]
        add(ty, "energie_lac", lac.value_mw.sum(), "MWh", "PEMMDB du TYNDP 2026, onglet Hydro")
        dsr = pd.read_parquet(data / "output" / "pemmdb" / f"TY{ty}" / "dsr.parquet")
        dsr = dsr[dsr.node == "FR00"]
        add(ty, "prix_effacement", (dsr.price_eur_per_mwh * dsr.capacity_mw).sum() / dsr.capacity_mw.sum(), "€/MWh",
            "PEMMDB du TYNDP 2026, effacements (DSR), prix de la bande")
        ely = pd.read_parquet(data / "output" / "pemmdb" / f"TY{ty}" / "electrolyser.parquet")
        ely = ely[(ely.node == "FR00") & (ely.capacity_mw > 0)]
        add(ty, "rendement_electrolyse", (ely.efficiency * ely.capacity_mw).sum() / ely.capacity_mw.sum(), "MWh H2/MWh",
            "PEMMDB du TYNDP 2026, électrolyseurs")
        f = fuels[fuels.ty == ty]
        for nom, fuel in COMBUSTIBLES.items():
            add(ty, f"prix_{nom}", f[f.fuel == fuel].eur_per_mwh.iloc[0], "€/MWh PCI", "TYNDP2026Scenarios_Fuel_CO2_Prices.xlsx")
        add(ty, "prix_co2", f[f.fuel == "CO2 price"].value.iloc[0], "€/t", "TYNDP2026Scenarios_Fuel_CO2_Prices.xlsx")
        for nom, (fuel, typ) in CENTRALES.items():
            r = common[(common.fuel == fuel) & (common["type"] == typ)].iloc[0]
            add(ty, f"rendement_{nom}", r.efficiency, "MWh élec/MWh PCI", "PEMMDB_CommonData.xlsx")
            add(ty, f"co2_{nom}", r.co2_kg_per_gj * 3.6 / 1000, "t/MWh PCI", "PEMMDB_CommonData.xlsx")
            add(ty, f"variable_{nom}", r.vom_eur_per_mwh, "€/MWh élec", "PEMMDB_CommonData.xlsx")
    # Capacités d'échange de la France par frontière : flux extrêmes des sorties horaires (3 WS), vus de la France
    for ty in ANNEES:
        cat = pd.read_parquet(data / "output" / "hourly" / f"series_TY{ty}.parquet")
        flux = {}
        for ws in WS_PUBLIES[ty]:
            c = cat[(cat.ws == ws) & (cat.country == "FR") & (cat.sheet == "Exchanges") & cat.category.str.startswith("E-Market Exchanges")
                    & cat.element.str.contains("FR00", regex=False)]
            v = pd.read_parquet(data / "output" / "hourly" / "values" / f"TY{ty}" / ws / "FR.parquet")
            for _, r in c.iterrows():
                a, b = r.element.split("-")
                x = v[str(r.series)].to_numpy(float) * (1 if a == "FR00" else -1)  # > 0 : la France exporte
                voisin = (b if a == "FR00" else a)[:2]
                e, i = flux.get(voisin, (0.0, 0.0))
                flux[voisin] = (max(e, x.max()), max(i, -x.min()))
        for voisin, (e, i) in sorted(flux.items()):
            if e > 0 or i > 0:
                add(ty, f"ntc_export_{voisin}", e, "MW", "sorties horaires du TYNDP 2026 NT+, flux maximal vers le voisin (3 WS)")
                add(ty, f"ntc_import_{voisin}", i, "MW", "sorties horaires du TYNDP 2026 NT+, flux maximal depuis le voisin (3 WS)")
    # Flotte de VE (voitures particulières) et recharge
    ev = DATA_EV(data)
    for r in ev["etm"]:
        if r[0] == "FR" and r[1] == "Passenger" and r[2] in (*ANNEES, 2050):
            add(r[2], "ve_nombre", r[4], "véhicules", "Electric-Vehicle/EV_ETM_DATA.xlsx (FR, Passenger)")
            add(r[2], "ve_energie", r[6] * 1e6, "MWh/an", "Electric-Vehicle/EV_ETM_DATA.xlsx (FR, Passenger)")
    for r in ev["flex"]:
        if r[0] == "FR00" and r[1] in (*ANNEES, 2050):
            add(r[1], "ve_part_flexible", r[3] / 100, "-", "Electric-Vehicle/EV_FLEX_SHARE.xlsx")
    for r in ev["misc"]:
        if r[0] in (*ANNEES, 2050):
            add(r[0], "ve_batterie", r[1], "kWh", "Electric-Vehicle/EV_MISC_PARAMETERS.xlsx")
            add(r[0], "ve_part_domicile", r[3] / 100, "-", "Electric-Vehicle/EV_MISC_PARAMETERS.xlsx (pEVs prosumer)")
    for r in ev["bornes"]:
        if r[1] in (*ANNEES, 2050) and r[2] in ("Prosumer", "Street"):
            cle = "domicile" if r[2] == "Prosumer" else "rue"
            add(r[1], f"ve_borne_{cle}_kw", r[3], "kW", "Electric-Vehicle/EV_CHARGING STATIONS.xlsx")
            add(r[1], f"ve_borne_{cle}_par_ve", r[8], "-", "Electric-Vehicle/EV_CHARGING STATIONS.xlsx")
            if cle == "domicile":
                add(r[1], "ve_rendement_charge", r[5] / 100, "-", "Electric-Vehicle/EV_CHARGING STATIONS.xlsx")
    # COP des pompes à chaleur en France : cubique de la température (PECD v4.2 du même WS)
    t = pd.read_parquet(REPO / "data" / "meteo" / "pecd2026.parquet", columns=["zone", "annee", "meteo", "hour", "temperature"])
    for ty in ANNEES:
        f = data / "output" / "derived" / "demande_ws_thermo" / f"cop_TY{ty}.parquet"
        if not f.exists():
            raise FileNotFoundError(f"{f} : convertir d'abord Heat/COP_{ty}.xlsx (nœud FR00, colonnes par WS)")
        cop = pd.read_parquet(f, filters=[("node", "=", "FR00")])
        cop = cop.assign(hour=cop.hour - 1).merge(t[(t.zone == "FR") & (t.annee == ty)], left_on=["ws", "hour"],
                                                  right_on=["meteo", "hour"])
        # en float64 : la température du PECD est en float32, et polyfit en float32 ajustait mal le grand froid
        # (écart max 0,19 ; COP 2,33 au lieu de 2,50 à −10 °C en 2035)
        x, y = cop.temperature.astype(float), cop.cop.astype(float)
        coef = np.polyfit(x, y, 3)
        resid = y - np.polyval(coef, x)
        for k, c in zip(("cop_a3", "cop_a2", "cop_a1", "cop_a0"), coef):
            add(ty, k, c, "-", f"Heat/COP_{ty}.xlsx (FR00, {cop.ws.nunique()} WS), ajusté en cubique de la température "
                f"pondérée population du PECD v4.2 (écart max {np.abs(resid).max():.3f})")
    return pd.DataFrame(rows)


def DATA_EV(data: Path) -> dict:
    d = data / "input" / "input" / "model-input" / "national-trends" / "Electric-Vehicle"
    lire = lambda f: [r for r in openpyxl.load_workbook(d / f, read_only=True).active.iter_rows(values_only=True)][1:]  # noqa: E731
    return {"etm": lire("EV_ETM_DATA.xlsx"), "flex": lire("EV_FLEX_SHARE.xlsx"), "misc": lire("EV_MISC_PARAMETERS.xlsx"),
            "bornes": lire("EV_CHARGING STATIONS.xlsx"), "dispo": lire("AVAILABILITY_PROFILES.xlsx"),
            "conduite": lire("DRIVING_PROFILES.xlsx"), "dir": d}


def profils_ve(data: Path) -> pd.DataFrame:
    """Profils sur 24 h : part de l'énergie de conduite du jour, part des VE branchés (domicile, rue ; navetteurs ou non)."""
    ev = DATA_EV(data)
    rows = []
    for r in ev["conduite"][:24]:
        h = int(r[0]) - 1
        rows.append({"heure": h, "conduite_semaine": r[1], "conduite_weekend": r[2]})
    df = pd.DataFrame(rows)
    d = pd.DataFrame([r[:9] for r in ev["dispo"][:24]], columns=["h", "dom_nc_s", "rue_nc_s", "dom_nc_we", "rue_nc_we",
                                                                 "dom_c_s", "rue_c_s", "dom_c_we", "rue_c_we"])
    for k in d.columns[1:]:
        df[k] = d[k].astype(float).to_numpy()
    return df


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--data", type=Path, default=DATA, help="dossier Data_TYNDP2026 (input/ et output/)")
    a = ap.parse_args()
    SORTIE.mkdir(parents=True, exist_ok=True)
    h = horaire(a.data)
    p_h = SORTIE / "fr_horaire.parquet"
    h.to_parquet(p_h, index=False, compression="zstd", compression_level=19)
    p_p = SORTIE / "fr_parc.parquet"
    parc(a.data).to_parquet(p_p, index=False)
    p_v = SORTIE / "fr_ve_profils.parquet"
    profils_ve(a.data).to_parquet(p_v, index=False)
    commun = {"source": SOURCE, "url": URL, "licence": LICENCE, "attribution": ATTRIBUTION,
              "construit": dt.date.today().isoformat(), "script": "data/construire_systeme.py"}
    pkg = {
        "name": "pommes-case-studies-systeme",
        "description": "Le système électrique français du TYNDP 2026 NT+ (séries horaires, parc, VE), pour les cas B et "
                       "C. Lecteur : pommes_cases/systeme_fr.py.",
        "resources": [
            {"name": "fr_horaire", "type": "systeme", "path": p_h.name, "sha256": sha256(p_h), "rows": len(h),
             "titre": "Séries horaires françaises du modèle de marché du TYNDP 2026 NT+ (MW ; prix en €/MWh)",
             "colonnes": {k: "+".join(f"{z}:{c}{('/' + e) if e else ''}" for z, c, e in v) for k, v in SERIES.items()},
             "meteo": {str(k): list(v) for k, v in WS_PUBLIES.items()}, **commun},
            {"name": "fr_parc", "type": "systeme", "path": p_p.name, "sha256": sha256(p_p),
             "titre": "Parc, combustibles, CO₂, effacements, électrolyse, flotte de VE et COP des PAC en France, TYNDP 2026 NT+",
             **commun},
            {"name": "fr_ve_profils", "type": "systeme", "path": p_v.name, "sha256": sha256(p_v),
             "titre": "Profils journaliers des VE du TYNDP 2026 : conduite (part de l'énergie du jour), connexion "
                      "(part des VE branchés : domicile/rue × navetteurs ou non × semaine/week-end)", **commun},
        ],
    }
    (SORTIE / "datapackage.json").write_text(json.dumps(pkg, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    for p in (p_h, p_p, p_v):
        print(f"{p} : {p.stat().st_size / 1e6:.2f} Mo")


if __name__ == "__main__":
    main()
