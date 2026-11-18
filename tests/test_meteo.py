"""Contrôles du lecteur de profils météo : format, bornes, refus d'un fichier modifié, cohérence avec les prix.

    python tests/test_meteo.py          # ou : pytest tests/
"""

from __future__ import annotations

import shutil
import sys
import tempfile
import warnings
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from pommes_cases import meteo  # noqa: E402
from pommes_cases.meteo import (MeteoIntegrityError, availability, load_meteo, load_site,  # noqa: E402
                                meteo_des_prix, meteos, read_meteo, ws_poids)
from pommes_cases.prices import price_sets  # noqa: E402

ZONES = ["FR", "DE", "BE", "ES", "IT", "CH", "GB"]
ANNEES = [2030, 2035, 2040, 2050]


def test_format_et_bornes():
    d = read_meteo("pecd2026")
    n = d.groupby(["zone", "annee", "meteo"]).hour.agg(["size", "min", "max"])
    assert (n["size"] == 8760).all() and (n["min"] == 0).all() and (n["max"] == 8759).all()
    for c in ["pv", "pv_toiture", "eolien_terrestre", "eolien_mer"]:
        v = d[c].dropna()
        assert v.between(0, 1).all(), c
    t = d.temperature.dropna()
    assert t.between(-40, 50).all()
    m = load_meteo("FR", 2035)
    assert m.columns == ["hour", "year_op", "pv", "pv_toiture", "eolien_terrestre", "eolien_mer", "temperature"]
    assert m.height == 8760 and m["hour"].to_list() == list(range(8760))
    assert load_meteo("FR", 2035, year_op=2050)["year_op"].unique().to_list() == [2050]


def test_couverture():
    """France : 30 WS de 2030 à 2040, 3 en 2050 ; DE, ES, IT : 30 WS en 2040 (cas G), 3 WS pondérés sinon ;
    BE, CH, GB : les 3 WS pondérés de chaque année."""
    tous_ws = {("FR", 2030), ("FR", 2035), ("FR", 2040), ("DE", 2040), ("ES", 2040), ("IT", 2040)}
    for annee in ANNEES:
        poids = ws_poids(annee)
        assert np.isclose(sum(poids.values()), 1.0)
        for zone in ZONES:
            ws = meteos(zone, annee)
            if (zone, annee) in tous_ws:
                assert len(ws) == 30 and set(poids) <= set(ws), (zone, annee, len(ws))
            else:
                assert ws == sorted(poids), (zone, annee, ws)
    assert load_meteo("FR", 2050)["temperature"].null_count() == 8760          # pas de température en 2050
    assert load_meteo("BE", 2030)["pv"].null_count() == 8760                   # pas de PV au sol en Belgique
    assert load_meteo("FR", 2030)["temperature"].null_count() == 0


def test_meme_meteo_que_les_prix():
    """Le scénario par défaut des profils est celui des prix TYNDP 2026 et etage1, année par année."""
    ps = price_sets()
    for annee in ANNEES:
        defaut = meteo.meteo_sets()["pecd2026"].default_meteo(annee)
        assert defaut == max(ws_poids(annee), key=ws_poids(annee).get)
        assert defaut == ps["tyndp2026"].default_meteo(annee)
        if annee != 2050:
            assert defaut == ps["etage1_tyndp2026"].default_meteo(annee)
        assert meteo_des_prix("tyndp2026", annee) == defaut
    assert meteo_des_prix("etage1_tyndp2026", 2035, "WS045") == "WS045"
    with warnings.catch_warnings(record=True) as w:
        warnings.simplefilter("always")
        meteo_des_prix("tyndp2024", 2030)
    assert any(meteo.AVERTISSEMENT in str(x.message) for x in w)


def test_valeurs_de_reference():
    """Moyennes relevées sur les CSV de l'ENTSO-E et les zip du PECD v4.2 à la construction (11/11/2026)."""
    fr37 = load_meteo("FR", 2035, "WS037")
    assert abs(fr37["eolien_terrestre"].mean() - 0.3162) < 1e-3
    assert abs(load_meteo("FR", 2030, "WS003")["pv"].mean() - 0.138) < 1e-3
    assert abs(fr37["temperature"].mean() - 12.5) < 0.1


def test_refuse_fichier_modifie():
    with tempfile.TemporaryDirectory() as tmp:
        dossier = Path(tmp) / "meteo"
        shutil.copytree(meteo.METEO_DIRS[0], dossier)
        f = dossier / "pecd2026.parquet"
        octets = bytearray(f.read_bytes())
        octets[len(octets) // 2] ^= 0xFF  # un seul octet changé
        f.write_bytes(bytes(octets))
        anciens = meteo.METEO_DIRS
        meteo.METEO_DIRS = (dossier,)
        try:
            load_meteo("FR", 2030)
        except MeteoIntegrityError as e:
            print("refusé comme attendu :", e)
        else:
            raise AssertionError("un fichier modifié a été accepté")
        finally:
            meteo.METEO_DIRS = anciens


def test_sites():
    d = read_meteo("sites_era5")
    assert sorted(d.site.unique()) == ["australie", "chili", "france", "maroc"]
    assert sorted(d.annee.unique()) == list(range(2015, 2025))
    assert (d.groupby(["site", "annee"]).size() == 8760).all()
    assert d.fc_pv.between(0, 1).all() and d.fc_eolien.between(0, 1).all()
    moy = d.groupby("site")[["fc_pv", "fc_eolien"]].mean()
    assert moy.fc_pv.between(0.12, 0.35).all(), moy        # PV fixe incliné : 0,30 dans l'Atacama, à 4 000 m
    assert moy.fc_eolien.between(0.10, 0.60).all(), moy
    assert moy.fc_pv["chili"] > moy.fc_pv["france"]          # le désert d'Atacama devant l'Aude
    s = load_site("maroc")
    assert s.height == 8760 and s["year_op"].unique().to_list() == [2015]
    a = availability(s, "fc_pv")
    assert a.columns == ["hour", "year_op", "availability"]


if __name__ == "__main__":
    for t in (test_format_et_bornes, test_couverture, test_meme_meteo_que_les_prix, test_valeurs_de_reference,
              test_refuse_fichier_modifie, test_sites):
        t()
        print(f"{t.__name__} : ok")
