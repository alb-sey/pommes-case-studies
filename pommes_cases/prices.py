"""Prix horaires de l'électricité pour les cas d'étude, avec contrôle d'intégrité.

Chaque jeu de prix est un parquet long ``jeu, scenario, zone, annee, meteo, hour, price``
(€/MWh, 8 760 heures ; l'heure 0 est la première de l'année, au fuseau que donne ``heure_0`` dans
l'entrée du jeu), inscrit dans un ``datapackage.json``
qui donne sa source, sa licence et son empreinte SHA-256. Le lecteur refuse un fichier dont
l'empreinte ne correspond pas.

    from pommes_cases.prices import load_prices, net_import_prices
    p = load_prices("tyndp2024", "NT", "FR", 2030)
    NetImport(name="reseau", resource="electricity", **net_import_prices(p))

Deux dossiers sont lus : ``data/prix/`` (publié avec le dépôt ; le Parquet du jeu ``papier_tyndp`` y est téléchargé au premier appel) et ``data/prix_locaux/`` (non
versionné : jeux qu'on ne peut pas redistribuer, comme les prix day-ahead observés). Les jeux se construisent avec
``data/construire_prix.py``.
"""

from __future__ import annotations

from pathlib import Path

import pandas as pd
import polars as pl

from ._donnees import IntegrityError, Resource, read_checked, resources

REPO = Path(__file__).resolve().parent.parent
PRICE_DIRS = (REPO / "data" / "prix", REPO / "data" / "prix_locaux")
COLUMNS = ["jeu", "scenario", "zone", "annee", "meteo", "hour", "price"]
N_HOURS = 8760

# Série « centrale » française de chaque jeu publié, par année : (scénario, année météo ; None = celle par défaut
# du jeu). Elle sert de point de référence aux cas ; un autre jeu donne la sienne dans son datapackage (« central »).
CENTRAL = {
    "tyndp2024": {2030: ("NT", "CY2009"), 2035: ("DE", "CY2009"), 2040: ("NT", "CY2009"), 2050: ("DE", "CY2009")},
    "tyndp2026": ("NT+", None),
    "etage1_tyndp2026": ("nuage_gtyndp-d1000", None),
    "fos_sur_mer": ("reference", None),
}


class PriceIntegrityError(IntegrityError):
    """Le fichier de prix ne correspond pas à l'empreinte SHA-256 de son datapackage."""


class PriceSet(Resource):
    """Un jeu de prix : son fichier et les métadonnées de son entrée du datapackage."""


def price_sets() -> dict[str, PriceSet]:
    """Les jeux présents sur cette machine, par nom (``jeu``)."""
    return resources(PRICE_DIRS, "prix", PriceSet)


def catalogue() -> pd.DataFrame:
    """Une ligne par (jeu, scénario) : les ``scenarios.csv`` des dossiers présents."""
    frames = [pd.read_csv(d / "scenarios.csv") for d in PRICE_DIRS if (d / "scenarios.csv").exists()]
    return pd.concat(frames, ignore_index=True)


def read_set(jeu: str) -> pd.DataFrame:
    """Tout le jeu ``jeu``, en DataFrame pandas long, après contrôle de l'empreinte."""
    sets = price_sets()
    if jeu not in sets:
        raise KeyError(f"jeu de prix inconnu {jeu!r} ; présents ici : {sorted(sets)}")
    return read_checked(sets[jeu], PriceIntegrityError)


def load_prices(
    jeu: str,
    scenario: str,
    zone: str,
    annee: int,
    meteo: str | None = None,
    *,
    year_op: int | None = None,
) -> pl.DataFrame:
    """Prix horaire d'une zone, prêt pour ``NetImport``.

    Renvoie un DataFrame polars ``hour, year_op, import_price, export_price`` (€/MWh,
    8 760 lignes, prix d'export = prix d'import). ``meteo=None`` prend l'année météo par
    défaut du jeu (``meteo_defaut`` dans son entrée du datapackage : celle de plus grand poids
    pour les jeux TYNDP 2026), ou la seule disponible.
    ``year_op`` renomme l'année d'exploitation (par défaut ``annee``), par exemple pour
    faire tourner un modèle 2050 sur les prix 2040.
    """
    df = read_set(jeu)
    sel = df[(df.scenario == scenario) & (df.zone == zone) & (df.annee == annee)]
    if sel.empty:
        avail = df[["scenario", "zone", "annee"]].drop_duplicates()
        raise KeyError(
            f"{jeu} : pas de prix pour scenario={scenario!r}, zone={zone!r}, annee={annee}. "
            f"Scénarios : {sorted(avail.scenario.unique())} ; zones : {sorted(avail.zone.unique())} ; "
            f"années : {sorted(int(a) for a in avail.annee.unique())}"
        )
    meteos = sorted(sel.meteo.unique())
    if meteo is None:
        default = price_sets()[jeu].default_meteo(annee)
        meteo = default if default in meteos else (meteos[0] if len(meteos) == 1 else None)
        if meteo is None:
            raise ValueError(f"{jeu} : plusieurs années météo {meteos}, en choisir une avec meteo=")
    sel = sel[sel.meteo == meteo].sort_values("hour")
    if sel.empty:
        raise KeyError(f"{jeu} : année météo {meteo!r} absente, choisir parmi {meteos}")
    if len(sel) != N_HOURS or (sel.hour.to_numpy() != range(N_HOURS)).any():
        raise ValueError(f"{jeu} : {len(sel)} heures au lieu de {N_HOURS} pour cette série")
    price = sel.price.to_numpy(dtype="float64")
    return pl.DataFrame(
        {
            "hour": pl.Series(range(N_HOURS), dtype=pl.Int64),
            "year_op": pl.Series([year_op or annee] * N_HOURS, dtype=pl.Int64),
            "import_price": price,
            "export_price": price,
        }
    )


def net_import_prices(prices: pl.DataFrame) -> dict[str, pl.DataFrame]:
    """Sépare la sortie de :func:`load_prices` en les deux arguments de ``NetImport``.

    ``NetImport(name=..., resource="electricity", **net_import_prices(p))``. Pour un écart
    entre achat et vente (tarif de réseau, taxes), modifier les colonnes de ``p`` avant.
    Un prix d'export supérieur au prix d'import rend le modèle non borné (acheter pour revendre).
    """
    return {
        "import_price": prices.select("hour", "year_op", "import_price"),
        "export_price": prices.select("hour", "year_op", "export_price"),
    }
