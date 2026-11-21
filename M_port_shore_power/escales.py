"""Cas M — un générateur d'escales grossier, en attendant celui d'Eliot Southon (IMT Mines Albi, projet ORION).

Pour un port, une année et une graine, il tire des escales et les range aux postes à quai ; il en fait le profil
horaire de la puissance demandée à chaque poste, que le modèle doit servir par le shore power ou par les groupes
auxiliaires des navires. Tous ses paramètres sont dans ``hypotheses.yaml`` (blocs ``escales_alesund`` et
``escales_mindelo``) ; la plupart sont des choix du cas, à remplacer par les séries d'Eliot ou par les statistiques
des ports (piste 1 de la carte).

Tirage, pour l'année ``a`` :

- niveau de trafic : ``n₀ · (1 + g)^(a − 2025) · exp(σ·z − σ²/2)``, ``z`` normal centré réduit : la tendance, plus
  un aléa d'une année sur l'autre (σ) ;
- nombre d'escales : loi de Poisson de ce niveau ; mois selon les poids mensuels (la saison), jour uniforme dans le
  mois, heure d'arrivée, durée à quai et puissance appelée uniformes entre leurs bornes ;
- poste : le premier poste libre à l'arrivée, dans l'ordre des arrivées (l'allocation « par contrat » que décrit
  Saeedi et al. 2026, §6). Sans poste libre, le navire reste en rade : il tourne sur ses groupes et sort du
  périmètre du shore power, mais ses émissions sont comptées.

Une escale qui déborde sur l'année suivante est tronquée au 31 décembre.
"""

from __future__ import annotations

import zlib
from dataclasses import dataclass

import numpy as np
import pandas as pd

N_HOURS = 8760
JOURS_MOIS = np.array([31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31])
DEBUT_MOIS = np.r_[0, np.cumsum(JOURS_MOIS)[:-1]]


@dataclass(frozen=True)
class Trafic:
    """Les paramètres d'escales d'un port (``hypotheses.yaml``)."""

    escales_2025: float
    croissance: float
    variabilite: float
    mois: tuple[float, ...]
    arrivee_h: tuple[int, int]
    duree_h: tuple[float, float]
    puissance_mw: tuple[float, float]
    postes: int

    @classmethod
    def depuis(cls, H, port: str, facteur: float = 1.0) -> "Trafic":
        v = lambda k: H.value(f"{port}_{k}")
        return cls(escales_2025=float(v("escales_2025")) * facteur, croissance=float(v("croissance")),
                   variabilite=float(v("variabilite")), mois=tuple(float(x) for x in v("mois")),
                   arrivee_h=tuple(int(x) for x in v("arrivee_h")), duree_h=tuple(float(x) for x in v("duree_h")),
                   puissance_mw=tuple(float(x) for x in v("puissance_mw")), postes=int(v("postes")))


def tirer(t: Trafic, port: str, annee: int, graine: int = 1) -> pd.DataFrame:
    """Les escales d'une année : ``arrivee`` (heure de l'année), ``duree_h``, ``puissance_mw``, ``poste`` (-1 : en rade)."""
    rng = np.random.default_rng(zlib.crc32(f"{port}/{annee}/{graine}".encode()))
    niveau = t.escales_2025 * (1 + t.croissance) ** (annee - 2025) * np.exp(
        t.variabilite * rng.standard_normal() - t.variabilite ** 2 / 2)
    n = int(rng.poisson(niveau))
    poids = np.asarray(t.mois) / np.sum(t.mois)
    mois = rng.choice(12, size=n, p=poids)
    jour = DEBUT_MOIS[mois] + np.floor(rng.random(n) * JOURS_MOIS[mois]).astype(int)
    arrivee = jour * 24 + rng.integers(t.arrivee_h[0], t.arrivee_h[1] + 1, size=n)
    duree = np.round(rng.uniform(*t.duree_h, size=n)).astype(int).clip(1)
    puissance = rng.uniform(*t.puissance_mw, size=n)
    d = pd.DataFrame({"arrivee": arrivee, "duree_h": duree, "puissance_mw": puissance}).sort_values(
        "arrivee", kind="stable").reset_index(drop=True)
    libre = np.zeros(t.postes, dtype=int)  # heure à laquelle chaque poste se libère
    postes = []
    for a, du in zip(d.arrivee, d.duree_h):
        k = next((k for k in range(t.postes) if libre[k] <= a), -1)
        if k >= 0:
            libre[k] = a + du
        postes.append(k)
    d["poste"] = postes
    return d


def profils(escales: pd.DataFrame, postes: int) -> tuple[np.ndarray, np.ndarray]:
    """``(demande par poste [postes × 8 760] en MW, demande des navires en rade [8 760] en MW)``."""
    q = np.zeros((postes + 1, N_HOURS))
    for a, du, p, k in escales[["arrivee", "duree_h", "puissance_mw", "poste"]].itertuples(index=False):
        q[k if k >= 0 else postes, a:min(a + du, N_HOURS)] += p
    return q[:postes], q[postes]


def resume(escales: pd.DataFrame) -> dict:
    """Ce que la page et le notebook impriment d'une année tirée."""
    e = escales.duree_h * escales.puissance_mw
    return {"escales": len(escales), "en_rade": int((escales.poste < 0).sum()), "energie_mwh": float(e.sum()),
            "energie_rade_mwh": float(e[escales.poste < 0].sum()), "puissance_moy_mw": float(escales.puissance_mw.mean())
            if len(escales) else 0.0, "duree_moy_h": float(escales.duree_h.mean()) if len(escales) else 0.0}
