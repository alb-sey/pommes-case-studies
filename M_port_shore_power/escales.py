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

Ålesund ne tire plus ses escales : il lit le scénario « stagnation » publié par le projet ORION sur Zenodo
(``donnees/alesund_zenodo/``, CC BY 4.0 ; Southon 2026, DOI 10.5281/zenodo.24473920), une escale par ligne de 2030 à
2050. ``depuis_zenodo`` en fait le même tableau que ``tirer``, avec quatre modifications, que la licence demande de
signaler : les heures locales (heure d'été comprise) sont ramenées à l'heure d'hiver (UTC+1), celle des prix et du PV ;
le 29 février est retiré (les escales de ce jour passent au 28) ; les escales sont rangées aux postes, premier poste
libre à l'arrivée ; les cinq années du modèle sont prises telles quelles, les autres servent aux variantes (« autre
tirage » : années voisines ; trafic plus fort : escales d'une année voisine ajoutées au hasard).
"""

from __future__ import annotations

import zlib
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd

N_HOURS = 8760
JOURS_MOIS = np.array([31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31])
DEBUT_MOIS = np.r_[0, np.cumsum(JOURS_MOIS)[:-1]]
ZENODO_CSV = Path(__file__).resolve().parent / "donnees" / "alesund_zenodo" / "alesund_calls_stagnation_2030_2050.csv"
ZENODO_ANNEES = range(2030, 2051)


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


def _ranger(d: pd.DataFrame, postes: int) -> pd.DataFrame:
    """Premier poste libre à l'arrivée, dans l'ordre des arrivées ; -1 : en rade."""
    d = d.sort_values("arrivee", kind="stable").reset_index(drop=True)
    libre = np.zeros(postes)
    rang = []
    for a, du in zip(d.arrivee, d.duree_h):
        k = next((k for k in range(postes) if libre[k] <= a), -1)
        if k >= 0:
            libre[k] = a + du
        rang.append(k)
    d["poste"] = rang
    return d


def _heures_zenodo(annee: int) -> pd.DataFrame:
    """Les escales d'une année du jeu Zenodo, en heures de l'année (float, heure d'hiver UTC+1, 365 jours)."""
    z = pd.read_csv(ZENODO_CSV)
    z = z[z.year == annee]
    hiver = lambda c: (pd.to_datetime(z[c]).dt.tz_localize("Europe/Oslo", ambiguous=True, nonexistent="shift_forward")
                       .dt.tz_convert("Etc/GMT-1").dt.tz_localize(None))  # Etc/GMT-1 = UTC+1, sans heure d'été
    debut = pd.Timestamp(annee, 1, 1)
    h = {c: (hiver(c) - debut) / pd.Timedelta(hours=1) for c in ("arrival", "departure")}
    if annee % 4 == 0:  # 29 février retiré : tout ce qui suit le 28 février recule d'un jour
        fev29 = (pd.Timestamp(annee, 2, 29) - debut) / pd.Timedelta(hours=1)
        h = {c: v - 24 * (v >= fev29) for c, v in h.items()}
    arr, dep = h["arrival"].clip(0, N_HOURS), h["departure"].clip(0, N_HOURS)
    return pd.DataFrame({"arrivee": arr.to_numpy(), "duree_h": (dep - arr).to_numpy(),
                         "puissance_mw": z.power_mw.to_numpy(), "annee_source": annee})


def annee_zenodo(annee: int, graine: int = 1) -> int:
    """L'année du jeu lue pour l'année ``annee`` du modèle : elle-même (graine 1), sinon une année voisine (graine 2 :
    à un an, graine 3 : à deux ans, vers le passé, ou vers l'avenir pour 2030)."""
    d = graine - 1
    return annee - d if annee - d in ZENODO_ANNEES else annee + d


def depuis_zenodo(annee: int, postes: int, graine: int = 1, trafic: float = 1.0) -> pd.DataFrame:
    """Les escales d'Ålesund pour une année du modèle, au format de ``tirer``. ``trafic`` > 1 ajoute, tirées au hasard,
    (trafic − 1) × n escales de l'année suivante du jeu (la précédente pour 2050), à leurs dates."""
    a = annee_zenodo(annee, graine)
    d = _heures_zenodo(a)
    if trafic > 1:
        voisine = a + 1 if a + 1 in ZENODO_ANNEES else a - 1
        extra = _heures_zenodo(voisine)
        rng = np.random.default_rng(zlib.crc32(f"alesund/{annee}/{graine}/{trafic}".encode()))
        n = min(len(extra), int(round((trafic - 1) * len(d))))
        d = pd.concat([d, extra.iloc[np.sort(rng.choice(len(extra), size=n, replace=False))]], ignore_index=True)
    return _ranger(d[d.duree_h > 0], postes)


def profils(escales: pd.DataFrame, postes: int) -> tuple[np.ndarray, np.ndarray]:
    """``(demande par poste [postes × 8 760] en MW, demande des navires en rade [8 760] en MW)``."""
    q = np.zeros((postes + 1, N_HOURS))
    for a, du, p, k in escales[["arrivee", "duree_h", "puissance_mw", "poste"]].itertuples(index=False):
        fin = min(a + du, N_HOURS)
        h = np.arange(int(np.floor(a)), int(np.ceil(fin)))
        q[k if k >= 0 else postes, h] += p * (np.minimum(fin, h + 1) - np.maximum(a, h))  # part de l'heure à quai
    return q[:postes], q[postes]


def resume(escales: pd.DataFrame) -> dict:
    """Ce que la page et le notebook impriment d'une année tirée."""
    e = escales.duree_h * escales.puissance_mw
    return {"escales": len(escales), "en_rade": int((escales.poste < 0).sum()), "energie_mwh": float(e.sum()),
            "energie_rade_mwh": float(e[escales.poste < 0].sum()), "puissance_moy_mw": float(escales.puissance_mw.mean())
            if len(escales) else 0.0, "duree_moy_h": float(escales.duree_h.mean()) if len(escales) else 0.0}
