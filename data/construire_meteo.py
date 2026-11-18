"""Construit les profils météo de ``data/meteo/`` depuis leurs sources.

Deux jeux, chacun un Parquet inscrit dans ``data/meteo/datapackage.json`` (source, licence, SHA-256) ; le lecteur
est ``pommes_cases.meteo``.

    python data/construire_meteo.py pecd2026     # local : paquet TYNDP 2026 + PECD v4.2 du disque
    python data/construire_meteo.py sites --telecharger   # ERA5 aux sites du cas J, par la CDS (~/.cdsapirc)
    python data/construire_meteo.py sites        # refait sites_era5.parquet depuis data/brut/era5_sites/

**pecd2026** : facteurs de charge horaires (PV au sol, PV en toiture, éolien terrestre, éolien en mer) du PECD
publié avec les scénarios TYNDP 2026 (ENTSO-E & ENTSOG, version provisoire du 10/06/2026, CC BY 4.0), aux mêmes
scénarios météo (WS) que les prix ``tyndp2026`` et ``etage1_tyndp2026`` ; température pondérée par la population
du PECD v4.2 (Copernicus C3S, ``sis-energy-pecd``) pour le même modèle climatique et la même année que chaque WS.
France : les 30 WS de 2030, 2035 et 2040, les 3 WS pondérés de 2050 ; DE, ES et IT : les 30 WS de 2040 (cas G,
multi-pays) et les 3 WS pondérés des autres années ; BE, CH, GB : les 3 WS pondérés de chaque année cible
(tableau 36 de la méthodologie du TYNDP 2026). Pas de température en 2050 (fenêtre 2045-2054 absente du PECD v4.2
téléchargé).

**sites** : ERA5 horaire (Copernicus C3S, ``reanalysis-era5-single-levels-timeseries``) aux quatre sites du cas J,
2015-2024, converti en facteurs de charge : PV par pvlib (décomposition d'Erbs, transposition de Hay-Davies, modèle
PVWatts, 10 % de pertes), éolien par la courbe de puissance de ``courbes_puissance.csv`` à 100 m. Seule étape qui
touche le réseau, et jamais à l'exécution d'un cas.

Dépendances en plus de requirements.txt : le paquet ``tyndp2026`` (lecteur du PECD,
https://git.persee.minesparis.psl.eu/energy-alternatives/tyndp2026 ; ``--tyndp2026-code`` pointe sur un clone),
``cdsapi`` pour ``--telecharger``.
"""

from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import io
import json
import sys
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd

ICI = Path(__file__).resolve().parent
SORTIE = ICI / "meteo"
BRUT = ICI / "brut" / "era5_sites"
N_HOURS = 8760
DATA = Path.home() / "Documents" / "Code" / "Data"

# ------------------------------------------------------------------ écriture commune
def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def ecrire(df: pd.DataFrame, nom: str, meta: dict) -> Path:
    """Écrit ``<nom>.parquet`` dans ``data/meteo`` et met à jour son entrée de ``datapackage.json``."""
    SORTIE.mkdir(parents=True, exist_ok=True)
    path = SORTIE / f"{nom}.parquet"
    df.to_parquet(path, index=False, compression="zstd", compression_level=19)
    pkg_path = SORTIE / "datapackage.json"
    pkg = json.loads(pkg_path.read_text(encoding="utf-8")) if pkg_path.exists() else {
        "name": "pommes-case-studies-meteo",
        "description": "Profils météo horaires des cas d'étude POMMES (facteurs de charge par unité, température "
                       "en °C), 8 760 heures. Lecteur : pommes_cases/meteo.py.",
        "resources": [],
    }
    entry = {"name": nom, "type": "meteo", "path": path.name, "sha256": sha256(path), "rows": len(df),
             "construit": dt.date.today().isoformat(), "script": "data/construire_meteo.py", **meta}
    pkg["resources"] = sorted([r for r in pkg["resources"] if r["name"] != nom] + [entry], key=lambda r: r["name"])
    pkg_path.write_text(json.dumps(pkg, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"{path} : {len(df)} lignes, {path.stat().st_size / 1e6:.2f} Mo")
    return path


# ------------------------------------------------------------------ PECD 2026 (TYNDP 2026) + PECD v4.2
ZONES = {"FR": "FR00", "DE": "DE00", "BE": "BE00", "ES": "ES00", "IT": "ITN1", "CH": "CH00", "GB": "UK00"}
TECHS = {"Solar PV Utility": "pv", "Solar PV Rooftop": "pv_toiture", "Wind Onshore": "eolien_terrestre",
         "Wind Offshore": "eolien_mer"}
COLONNES = list(TECHS.values())
# Tableau 36 de la méthodologie des scénarios TYNDP 2026 (p. 80) : les trois WS retenus et leurs poids.
POIDS = {
    2030: {"WS003": 0.63, "WS021": 0.07, "WS029": 0.30},
    2035: {"WS032": 0.24, "WS037": 0.43, "WS059": 0.33},
    2040: {"WS065": 0.20, "WS071": 0.40, "WS077": 0.40},
    2050: {"WS091": 0.23, "WS092": 0.57, "WS106": 0.20},
}
TOUS_WS = {("FR", 2030), ("FR", 2035), ("FR", 2040), ("DE", 2040), ("ES", 2040), ("IT", 2040)}
# (zone, année) où les 30 WS sont extraits : la France en 2030/2035/2040 (comme le nuage de prix d'etage1) et les
# trois autres pays du cas G (100 % EnR multi-pays) en 2040.
DEBUT = {2030: 1, 2035: 31, 2040: 61, 2050: 91}
MODELES = ("CMR5", "ECE3", "MEHR")
T_VAR = "population_weighted_temperature"


def ws_modele(ws: str, ty: int) -> tuple[str, int]:
    """(modèle climatique, année simulée) d'un WS : 10 WS par modèle, fenêtre de 10 ans commençant 5 ans avant."""
    k = int(ws.removeprefix("WS")) - DEBUT[ty]
    if not 0 <= k < 30:
        raise KeyError(f"{ws} hors de la fenêtre {ty}")
    return MODELES[k // 10], ty - 5 + k % 10


def t_pop(pecd42: Path, modele: str, an: int) -> pd.DataFrame | None:
    """Température pondérée population (°C) d'une année simulée, toutes zones, 8 760 h ; None si absente.

    Année bissextile : le 29 février est gardé et le 31 décembre coupé, comme le fait le TYNDP 2026 (le COP horaire
    des pompes à chaleur du TYNDP est une fonction exacte de cette température avec cette convention)."""
    f = pecd42 / modele / f"{T_VAR}_szon_{an}.zip"
    if not f.exists():
        return None
    with zipfile.ZipFile(f) as z:
        txt = z.read(z.namelist()[0]).decode()
    t = pd.read_csv(io.StringIO(txt[txt.index("\nDate,") + 1:]), parse_dates=["Date"])
    if t["Date"].iloc[0] != pd.Timestamp(an, 1, 1):
        raise ValueError(f"{f.name} commence le {t['Date'].iloc[0]}")
    return t.iloc[:N_HOURS].reset_index(drop=True)


def construire_pecd2026(args) -> None:
    sys.path.insert(0, str(args.tyndp2026_code))
    from tyndp2026.pecd import read_pecd   # lecteur du paquet tyndp2026 : contrôle en-têtes, calendrier, bornes

    voulu = {ty: {z: (None if (z, ty) in TOUS_WS else list(POIDS[ty])) for z in ZONES}
             for ty in POIDS}
    trames, sha_t = [], {}
    for ty, par_zone in voulu.items():
        for zone, ws in par_zone.items():
            node = ZONES[zone]
            cf = read_pecd(args.data, ty, nodes=[node], technologies=list(TECHS), ws=ws, missing="skip")
            cf = cf.assign(col=cf.technology.astype(str).map(TECHS), ws=cf.ws.astype(str))
            w = cf.pivot_table(index=["ws", "hour"], columns="col", values="cf", observed=True).reset_index()
            for c in COLONNES:
                if c not in w:
                    w[c] = np.nan        # zone sans ce profil dans le PECD : pas de profil inventé
            w["hour"] = w["hour"].astype(int) - 1          # 1..8760 -> 0..8759
            w["temperature"] = np.nan
            for wsl, idx in w.groupby("ws").groups.items():
                modele, an = ws_modele(wsl, ty)
                t = t_pop(args.pecd42, modele, an)
                if t is not None:
                    w.loc[idx, "temperature"] = t[node].to_numpy(float)[w.loc[idx, "hour"].to_numpy()]
                    sha_t[f"{modele}/{T_VAR}_szon_{an}.zip"] = None
            trames.append(w.assign(zone=zone, annee=ty).rename(columns={"ws": "meteo"}))
    df = pd.concat(trames, ignore_index=True)

    n = df.groupby(["zone", "annee", "meteo"]).hour.agg(["size", "min", "max"])
    if ((n["size"] != N_HOURS) | (n["min"] != 0) | (n["max"] != N_HOURS - 1)).any():
        raise ValueError("séries qui n'ont pas les heures 0..8759")
    for c in COLONNES:
        df[c] = df[c].round(3).astype("float32")
    df["temperature"] = df["temperature"].round(1).astype("float32")
    df["annee"] = df["annee"].astype("int16")
    df["hour"] = df["hour"].astype("int16")
    df = df[["zone", "annee", "meteo", "hour", *COLONNES, "temperature"]]
    df = df.sort_values(["zone", "annee", "meteo", "hour"]).reset_index(drop=True)

    for f in sha_t:
        sha_t[f] = sha256(args.pecd42 / f)
    manquants = (df.groupby(["zone", "annee"])[COLONNES + ["temperature"]]
                 .apply(lambda g: [c for c in g if g[c].isna().all()]))
    manquants = {f"{z} {a}": m for (z, a), m in manquants.items() if m}
    ecrire(df, "pecd2026", {
        "titre": "Facteurs de charge PECD 2026 (TYNDP 2026) et température pondérée population (PECD v4.2), "
                 "par zone et scénario météo",
        "colonnes": {"zone": "FR, DE, BE, ES, IT, CH, GB", "annee": "année cible du TYNDP 2026",
                     "meteo": "scénario météo WSnnn", "hour": "0..8759",
                     "pv": "PV au sol (Solar PV Utility), par unité", "pv_toiture": "PV en toiture, par unité",
                     "eolien_terrestre": "par unité", "eolien_mer": "par unité",
                     "temperature": "°C, pondérée par la population de la zone"},
        "source": "Facteurs de charge : ENTSO-E & ENTSOG, TYNDP 2026 Scenarios, version provisoire du 10/06/2026, "
                  "paquet PECD (model-input/national-trends/PECD). Température : Copernicus Climate Change Service, "
                  "Pan-European Climate Database v4.2 (sis-energy-pecd), projections SSP2-4.5 des modèles CMR5, "
                  "ECE3 et MEHR, population_weighted_temperature, maillage SZON.",
        "url": "https://2026.entsos-tyndp-scenarios.eu/ ; https://cds.climate.copernicus.eu/datasets/sis-energy-pecd",
        "licence": "CC-BY-4.0",
        "attribution": "« TYNDP 2026 Scenarios », ENTSO-E & ENTSOG (version provisoire, juin 2026), CC BY 4.0 ; "
                       "Copernicus Climate Change Service (C3S), Pan-European Climate Database v4.2, CC BY 4.0.",
        "version": "TYNDP 2026 draft 2026-06-10 ; PECD v4.2",
        "sha256_sources": sha_t,
        "zones_source": ZONES,
        "meteo_defaut": {str(ty): max(p, key=p.get) for ty, p in POIDS.items()},
        "poids_meteo": {str(ty): p for ty, p in POIDS.items()},
        "ws_modele": "WS = 30·k + 10·m + j + 1 : k année cible (2030, 2035, 2040, 2050), m modèle (CMR5, ECE3, "
                     "MEHR), j année simulée moins (année cible − 5). Exemple : WS037 = CMR5, 2036.",
        "heure_0": "1er janvier 00:00 du calendrier du PECD (8 760 h ; année bissextile : 29 février gardé, 31 décembre "
                   "coupé) ; même indexation horaire que le modèle de marché du TYNDP 2026, qui a produit les prix "
                   "tyndp2026 sur ces profils. Fuseau non indiqué par l'ENTSO-E (UTC pour le PECD v4.2).",
        "traitements": "FR : 30 WS en 2030, 2035, 2040, 3 WS pondérés en 2050 ; DE, ES, IT : 30 WS en 2040 (cas G), "
                       "3 WS pondérés sinon ; BE, CH, GB : 3 WS pondérés. Italie = "
                       "zone Nord (ITN1), toutes années ; GB = UK00. Facteurs de charge arrondis à 1e-3, "
                       "température à 0,1 °C. Profil absent du PECD = colonne vide (aucun profil de substitution).",
        "absents": manquants,
    })


# ------------------------------------------------------------------ ERA5 aux sites du cas J
# Sites, inclinaisons et orientations du notebook 2025 (H2_production_location) ; azimut pvlib : 180 = sud.
SITES = {
    "france": {"lat": 43.068888, "lon": 3.048706, "inclinaison": 36, "azimut": 180},
    "maroc": {"lat": 28.439714, "lon": -10.063477, "inclinaison": 29, "azimut": 180},
    "chili": {"lat": -23.714954, "lon": -67.532959, "inclinaison": 24, "azimut": 0},
    "australie": {"lat": -25.918526, "lon": 137.373047, "inclinaison": 30, "azimut": 0},
}
ANNEES = range(2015, 2025)
ERA5_VARS = ["surface_solar_radiation_downwards", "2m_temperature", "10m_u_component_of_wind",
             "10m_v_component_of_wind", "100m_u_component_of_wind", "100m_v_component_of_wind"]
PERTES_PV = 0.10           # pertes du système PV (câbles, onduleur, salissures), comme le notebook 2025
GAMMA_PV = -0.004          # coefficient de température du module (1/°C), PVWatts


def era5_telecharger() -> None:
    import cdsapi

    BRUT.mkdir(parents=True, exist_ok=True)
    c = cdsapi.Client()
    for nom, s in SITES.items():
        cible = BRUT / f"{nom}.zip"
        if cible.exists():
            continue
        c.retrieve("reanalysis-era5-single-levels-timeseries", {
            "variable": ERA5_VARS,
            "location": {"longitude": s["lon"], "latitude": s["lat"]},
            "date": [f"{ANNEES[0]}-01-01/{ANNEES[-1]}-12-31"],
            "data_format": "csv",
        }, str(cible))
        print(f"{cible} : {cible.stat().st_size / 1e6:.1f} Mo")


def era5_lire(nom: str) -> pd.DataFrame:
    """Séries ERA5 brutes d'un site : index UTC, colonnes ssrd (J/m² sur l'heure qui finit), t2m (K), u/v."""
    src = BRUT / f"{nom}.zip"
    with zipfile.ZipFile(src) as z:
        frames = [pd.read_csv(z.open(n)) for n in z.namelist() if n.endswith(".csv")]
    df = frames[0]
    for f in frames[1:]:
        df = df.merge(f, on=[c for c in ("valid_time", "latitude", "longitude") if c in f and c in df])
    df["valid_time"] = pd.to_datetime(df["valid_time"], utc=True)
    return df.set_index("valid_time").sort_index()


def courbe_puissance() -> tuple[np.ndarray, np.ndarray, dict]:
    c = pd.read_csv(SORTIE / "courbes_puissance.csv", comment="#")
    meta = {l.split(":", 1)[0].lstrip("# ").strip(): l.split(":", 1)[1].strip()
            for l in (SORTIE / "courbes_puissance.csv").read_text(encoding="utf-8").splitlines()
            if l.startswith("#") and ":" in l}
    return c["vent_m_s"].to_numpy(float), c["puissance_par_unite"].to_numpy(float), meta


def fc_pv(df: pd.DataFrame, s: dict) -> np.ndarray:
    import pvlib

    ghi = (df["ssrd"] / 3600.0).clip(lower=0)                  # J/m² sur l'heure -> W/m² moyen de l'heure
    t = df.index - pd.Timedelta(minutes=30)                    # milieu de l'heure de cumul
    pos = pvlib.solarposition.get_solarposition(t, s["lat"], s["lon"])
    dni_extra = pvlib.irradiance.get_extra_radiation(t)
    erbs = pvlib.irradiance.erbs(ghi.to_numpy(), pos["zenith"].to_numpy(), t)
    poa = pvlib.irradiance.get_total_irradiance(
        s["inclinaison"], s["azimut"], pos["apparent_zenith"].to_numpy(), pos["azimuth"].to_numpy(),
        dni=np.asarray(erbs["dni"]), ghi=ghi.to_numpy(), dhi=np.asarray(erbs["dhi"]),
        dni_extra=np.asarray(dni_extra), model="haydavies")["poa_global"]
    poa = np.nan_to_num(np.asarray(poa, float)).clip(min=0)
    vent10 = np.hypot(df["u10"], df["v10"]).to_numpy()
    t_cell = pvlib.temperature.faiman(poa, df["t2m"].to_numpy() - 273.15, vent10)
    p = pvlib.pvsystem.pvwatts_dc(poa, t_cell, pdc0=1.0, gamma_pdc=GAMMA_PV)
    return np.clip(np.asarray(p) * (1 - PERTES_PV), 0, 1)


def fc_eolien(df: pd.DataFrame, vent: np.ndarray, puissance: np.ndarray) -> np.ndarray:
    v100 = np.hypot(df["u100"], df["v100"]).to_numpy()
    return np.interp(v100, vent, puissance, left=0.0, right=0.0)   # au-delà de la vitesse de coupure : 0


def construire_sites(args) -> None:
    if args.telecharger:
        era5_telecharger()
    vent, puissance, meta_courbe = courbe_puissance()
    trames, sha_b, points = [], {}, {}
    for nom, s in SITES.items():
        df = era5_lire(nom)
        sha_b[f"{nom}.zip"] = sha256(BRUT / f"{nom}.zip")
        points[nom] = {"lat": float(df["latitude"].iloc[0]), "lon": float(df["longitude"].iloc[0])}
        df = df[~((df.index.month == 2) & (df.index.day == 29))]   # 8 760 h par an, comme les autres profils
        out = pd.DataFrame({
            "site": nom, "annee": df.index.year.astype("int16"),
            "ghi": (df["ssrd"] / 3600.0).clip(lower=0).round(0),
            "t2m": (df["t2m"] - 273.15).round(1),
            "vent_100m": np.hypot(df["u100"], df["v100"]).round(2),
            "fc_pv": fc_pv(df, s).round(3),
            "fc_eolien": fc_eolien(df, vent, puissance).round(3),
        })
        out["hour"] = out.groupby("annee").cumcount().astype("int16")
        trames.append(out.reset_index(drop=True))
    df = pd.concat(trames, ignore_index=True)
    n = df.groupby(["site", "annee"]).size()
    if (n != N_HOURS).any():
        raise ValueError(f"années incomplètes :\n{n[n != N_HOURS]}")
    for c in ("ghi", "t2m", "vent_100m", "fc_pv", "fc_eolien"):
        df[c] = df[c].astype("float32")
    df = df[["site", "annee", "hour", "ghi", "t2m", "vent_100m", "fc_pv", "fc_eolien"]]
    ecrire(df, "sites_era5", {
        "titre": "ERA5 horaire aux quatre sites du cas J et facteurs de charge PV et éolien, 2015-2024",
        "colonnes": {"site": ", ".join(SITES), "annee": "année calendaire", "hour": "0..8759 (valid_time UTC, sans 29 février)",
                     "ghi": "rayonnement global horizontal, W/m² moyen de l'heure qui finit",
                     "t2m": "température à 2 m, °C", "vent_100m": "vitesse du vent à 100 m, m/s",
                     "fc_pv": "facteur de charge PV, par unité de puissance crête",
                     "fc_eolien": "facteur de charge éolien, par unité de puissance nominale"},
        "sites": SITES,
        "source": "Copernicus Climate Change Service, ERA5 hourly time-series data on single levels "
                  "(reanalysis-era5-single-levels-timeseries), point le plus proche de chaque site.",
        "url": "https://cds.climate.copernicus.eu/datasets/reanalysis-era5-single-levels-timeseries",
        "licence": "CC-BY-4.0",
        "attribution": "Contains modified Copernicus Climate Change Service information 2026 ; Hersbach et al. "
                       "(2020), The ERA5 global reanalysis, QJRMS 146:1999-2049.",
        "sha256_sources": sha_b,
        "meteo_defaut": "2015",
        "conversion": {
            "pv": f"pvlib : position du soleil au milieu de l'heure, Erbs (GHI -> DNI, DHI), Hay-Davies (plan "
                  f"incliné), température de cellule Faiman (T2m, vent à 10 m), PVWatts γ = {GAMMA_PV}/°C, "
                  f"pertes {PERTES_PV:.0%}, écrêté à 1.",
            "eolien": f"courbe de puissance de courbes_puissance.csv appliquée au vent à 100 m, sans lissage, sans "
                      f"correction de densité de l'air ni pertes de sillage ; {meta_courbe.get('turbine', '')}",
        },
        "heure_0": "valid_time du 1er janvier 00:00 UTC ; le rayonnement d'une heure est cumulé sur l'heure qui finit "
                   "à son valid_time (heure 0 : 31 décembre 23:00 -> 1er janvier 00:00) ; 29 février retiré",
        "points_era5": points,
    })


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="jeu", required=True)
    p = sub.add_parser("pecd2026")
    p.add_argument("--data", type=Path, default=DATA / "Data_TYNDP2026" / "input",
                   help="racine du paquet TYNDP 2026 décompressé (contient input/model-input/)")
    p.add_argument("--pecd42", type=Path, default=DATA / "Meteo" / "PECD_v42" / "input",
                   help="dossier des zip du PECD v4.2 (<CMR5|ECE3|MEHR>/population_weighted_temperature_szon_<an>.zip)")
    p.add_argument("--tyndp2026-code", type=Path, default=DATA / "Data_TYNDP2026" / "TYNDP2026_Code",
                   help="clone du paquet tyndp2026")
    p.set_defaults(f=construire_pecd2026)
    s = sub.add_parser("sites")
    s.add_argument("--telecharger", action="store_true", help="interroger la CDS (~/.cdsapirc) avant de construire")
    s.set_defaults(f=construire_sites)
    a = ap.parse_args()
    a.f(a)


if __name__ == "__main__":
    main()
