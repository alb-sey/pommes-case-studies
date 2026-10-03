"""Cas « Fos-sur-Mer : l'hydrogène et son stockage » — le modèle réduit, en fonctions courtes.

Le hub de Fos sans aciérie : une demande plate d'hydrogène (83,5 kt/an, raffinage et méthanol), servie par un
électrolyseur alcalin qui achète l'électricité au prix horaire, un vaporeformeur existant au gaz (le « secours »)
et le chlore coproduit de KEM ONE (43 MW) ; en option, la cavité saline de Manosque (canalisation comprise,
plafond déclaré de 200 GWh). Le modèle réduit est le LP horaire sur l'année, fidèle à la formulation pommes du
hub : il redonne la modélisation pommes à 10⁻⁴ près (voir `notebook.ipynb`, section « contrôle »).

Les équations et les coûts ne sont pas recopiés ici : ils viennent du module `regles` de l'étude
`regles_parametriques` (`regles/cavite.py` : `ParametresCavite`, `lp_exact`, `simplifie` ; coûts sourcés dans
`regles/couts.py`). Ce module ne fait que lire les données gelées du cas et appeler ces fonctions.
"""
from __future__ import annotations

import hashlib
import json
import math
import os
import sys
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

import numpy as np
import pandas as pd

ICI = Path(__file__).resolve().parent
DATA = ICI / "data"
REGLES = Path(os.environ.get("REGLES_PARAMETRIQUES", ICI.parents[1] / "regles_parametriques"))
sys.path.insert(0, str(REGLES))
from regles import cavite  # noqa: E402
from regles.cavite import ParametresCavite  # noqa: E402

HEURES = 8760
KG_PAR_MWH = cavite.KG                                    # 30 kg d'H2 par MWh (PCI)
ANNEES = ("cy1983", "cy1985", "cy1987", "cy1990", "cy1996", "cy2000",
          "cy2003", "cy2009", "cy2010", "cy2012", "cy2014")
GAZ = (15, 30, 65)
#: Demande d'hydrogène de Fos sans aciérie, MW plats (2 783 055 MWh/an).
DEMANDE_FOS_MW = cavite.D_SANS_ACIERIE_MW
#: Demande avec l'aciérie DRI à l'hydrogène (2,55 Mt/an d'acier), pour comparaison seulement.
DEMANDE_AVEC_ACIERIE_MW = cavite.D_AVEC_ACIERIE_MW
#: Les trois niveaux de CAPEX résolus par la modélisation pommes sans aciérie : (€/kW_e, rendement PCI).
NIVEAUX = {"these": (417.0, 0.65), "rte_favorable": (1000.0, 0.71), "rte_ref": (1350.0, 0.68)}
#: Émissions taxées du vaporeformeur : 0,28 t de procédé + fuite amont 1,31 × 0,0326 t par MWh d'H2.
EF_SMR_T_PAR_MWH_H2 = 0.28 + 1.31 * 0.0326
CHLORE_MW = 43.0


def kt_par_an(mw: float) -> float:
    """MW d'hydrogène plats → kt/an."""
    return mw * HEURES * KG_PAR_MWH / 1e6


def mw_depuis_kt(kt: float) -> float:
    """kt/an d'hydrogène → MW plats."""
    return kt * 1e6 / (HEURES * KG_PAR_MWH)


# ------------------------------------------------------------------------------------------------ données
def _sha256(chemin: Path) -> str:
    return hashlib.sha256(chemin.read_bytes()).hexdigest()


@lru_cache(maxsize=None)
def _ressource(nom: str) -> Path:
    """Chemin d'un fichier gelé, après contrôle de son empreinte contre `data/datapackage.json`."""
    paquet = json.loads((DATA / "datapackage.json").read_text())
    attendu = {r["path"]: r["sha256"] for r in paquet["resources"]}[nom]
    chemin = DATA / nom
    if _sha256(chemin) != attendu:
        raise ValueError(f"{nom} : empreinte SHA-256 différente de datapackage.json (fichier modifié ?)")
    return chemin


@lru_cache(maxsize=None)
def _table_prix() -> pd.DataFrame:
    return pd.read_parquet(_ressource("prix_fr_etage1.parquet"))


def prix(annee: str, gaz: int = 30) -> np.ndarray:
    """Prix horaires de l'électricité en France (€/MWh, 8 760 valeurs) : parc 2030, année climatique, prix du gaz."""
    t = _table_prix()
    s = t[(t.annee == annee) & (t.gaz_eur_mwh == gaz)].sort_values("heure").prix_eur_mwh.to_numpy()
    if len(s) != HEURES:
        raise KeyError(f"pas de chronique pour {annee}, gaz {gaz} €/MWh")
    return s


def pommes() -> pd.DataFrame:
    """Résultats agrégés de la modélisation pommes de Fos sans aciérie (un jeu d'hypothèses par ligne)."""
    return pd.read_csv(_ressource("pommes_fos_sans_acierie.csv"))


# ------------------------------------------------------------------------------------------------ modèle
def parametres(capex_eur_par_kw_e: float = 1350.0, rendement: float = 0.68, *, demande_mw: float = DEMANDE_FOS_MW,
               volume_max_gwh: float = 200.0, part_min: float = 1.0, gaz: float = 30.0,
               taxe_eur_par_t: float = 100.0) -> ParametresCavite:
    """Jeu de paramètres du hub. `part_min` = part électrolytique minimale de l'hydrogène servi (1 : 100 %)."""
    base = dict(demande_h2_mw=demande_mw, capex_elec_eur_par_kw_e=capex_eur_par_kw_e, rendement_elec=rendement,
                volume_max_mwh_h2=volume_max_gwh * 1e3)
    if part_min >= 1:
        return ParametresCavite(**base)
    return ParametresCavite(**base, part_min=part_min, coproduit_mw=min(CHLORE_MW, demande_mw),
                            secours_eur_par_mwh_h2=cavite.secours_smr_eur_par_mwh_h2(gaz, taxe_eur_par_t))


def valeur_stockage(p: np.ndarray, par: ParametresCavite, *, methode: str = "lp", solveur: str = "highs") -> dict:
    """Valeur de la cavité sous obligation de 100 % : coût sans cavité − coût avec, cavité payée.

    `methode` : "lp" (modèle réduit exact, ~10 s) ou "simplifie" (tri des heures par fenêtre, ~1 ms).
    """
    r = cavite.valeur_lp(p, par, solveur=solveur) if methode == "lp" else cavite.simplifie(p, par)
    return {"valeur_eur_par_kg": r.valeur_eur_par_kg, "part_cout": r.part_cout,
            "valeur_meur_an": r.valeur_eur_par_mwh_h2 * par.demande_h2_mw * HEURES / 1e6,
            "cout_sans_eur_par_kg": r.cout_sans_cavite_eur_par_mwh_h2 / KG_PAR_MWH,
            "fraction_heures": r.x, "volume_gwh": r.volume_mwh_h2 / 1e3}


@dataclass(frozen=True)
class Systeme:
    """Coût annuel du hub pour un jeu d'hypothèses (hors coûts fixes du parc existant, identiques partout)."""
    cout_meur_an: float               # taxe carbone comprise : la facture de l'industriel
    taxe_meur_an: float
    emissions_kt: float               # émissions taxées (procédé + fuite amont du méthane)
    part_electrolytique: float        # H2 électrolytique / H2 servi
    electrolyseur_mw_e: float
    cavite_gwh: float

    @property
    def cout_hors_taxe_meur_an(self) -> float:
        """Coût pour la collectivité : la taxe carbone est un transfert."""
        return self.cout_meur_an - self.taxe_meur_an


def systeme(p: np.ndarray, par: ParametresCavite, *, avec_cavite: bool, taxe_eur_par_t: float = 100.0,
            solveur: str = "highs") -> Systeme:
    """Résout le modèle réduit (LP horaire) et rend le coût annuel du hub, ses émissions et ses capacités."""
    sol = cavite.lp_exact(p, par, avec_cavite=avec_cavite, solveur=solveur)
    T = len(p)
    gris_mwh = float(sol.g_mw_h2.sum()) * HEURES / T if sol.g_mw_h2 is not None else 0.0
    emissions_t = gris_mwh * EF_SMR_T_PAR_MWH_H2
    q_mwh = float(sol.q_mw_h2.sum()) * HEURES / T
    servi_mwh = par.demande_h2_mw * HEURES
    return Systeme(cout_meur_an=sol.cout_eur_an / 1e6, taxe_meur_an=emissions_t * taxe_eur_par_t / 1e6,
                   emissions_kt=emissions_t / 1e3,
                   part_electrolytique=min(1.0, q_mwh / servi_mwh),     # pertes d'injection comprises
                   electrolyseur_mw_e=sol.P_mw_h2 / par.rendement_elec,
                   cavite_gwh=sol.E_mwh_h2 / 1e3 if avec_cavite else 0.0)


def abattement(cout_a_meur: float, cout_b_meur: float, em_a_kt: float, em_b_kt: float) -> float:
    """Coût d'abattement d'une marche a → b, €/tCO2 (NaN si aucune tonne n'est évitée)."""
    d = em_a_kt - em_b_kt
    return (cout_b_meur - cout_a_meur) * 1e3 / d if d > 1e-6 else math.nan
