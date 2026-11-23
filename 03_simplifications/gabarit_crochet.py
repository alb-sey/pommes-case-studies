"""Cas 3 — gabarit pour essayer soi-même une cinquième simplification.  ``python 03_simplifications/gabarit_crochet.py``

Deux façons de changer ce que le modèle voit, toutes deux passées à :func:`model.resoudre` :

1. **un crochet** (``crochet=``) : une fonction ``hook(lp, params)`` appelée juste avant la résolution, qui lit une
   variable du programme linéaire et y ajoute une contrainte. Exemple ci-dessous : les STEP (stations de pompage)
   bouclées chaque jour, c'est-à-dire qui ne voient que la journée ;
2. **une modification des données** (``transformer=``, ``systeme=``) : changer les séries avant de construire le
   modèle, ou passer d'autres capacités. Exemples en bas du fichier.

Un essai peut retirer une simplification (les STEP qui ne voient que la journée, une demande flexible) ou en ajouter
une (la disponibilité du nucléaire sans saison, un pas de 3 heures) : dans les deux cas, on mesure ce qu'elle coûte.

Trois règles évitent les erreurs silencieuses :

- sélectionner une variable par ses noms (la liste : ``list(lp.variables)`` dans le crochet) ;
- pour relier deux heures, utiliser ``shift`` et un masque, jamais la sélection d'une heure isolée : une heure isolée
  garde sa coordonnée, linopy aligne alors mal les deux termes (il ne lève qu'un avertissement, « Perform outer
  join ») et la contrainte ne dit plus ce qu'on croit ;
- après la résolution, vérifier que la contrainte a mordu (une ligne de contrôle sur la solution).

Une résolution sur une année météo prend quelques secondes : on essaie, on mesure la sonde, on compare à la base et à
la référence (``model.sonde_batterie``, ``model.sondes``, ``model.part_ecart``).
"""

from __future__ import annotations

import logging

import numpy as np
import xarray as xr

import model as M

CONTROLE = {}


def step_jour(lp, params):
    """Les STEP ne voient que la journée : leur stock revient chaque soir au niveau de la veille au soir."""
    stock = lp.variables["operation_storage_level"].sel(area="FR", storage_tech="step")   # (1) la variable visée
    h = params.hour.values
    soir = xr.DataArray((h % 24 == 23) & (h >= 47), dims="hour", coords={"hour": h})       # (2) chaque soir, sauf le premier
    lp.add_constraints(stock - stock.shift(hour=24) == 0, name="step_jour", mask=soir)     # (3) la contrainte
    CONTROLE["lp"] = lp                                                                      # gardé pour le contrôle


# --------------------------------------------------------------------------- modifier les données plutôt qu'écrire un crochet

def disponibilite_sans_saison(an, voisins):
    """Une simplification ajoutée : la disponibilité du nucléaire constante sur l'année (sa moyenne), au lieu du
    calendrier des arrêts."""
    for a in an.values():
        a.nucleaire_dispo = np.full(M.N, a.nucleaire_dispo.mean())


def pas_de_3h(an, voisins):
    """Une simplification ajoutée : un pas de 3 heures, chaque série moyennée par blocs de 3 heures (le modèle garde
    ses 8 760 heures)."""
    bloc = lambda x: np.asarray(x, float).reshape(-1, 3).mean(1).repeat(3)  # noqa: E731
    for y, a in an.items():
        a.demande, a.fixe, a.nucleaire_dispo = bloc(a.demande), bloc(a.fixe), bloc(a.nucleaire_dispo)
        a.cf = {k: bloc(v) for k, v in a.cf.items()}
        if y in voisins:
            voisins[y] = bloc(voisins[y])


# Demande flexible : 5 GW de consommation déplaçables, écrits comme un stockage sans pertes de 5 GW et 20 GWh (le parc
# de 2035 n'a pas de batteries ; dans fr_parc, « capacite_batterie_gwh » est en MWh). Rien ne limite ce stockage à la
# journée : il peut reporter de la consommation d'un jour à l'autre, ce qu'une demande déplaçable ne fait pas toujours.
DEMANDE_FLEXIBLE = {"capacites": {"capacite_batterie": 5000.0, "capacite_batterie_gwh": 20000.0}, "rendement_batterie": 1.0}


if __name__ == "__main__":
    logging.disable(logging.WARNING)
    ws = ["WS037"]
    _, base, _ = M.resoudre(ws)
    _, essai, info = M.resoudre(ws, crochet=step_jour)          # ou : transformer=pas_de_3h, ou systeme=DEMANDE_FLEXIBLE
    stock = CONTROLE["lp"].solution["operation_storage_level"].sel(area="FR", storage_tech="step").values.ravel()
    print(f"contrôle : écart maximal entre les niveaux du soir {np.abs(stock[23::24] - stock[23]).max():.3f} MWh")
    ref = M.reference("tyndp2026", "WS037")
    bat, _ = M.sonde_batterie({"base": base["WS037"], "essai": essai["WS037"], "reference": ref})
    r = dict(zip(bat.etiquette, bat.revenu))
    print(f"batterie (€/kW/an) : base {r['base']:.2f}, essai {r['essai']:.2f}, référence {r['reference']:.2f} ; "
          f"part de l'écart comblée {M.part_ecart(r['essai'], r['base'], r['reference']):.0%} ; {info['total_s']:.0f} s")
