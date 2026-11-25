"""Cas M — gèle les données du cas dans ``donnees/`` : le profil horaire du PV aux deux ports (PVGIS, JRC) et les
escales d'Ålesund publiées par le projet ORION (Zenodo).

    python M_port_shore_power/construire_donnees.py            # PV : une seule fois ; le modèle lit ensuite le fichier
    python M_port_shore_power/construire_donnees.py escales    # escales d'Ålesund : télécharge et contrôle le jeu Zenodo
    python M_port_shore_power/construire_donnees.py conso <fixed_2024.csv>   # conso propre d'Ålesund, reçue du projet ORION

PVGIS 5.3 (Commission européenne, JRC), base de rayonnement PVGIS-SARAH3 et météo ERA5, année 2023 (sans 29 février) :
1 kWc de silicium cristallin posé au sol, inclinaison et azimut optimaux, 14 % de pertes du système (valeur par
défaut de PVGIS). Les heures de PVGIS sont en UTC : on les ramène à l'heure locale d'hiver de chaque port (UTC-1 à
Mindelo, UTC+1 à Ålesund) en décalant l'année circulairement. Réutilisation libre avec mention de la source
(décision 2011/833/UE). Le modèle vérifie l'empreinte SHA-256 inscrite dans ``donnees/sources.json``.
"""

from __future__ import annotations

import hashlib
import json
import ssl
import urllib.request
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd

ICI = Path(__file__).resolve().parent
DOSSIER = ICI / "donnees"
ANNEE = 2023
PORTS = {"mindelo": (16.885, -24.990, -1), "alesund": (62.473, 6.150, 1)}  # lat, lon, décalage UTC (heures)
URL = ("https://re.jrc.ec.europa.eu/api/v5_3/seriescalc?lat={lat}&lon={lon}&pvcalculation=1&peakpower=1&loss=14"
       "&optimalangles=1&startyear={a}&endyear={a}&outputformat=json")


def pvgis(lat: float, lon: float) -> tuple[np.ndarray, dict]:
    try:  # Python de python.org sous macOS : pas de certificats racines sans certifi
        import certifi
        ctx = ssl.create_default_context(cafile=certifi.where())
    except ImportError:
        ctx = None
    with urllib.request.urlopen(URL.format(lat=lat, lon=lon, a=ANNEE), timeout=120, context=ctx) as r:
        d = json.load(r)
    p = np.array([h["P"] for h in d["outputs"]["hourly"]], dtype=float) / 1000.0  # W pour 1 kWc → fraction
    if len(p) != 8760:
        raise ValueError(f"PVGIS : {len(p)} heures au lieu de 8 760")
    return p, d["inputs"]


# Escales de croisière d'Ålesund, 2030-2050 (scénario « stagnation ») : jeu publié sous CC BY 4.0 par le projet ORION.
# Les fichiers sont gardés tels que publiés (contrôle MD5 de Zenodo) ; ce que le cas en fait (heure d'hiver, 365 jours,
# postes, années retenues) est dit dans escales.py et hypotheses.yaml, comme la licence le demande.
ZENODO = "https://zenodo.org/api/records/24473920"
ESCALES = DOSSIER / "alesund_zenodo"
CSV_ESCALES = "alesund_calls_stagnation_2030_2050.csv"


def _ouvrir(url: str):
    try:
        import certifi
        ctx = ssl.create_default_context(cafile=certifi.where())
    except ImportError:
        ctx = None
    return urllib.request.urlopen(url, timeout=120, context=ctx)


def escales_alesund() -> None:
    ESCALES.mkdir(parents=True, exist_ok=True)
    with _ouvrir(ZENODO) as r:
        rec = json.load(r)
    for f in rec["files"]:
        with _ouvrir(f["links"]["self"]) as r:
            contenu = r.read()
        algo, attendu = f["checksum"].split(":")
        if hashlib.new(algo, contenu).hexdigest() != attendu:
            raise ValueError(f"{f['key']} : somme {algo} différente de celle de Zenodo")
        (ESCALES / f["key"]).write_bytes(contenu)
    src = json.loads((DOSSIER / "sources.json").read_text(encoding="utf-8"))
    out = ESCALES / CSV_ESCALES
    src[f"alesund_zenodo/{CSV_ESCALES}"] = {
        "sha256": hashlib.sha256(out.read_bytes()).hexdigest(), "construit": date.today().isoformat(),
        "source": f"Southon, E. (2026). Synthetic cruise-ship call scenario for the port of Ålesund (Norway), 2030–2050 "
                  f"(Version {rec['metadata'].get('version') or '1.0'}) [Data set]. Zenodo. https://doi.org/{rec['doi']}",
        "url": f"https://doi.org/{rec['doi']}", "licence": "CC BY 4.0 (https://creativecommons.org/licenses/by/4.0/)",
        "financement": "projet ORION, Horizon Europe, convention de subvention n° 101158432",
        "modifications": "aucune dans ce dossier ; le cas ramène les heures à l'heure d'hiver (UTC+1), retire le 29 février, "
                         "range les escales aux postes et ne garde que cinq années (escales.py, depuis_zenodo)"}
    (DOSSIER / "sources.json").write_text(json.dumps(src, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(out, len(out.read_text(encoding="utf-8").splitlines()) - 1, "escales")


# Consommation propre du port d'Ålesund (hors navires), profil horaire 2024 : fichier transmis par le porteur du cas le
# 25/11/2026 (projet ORION, données publiques, réutilisables librement), gardé tel que reçu. Le modèle n'en lit que la
# colonne residual_load_kWh (kWh/h, soit des kW) ; ce qu'il en fait est dit dans model.conso_port.
CONSO = DOSSIER / "alesund_orion" / "fixed_2024.csv"


def conso_alesund(chemin: str) -> None:
    CONSO.parent.mkdir(parents=True, exist_ok=True)
    CONSO.write_bytes(Path(chemin).read_bytes())
    src = json.loads((DOSSIER / "sources.json").read_text(encoding="utf-8"))
    src["alesund_orion/fixed_2024.csv"] = {
        "sha256": hashlib.sha256(CONSO.read_bytes()).hexdigest(), "construit": date.today().isoformat(),
        "source": "projet ORION (Horizon Europe, convention n° 101158432), fichier transmis par le porteur du cas le "
                  "25/11/2026 : consommation propre du port d'Ålesund en 2024 (projet de développement du quartier "
                  "portuaire porté par la ville), colonne residual_load_kWh ; le fichier porte aussi le prix spot, le "
                  "facteur de charge PV et l'intensité carbone 2024 du projet, que le cas n'utilise pas",
        "licence": "données publiques, réutilisation et partage libres (porteur du cas, 25/11/2026)",
        "modifications": "aucune dans ce dossier ; le cas retire le 29 février, passe en MW et décale le profil de "
                         "quelques jours chaque année pour garder les jours de la semaine (model.conso_port)"}
    (DOSSIER / "sources.json").write_text(json.dumps(src, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(CONSO, len(CONSO.read_text(encoding="utf-8").splitlines()) - 1, "heures")


def main() -> None:
    DOSSIER.mkdir(exist_ok=True)
    cols, entrees = {}, {}
    for port, (lat, lon, utc) in PORTS.items():
        p, inputs = pvgis(lat, lon)
        cols[port] = np.round(np.roll(p, utc), 4)
        entrees[port] = {"lat": lat, "lon": lon, "decalage_utc_h": utc,
                         "pente_deg": inputs["mounting_system"]["fixed"]["slope"]["value"],
                         "azimut_deg": inputs["mounting_system"]["fixed"]["azimuth"]["value"],
                         "facteur_de_charge": round(float(p.mean()), 4)}
    out = DOSSIER / "pv_pvgis.csv"
    pd.DataFrame({"hour": np.arange(8760), **cols}).to_csv(out, index=False)
    src = json.loads((DOSSIER / "sources.json").read_text(encoding="utf-8")) if (DOSSIER / "sources.json").exists() else {}
    src["pv_pvgis.csv"] = {
        "sha256": hashlib.sha256(out.read_bytes()).hexdigest(), "construit": date.today().isoformat(),
        "source": f"PVGIS 5.3, JRC (Commission européenne), PVGIS-SARAH3 + ERA5, année {ANNEE}, 1 kWc c-Si au sol, "
                  "angles optimaux, 14 % de pertes", "url": URL.split("?")[0],
        "licence": "réutilisation libre avec mention de la source (décision 2011/833/UE) : « PVGIS © European Union »",
        "ports": entrees}
    (DOSSIER / "sources.json").write_text(json.dumps(src, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(out, {k: v["facteur_de_charge"] for k, v in entrees.items()})


if __name__ == "__main__":
    import sys
    if sys.argv[1:] == ["escales"]:
        escales_alesund()
    elif sys.argv[1:2] == ["conso"]:
        conso_alesund(sys.argv[2])
    else:
        main()
