"""Profils météo horaires des cas d'étude (facteurs de charge, température), avec contrôle d'intégrité.

Deux jeux gelés dans ``data/meteo/`` (sources, licences et traitements : ``data/meteo/README.md``) :

- ``pecd2026`` : par zone (FR, DE, BE, ES, IT, CH, GB) et par scénario météo du TYNDP 2026 (WS), les facteurs de
  charge PV au sol, PV en toiture, éolien terrestre et éolien en mer, et la température pondérée par la population.
  Ce sont les années météo des prix ``tyndp2026`` et ``etage1_tyndp2026`` : un cas qui lit ses prix et ses profils
  avec le même ``meteo`` (par défaut, celui de plus grand poids) reste cohérent.
- ``sites_era5`` : ERA5 et facteurs de charge PV et éolien aux quatre sites du cas J, 2015-2024.

    from pommes_cases.meteo import load_meteo, availability
    m = load_meteo("FR", 2035)                         # WS037, comme load_prices("tyndp2026", "NT+", "FR", 2035)
    availability(m, "eolien_terrestre")                # hour, year_op, availability : pour pommes_craft

Le lecteur refuse un fichier dont la SHA-256 diffère de ``data/meteo/datapackage.json``. Les jeux se construisent
avec ``data/construire_meteo.py`` ; rien n'est téléchargé à l'exécution.
"""

from __future__ import annotations

import warnings
from pathlib import Path

import pandas as pd
import polars as pl

from ._donnees import IntegrityError, Resource, read_checked, resources

REPO = Path(__file__).resolve().parent.parent
METEO_DIRS = (REPO / "data" / "meteo", REPO / "data" / "meteo_locaux")
N_HOURS = 8760
PROFILS = ["pv", "pv_toiture", "eolien_terrestre", "eolien_mer", "temperature"]
PROFILS_SITE = ["ghi", "t2m", "vent_100m", "fc_pv", "fc_eolien"]
# Jeux de prix calculés sur les scénarios météo du PECD 2026 : leur ``meteo`` se lit tel quel dans pecd2026.
PRIX_PECD2026 = {"tyndp2026", "etage1_tyndp2026"}
AVERTISSEMENT = "météo des prix ≠ météo des facteurs de charge"


class MeteoIntegrityError(IntegrityError):
    """Le fichier de profils météo ne correspond pas à l'empreinte SHA-256 de son datapackage."""


def meteo_sets() -> dict[str, Resource]:
    """Les jeux de profils météo présents sur cette machine, par nom."""
    return resources(METEO_DIRS, "meteo")


def read_meteo(jeu: str) -> pd.DataFrame:
    """Tout le jeu ``jeu``, en DataFrame pandas, après contrôle de l'empreinte."""
    sets = meteo_sets()
    if jeu not in sets:
        raise KeyError(f"jeu météo inconnu {jeu!r} ; présents ici : {sorted(sets)}")
    return read_checked(sets[jeu], MeteoIntegrityError)


def ws_poids(annee: int, jeu: str = "pecd2026") -> dict[str, float]:
    """Les scénarios météo retenus par le TYNDP 2026 pour l'année cible ``annee`` et leurs poids (somme 1)."""
    p = meteo_sets()[jeu].meta["poids_meteo"]
    if str(annee) not in p:
        raise KeyError(f"{jeu} : pas de poids pour {annee} ; années : {sorted(p)}")
    return dict(p[str(annee)])


def meteos(zone: str, annee: int, jeu: str = "pecd2026") -> list[str]:
    """Les scénarios météo disponibles pour ``zone`` et ``annee`` (30 pour la France de 2030 à 2040, 3 sinon)."""
    d = read_meteo(jeu)
    return sorted(d.loc[(d.zone == zone) & (d.annee == annee), "meteo"].unique())


def load_meteo(
    zone: str,
    annee: int,
    meteo: str | None = None,
    *,
    year_op: int | None = None,
    jeu: str = "pecd2026",
) -> pl.DataFrame:
    """Profils horaires d'une zone pour une année cible et un scénario météo.

    Renvoie un DataFrame polars ``hour, year_op, pv, pv_toiture, eolien_terrestre, eolien_mer, temperature``
    (facteurs de charge par unité, température en °C, 8 760 lignes). Une colonne vide (null) est un profil que le
    PECD ne donne pas pour cette zone (PV au sol en Belgique, éolien en mer en Suisse, température en 2050…).
    ``meteo=None`` prend le scénario par défaut, le même que :func:`pommes_cases.prices.load_prices` pour les jeux
    TYNDP 2026. ``year_op`` renomme l'année d'exploitation (par défaut ``annee``).
    """
    d = read_meteo(jeu)
    sel = d[(d.zone == zone) & (d.annee == annee)]
    if sel.empty:
        raise KeyError(f"{jeu} : rien pour zone={zone!r}, annee={annee} ; zones : {sorted(d.zone.unique())}, "
                       f"années : {sorted(int(a) for a in d.annee.unique())}")
    if meteo is None:
        meteo = meteo_sets()[jeu].default_meteo(annee)
    sel = sel[sel.meteo == meteo].sort_values("hour")
    if sel.empty:
        raise KeyError(f"{jeu} : scénario météo {meteo!r} absent pour {zone} {annee} ; "
                       f"disponibles : {meteos(zone, annee, jeu)}")
    if len(sel) != N_HOURS or (sel.hour.to_numpy() != range(N_HOURS)).any():
        raise ValueError(f"{jeu} : {len(sel)} heures au lieu de {N_HOURS}")
    return pl.DataFrame(
        {
            "hour": pl.Series(range(N_HOURS), dtype=pl.Int64),
            "year_op": pl.Series([year_op or annee] * N_HOURS, dtype=pl.Int64),
            **{c: pl.Series(sel[c].to_numpy(dtype="float64"), nan_to_null=True) for c in PROFILS},
        }
    )


def meteo_des_prix(jeu_prix: str, annee: int, meteo: str | None = None) -> str | None:
    """Le scénario météo de ``pecd2026`` qui va avec les prix ``jeu_prix`` d'``annee``.

    Pour ``tyndp2026`` et ``etage1_tyndp2026``, c'est ``meteo`` (ou le défaut des prix, qui est aussi celui des
    profils). Pour les autres jeux (``tyndp2024`` : années historiques 1995, 2008, 2009 ; ``fos_sur_mer`` : année
    inconnue), aucun profil n'a la même météo : la fonction avertit (« météo des prix ≠ météo des facteurs de
    charge ») et renvoie le scénario par défaut de ``pecd2026``, que le cas doit alors signaler sur sa page.
    """
    from .prices import price_sets

    if jeu_prix in PRIX_PECD2026:
        return meteo or price_sets()[jeu_prix].default_meteo(annee)
    defaut = meteo_sets()["pecd2026"].default_meteo(annee)
    warnings.warn(f"{jeu_prix} : {AVERTISSEMENT} (profils pecd2026 {defaut})", UserWarning, stacklevel=2)
    return defaut


def load_site(site: str, annee: int | None = None, *, year_op: int | None = None,
              jeu: str = "sites_era5") -> pl.DataFrame:
    """ERA5 et facteurs de charge d'un site du cas J pour une année (2015 par défaut).

    Renvoie un DataFrame polars ``hour, year_op, ghi, t2m, vent_100m, fc_pv, fc_eolien`` (W/m², °C, m/s, par
    unité ; 8 760 lignes, heures UTC sans le 29 février). ``year_op`` renomme l'année d'exploitation du modèle
    (par défaut l'année météo).
    """
    d = read_meteo(jeu)
    if annee is None:
        annee = int(meteo_sets()[jeu].default_meteo(0))
    sel = d[(d.site == site) & (d.annee == annee)].sort_values("hour")
    if sel.empty:
        raise KeyError(f"{jeu} : rien pour site={site!r}, annee={annee} ; sites : {sorted(d.site.unique())}, "
                       f"années : {sorted(int(a) for a in d.annee.unique())}")
    if len(sel) != N_HOURS:
        raise ValueError(f"{jeu} : {len(sel)} heures au lieu de {N_HOURS}")
    return pl.DataFrame(
        {
            "hour": pl.Series(range(N_HOURS), dtype=pl.Int64),
            "year_op": pl.Series([year_op or annee] * N_HOURS, dtype=pl.Int64),
            **{c: sel[c].to_numpy(dtype="float64") for c in PROFILS_SITE},
        }
    )


def availability(profil: pl.DataFrame, colonne: str) -> pl.DataFrame:
    """La colonne ``colonne`` d'un profil, au format ``hour, year_op, availability`` de pommes_craft."""
    if profil[colonne].null_count():
        raise ValueError(f"le profil {colonne!r} est vide pour cette zone (absent du PECD)")
    return profil.select("hour", "year_op", pl.col(colonne).alias("availability"))
