"""Indicateurs d'une série de prix horaire et artefacts propres à chaque jeu.

Un prix de modèle n'est pas un prix de marché : un modèle d'optimisation donne un coût marginal
qui saute d'une filière à l'autre (paliers), tombe à 0 quand une énergie fatale est écrêtée
(plancher, jamais négatif) et monte au coût de défaillance quand la demande n'est pas servie
(plafond VoLL). Ces fonctions les comptent, pour qu'on les imprime avec chaque jeu.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

LOW = 5.0  # €/MWh : seuil des « heures à prix bas »
SCARCITY = 1000.0  # €/MWh : au-delà, une heure est comptée comme heure de défaillance (plafond)
FLOOR_TOL = 0.5  # €/MWh : une heure à ±0,5 €/MWh est au plancher (0,02 €/MWh dans le TYNDP 2024)


def indicators(price: np.ndarray) -> dict:
    """Moyenne, écart-type, heures basses et heures au plafond d'une série horaire."""
    p = np.asarray(price, dtype=float)
    pmax = p.max()
    return {
        "moyenne": p.mean(),
        "ecart_type": p.std(),
        "h_bas": int((p < LOW).sum()),
        "h_negatif": int((p < 0).sum()),
        "h_plafond": int((p >= SCARCITY).sum()),
        "min": p.min(),
        "max": pmax,
    }


def artefacts(price: np.ndarray, top: int = 5) -> dict:
    """Paliers, plancher et plafond d'une série horaire.

    - ``valeurs_distinctes`` : nombre de prix différents (arrondis au centime) ;
    - ``part_top`` : part des heures sur les ``top`` prix les plus fréquents (paliers) ;
    - ``paliers`` : ces prix, avec leur nombre d'heures ;
    - ``h_zero`` : heures entre -0,5 et 0,5 €/MWh (plancher d'écrêtement : 0 €/MWh, ou quelques centimes
      selon le modèle) ;
    - ``h_au_max`` : heures à 1 €/MWh ou moins du prix maximal de l'année (plafond, s'il est atteint plusieurs fois ;
      les plafonds des jeux valent 2 999,3 à 3 000 €/MWh).
    """
    p = np.round(np.asarray(price, dtype=float), 2)
    counts = pd.Series(p).value_counts()
    tops = counts.head(top)
    return {
        "valeurs_distinctes": int(counts.size),
        "part_top": float(tops.sum() / p.size),
        "paliers": {float(k): int(v) for k, v in tops.items()},
        "h_zero": int((np.abs(p) <= FLOOR_TOL).sum()),
        "h_au_max": int((p >= p.max() - 1).sum()),
        "max": float(p.max()),
    }


def describe_artefacts(a: dict) -> str:
    """Une phrase lisible à partir de :func:`artefacts`."""
    paliers = ", ".join(f"{k:g} €/MWh ({v} h)" for k, v in a["paliers"].items())
    txt = (
        f"{a['valeurs_distinctes']} prix distincts ; {a['part_top']:.0%} des heures sur 5 paliers : {paliers}. "
        f"Plancher : {a['h_zero']} h à 0 €/MWh (±0,5)."
    )
    if a["max"] >= SCARCITY:
        txt += f" Plafond : {a['h_au_max']} h à {a['max']:g} €/MWh."
    else:
        txt += f" Maximum {a['max']:g} €/MWh, pas de plafond de défaillance."
    return txt
