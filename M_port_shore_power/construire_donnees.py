"""Cas M — gèle le profil horaire du PV aux deux ports (PVGIS, JRC) dans ``donnees/pv_pvgis.csv``.

    python M_port_shore_power/construire_donnees.py      # une seule fois ; le modèle lit ensuite le fichier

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
    src = {"pv_pvgis.csv": {
        "sha256": hashlib.sha256(out.read_bytes()).hexdigest(), "construit": date.today().isoformat(),
        "source": f"PVGIS 5.3, JRC (Commission européenne), PVGIS-SARAH3 + ERA5, année {ANNEE}, 1 kWc c-Si au sol, "
                  "angles optimaux, 14 % de pertes", "url": URL.split("?")[0],
        "licence": "réutilisation libre avec mention de la source (décision 2011/833/UE) : « PVGIS © European Union »",
        "ports": entrees}}
    (DOSSIER / "sources.json").write_text(json.dumps(src, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(out, {k: v["facteur_de_charge"] for k, v in entrees.items()})


if __name__ == "__main__":
    main()
