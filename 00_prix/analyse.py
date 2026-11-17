"""Cas 0 — les jeux de prix divergent : indicateurs par jeu, artefacts, figure.

Lit les quatre jeux de référence de ``data/prix/`` (et, avec ``locaux=True``, les autres jeux présents : papier_tyndp,
ceux de ``data/prix_locaux/``), calcule pour une zone (la France par défaut) les indicateurs de chaque série
(moyenne, écart-type, heures < 5 €/MWh, heures au plafond) et trace la figure « les jeux de prix divergent ». La page
« jouer » (``build_page.py``) reprend ces fonctions pour toutes les zones.

    python 00_prix/analyse.py            # figures/divergence_{fr,en}.png, jeux de référence seulement
"""

from __future__ import annotations

import sys
from functools import cache
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

ICI = Path(__file__).resolve().parent
REPO = ICI.parent
sys.path.insert(0, str(REPO))
from pommes_cases import prices  # noqa: E402
from pommes_cases.prices import CENTRAL  # noqa: E402  (un jeu local donne sa série centrale dans son datapackage)
from pommes_cases.price_stats import LOW, SCARCITY, artefacts, describe_artefacts, indicators  # noqa: E402

PUBLICS = ["tyndp2024", "tyndp2026", "etage1_tyndp2026", "fos_sur_mer"]
ZONE = "FR"

LABELS = {
    "en": {"tyndp2024": "TYNDP 2024 (ENTSO-E, PLEXOS)", "tyndp2026": "TYNDP 2026 NT+ (ENTSO-E, draft)",
           "etage1_tyndp2026": "POMMES on TYNDP 2026 (gas × demand, weather)",
           "fos_sur_mer": "fos-sur-mer (Jodry et al. 2026)",
           "historique": "observed day-ahead (ENTSO-E)"},
    "fr": {"tyndp2024": "TYNDP 2024 (ENTSO-E, PLEXOS)", "tyndp2026": "TYNDP 2026 NT+ (ENTSO-E, provisoire)",
           "etage1_tyndp2026": "POMMES sur le TYNDP 2026 (gaz × demande, météo)",
           "fos_sur_mer": "fos-sur-mer (Jodry et al. 2026)",
           "historique": "day-ahead observé (ENTSO-E)"},
}
TEXTS = {
    "en": {"moyenne": "Mean price (€/MWh)", "ecart_type": "Standard deviation (€/MWh)",
           "h_bas": f"Hours below {LOW:g} €/MWh", "h_plafond": f"Hours at or above {SCARCITY:g} €/MWh",
           "mono": "French price duration curve, {a}", "x_mono": "share of the hours of the year",
           "y_mono": "€/MWh (axis cut at 300)", "obs": "observed 2024",
           "titre": "Hourly price sets for France disagree: same year, different futures",
           "note": "Marker: central series of each set; bar: all scenarios and weather years of the set."},
    "fr": {"moyenne": "Prix moyen (€/MWh)", "ecart_type": "Écart-type (€/MWh)",
           "h_bas": f"Heures sous {LOW:g} €/MWh", "h_plafond": f"Heures à {SCARCITY:g} €/MWh ou plus",
           "mono": "Monotone des prix français, {a}", "x_mono": "part des heures de l'année",
           "y_mono": "€/MWh (axe coupé à 300)", "obs": "observé 2024",
           "titre": "Les jeux de prix horaires pour la France divergent : même année, futurs différents",
           "note": "Marqueur : série centrale de chaque jeu ; barre : tous ses scénarios et années météo."},
}
# Palette catégorielle validée (validate_palette.js, mode clair) ; l'historique en encre neutre.
COLORS = {"tyndp2024": "#2a78d6", "tyndp2026": "#eb6834", "etage1_tyndp2026": "#1baf7a", "fos_sur_mer": "#eda100",
          "historique": "#3d3d3a"}
MARKERS = {"tyndp2024": "o", "tyndp2026": "s", "etage1_tyndp2026": "D", "fos_sur_mer": "^"}
COLOR_LOCAL, MARKER_LOCAL = "#e87ba4", "v"  # un seul jeu local à la fois sur la figure
INDICS = ["moyenne", "ecart_type", "h_bas", "h_plafond"]
# Hors de France, la série centrale POMMES (30 années météo, France seule) n'existe pas : on prend le même scénario
# (gaz du TYNDP, demande 100 %) calculé sur les 16 zones, publié pour 2035 et 2040 seulement.
CENTRAL_HORS_FR = {"etage1_tyndp2026": ("tyndp_gtyndp-d1000", None)}


def jeux(locaux: bool = False) -> list[str]:
    """Les jeux à comparer : ceux de PUBLICS, plus (``locaux=True``) les autres jeux présents qui ont une série centrale."""
    presents = prices.price_sets()
    extra = [j for j, s in presents.items() if locaux and j not in PUBLICS and s.meta.get("central")]
    return [j for j in PUBLICS if j in presents] + sorted(extra)


def label(jeu: str, lang: str) -> str:
    meta = prices.price_sets()[jeu].meta
    return LABELS[lang].get(jeu) or meta.get("libelle") or meta.get("titre", jeu)


@cache
def _catalogue() -> pd.DataFrame:
    return prices.catalogue()


def central(jeu: str, annee: int, zone: str = ZONE) -> tuple[str, str] | None:
    """(scénario, météo) de la série centrale du jeu pour cette année et cette zone ; None si elle n'est pas publiée."""
    c = CENTRAL.get(jeu) or (prices.price_sets()[jeu].meta["central"], None)
    c = c.get(annee) if isinstance(c, dict) else c
    if c is None:
        return None
    if zone != ZONE and jeu in CENTRAL_HORS_FR:
        c = CENTRAL_HORS_FR[jeu]
    sc, meteo = c
    cat = _catalogue()
    row = cat[(cat.jeu == jeu) & (cat.scenario == sc)]
    if not row.empty and (zone not in row.zones.iloc[0].split() or str(annee) not in row.annees.iloc[0].split()):
        return None
    return sc, meteo or prices.price_sets()[jeu].default_meteo(annee) or "inconnue"


def indicateurs(liste: list[str], zone: str = ZONE) -> pd.DataFrame:
    """Indicateurs de chaque série de la zone : une ligne par (jeu, scénario, année, météo)."""
    rows = []
    for jeu in liste:
        df = prices.read_set(jeu)
        df = df[df.zone == zone]
        for (sc, a, m), g in df.groupby(["scenario", "annee", "meteo"], sort=True):
            v = g.sort_values("hour").price.to_numpy(float)
            rows.append({"jeu": jeu, "scenario": sc, "annee": int(a), "meteo": m, **indicators(v),
                         "central": central(jeu, int(a), zone) == (sc, m)})
    return pd.DataFrame(rows)


def resume(ind: pd.DataFrame) -> pd.DataFrame:
    """Par jeu et année : la série centrale et l'étendue (min–max) sur tous les scénarios et météos."""
    out = []
    for (jeu, a), g in ind.groupby(["jeu", "annee"], sort=True):
        c = g[g.central]
        row = {"jeu": jeu, "annee": a, "series": len(g)}
        for k in INDICS:
            row[k] = float(c[k].iloc[0]) if len(c) else np.nan
            row[k + "_min"], row[k + "_max"] = float(g[k].min()), float(g[k].max())
        out.append(row)
    return pd.DataFrame(out)


def historique_stats(zone: str = ZONE) -> pd.DataFrame:
    """Statistiques publiées des prix observés (sans les séries horaires)."""
    st = pd.read_csv(prices.PRICE_DIRS[0] / "historique_stats.csv")
    return st[st.zone == zone]


def table_artefacts(liste: list[str], zone: str = ZONE) -> pd.DataFrame:
    """Les artefacts de la série centrale de chaque jeu dans la zone, pour chaque année."""
    rows = []
    for jeu in liste:
        df = prices.read_set(jeu)
        for a in sorted(df[df.zone == zone].annee.unique()):
            c = central(jeu, int(a), zone)
            if c is None:
                continue
            v = prices.load_prices(jeu, c[0], zone, int(a), c[1])["import_price"].to_numpy()
            art = artefacts(v)
            rows.append({"jeu": jeu, "annee": int(a), "scenario": c[0], "meteo": c[1], **{
                k: art[k] for k in ("valeurs_distinctes", "part_top", "paliers", "h_zero", "h_au_max", "max")},
                "artefacts": describe_artefacts(art)})
    return pd.DataFrame(rows)


def figure(liste: list[str], lang: str = "en", annees_mono=(2030, 2040)) -> plt.Figure:
    """Figure à six panneaux : quatre indicateurs par année, puis deux monotones françaises."""
    L, T = LABELS[lang], TEXTS[lang]
    ind = indicateurs(liste)
    res = resume(ind)
    hist = historique_stats()
    fig, axes = plt.subplots(2, 3, figsize=(15, 8.6), constrained_layout=True)
    panels = [axes[0, 0], axes[0, 1], axes[1, 0], axes[1, 1]]
    offsets = dict(zip(liste, np.linspace(-1.2, 1.2, len(liste))))
    for ax, k in zip(panels, INDICS):
        ax.plot(hist.annee, hist[k], color=COLORS["historique"], lw=2, marker="o", ms=4, label=L["historique"])
        for jeu in liste:
            r = res[res.jeu == jeu]
            x = r.annee + offsets[jeu]
            ax.vlines(x, r[k + "_min"], r[k + "_max"], color=COLORS.get(jeu, COLOR_LOCAL), lw=2, alpha=0.6)
            ax.scatter(x, r[k], color=COLORS.get(jeu, COLOR_LOCAL), marker=MARKERS.get(jeu, MARKER_LOCAL), s=48,
                       zorder=3,
                       edgecolor="white", linewidth=1, label=label(jeu, lang))
        if k == "moyenne":  # 2022 observé (crise du gaz) écraserait l'axe : on le coupe et on l'écrit
            ax.set_ylim(0, 160)
            for _, h in hist[hist[k] > 160].iterrows():
                ax.annotate(f"{h.annee:.0f} : {h[k]:.0f} €/MWh", (h.annee + 0.6, 157), ha="left", va="top", fontsize=8.5,
                            color=COLORS["historique"])
        ax.set_title(T[k], loc="left", fontsize=11)
        ax.set_xticks([2019, 2025, 2030, 2035, 2040, 2045, 2050])
        ax.grid(axis="y", color="#e5e5e0", lw=0.8)
        ax.spines[["top", "right"]].set_visible(False)
    axes[1, 0].legend(frameon=False, fontsize=8, loc="upper left")
    st24 = hist[hist.annee == 2024].iloc[0]
    qcols = [c for c in hist.columns if c.startswith("m") and c[1:].isdigit()]
    for ax, a in zip(axes[:, 2], annees_mono):
        ax.plot(np.linspace(0, 100, len(qcols)), st24[qcols].to_numpy(float), color=COLORS["historique"], lw=1.5,
                ls="--", label=T["obs"])
        for jeu in liste:
            c = central(jeu, a)
            sel = ind[(ind.jeu == jeu) & (ind.annee == a)]
            if c is None or sel.empty:
                continue
            v = np.sort(prices.load_prices(jeu, c[0], ZONE, a, c[1])["import_price"].to_numpy())[::-1]
            ax.plot(np.linspace(0, 100, len(v)), v, color=COLORS.get(jeu, COLOR_LOCAL), lw=2, label=label(jeu, lang))
        ax.set_ylim(-20, 300)
        ax.set_title(T["mono"].format(a=a), loc="left", fontsize=11)
        ax.set_xlabel(T["x_mono"] + " (%)")
        ax.set_ylabel(T["y_mono"])
        ax.grid(axis="y", color="#e5e5e0", lw=0.8)
        ax.spines[["top", "right"]].set_visible(False)
    axes[0, 2].legend(frameon=False, fontsize=8, loc="upper right")
    fig.suptitle(T["titre"], x=0.01, ha="left", fontsize=13, fontweight="bold")
    fig.text(0.01, -0.02, T["note"], fontsize=9, color="#5f5e5a")
    return fig


if __name__ == "__main__":
    locaux = "--locaux" in sys.argv
    sortie = (REPO / "interne" / "figures") if locaux else (ICI / "figures")
    sortie.mkdir(parents=True, exist_ok=True)
    liste = jeux(locaux)
    for lang in ("fr", "en"):
        f = figure(liste, lang)
        f.savefig(sortie / f"divergence_{lang}.png", dpi=150, bbox_inches="tight")
        print(sortie / f"divergence_{lang}.png")
