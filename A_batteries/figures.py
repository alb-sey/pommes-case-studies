"""Cas A — les deux figures, en français et en anglais, depuis ``results.json`` → ``figures/``.

1. ``verdict_{fr,en}.png`` : revenu d'arbitrage d'une batterie de 2 h sous chaque série de chaque jeu, 2030 et
   2040, avec et sans les heures au plafond, face au coût annuel ;
2. ``nieme_{fr,en}.png`` : revenu par kW d'une flotte de 2 h selon sa taille, pour une profondeur de marché donnée.

    python A_batteries/figures.py
"""

from __future__ import annotations

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

import model as M
from pommes_cases.results import read_results

JEUX = ["tyndp2024", "tyndp2026", "etage1_tyndp2026", "fos_sur_mer"]
COLORS = {"tyndp2024": "#2a78d6", "tyndp2026": "#eb6834", "etage1_tyndp2026": "#1baf7a", "fos_sur_mer": "#b88400"}
COST = "#c2410c"
NOMS = {
    "fr": {"tyndp2024": "TYNDP 2024 (ENTSO-E)", "tyndp2026": "TYNDP 2026 NT+ (ENTSO-E)",
           "etage1_tyndp2026": "POMMES sur le TYNDP 2026", "fos_sur_mer": "fos-sur-mer (Jodry et al.)"},
    "en": {"tyndp2024": "TYNDP 2024 (ENTSO-E)", "tyndp2026": "TYNDP 2026 NT+ (ENTSO-E)",
           "etage1_tyndp2026": "POMMES on TYNDP 2026", "fos_sur_mer": "fos-sur-mer (Jodry et al.)"},
}
TXT = {
    "fr": {"titre_v": "Batterie de 2 h en France : le verdict dépend du jeu de prix",
           "x_v": "revenu d'arbitrage (€/kW/an)", "avec": "avec les heures au plafond", "sans": "sans les heures au plafond",
           "cout": "coût annuel (TYNDP, millésime 2030)", "cout_eu": "coût annuel (prix Europe 2025)",
           "note_v": "Point : une série (scénario × année météo) ; losange : série centrale du jeu. Énergie seule, preneur de prix.",
           "titre_n": "Le n-ième GW : la flotte creuse l'écart de prix qui la paie",
           "x_n": "taille de la flotte de batteries de 2 h (GW)", "y_n": "revenu par kW (€/kW/an)",
           "note_n": "Séries centrales 2030. Le prix baisse de s = {s:g} €/MWh par GW quand la flotte décharge (et monte d'autant quand elle charge)."},
    "en": {"titre_v": "2-hour battery in France: the verdict depends on the price set",
           "x_v": "arbitrage revenue (€/kW/yr)", "avec": "with scarcity hours", "sans": "without scarcity hours",
           "cout": "annual cost (TYNDP, 2030 vintage)", "cout_eu": "annual cost (Europe 2025 prices)",
           "note_v": "Dot: one series (scenario × weather year); diamond: central series of the set. Energy only, price taker.",
           "titre_n": "The n-th GW: the fleet erodes the price spread that pays it",
           "x_n": "size of the 2-hour battery fleet (GW)", "y_n": "revenue per kW (€/kW/yr)",
           "note_n": "Central 2030 series. The price falls by s = {s:g} €/MWh per GW when the fleet discharges (and rises as much when it charges)."},
}


def tables(path=None) -> dict[str, pd.DataFrame]:
    res = read_results(path or M.ICI / "results.json")
    return {k: pd.DataFrame(v) for k, v in res["tables"].items()}


def valeurs(verdict: pd.DataFrame, annee: int, duree: float, sans_plafond: bool) -> pd.DataFrame:
    """Une ligne par série : la version sans plafond si demandée et si elle existe."""
    v = verdict[(verdict.annee == annee) & (verdict.duree_h == duree)]
    raw = v[~v.sans_plafond].set_index(["jeu", "scenario", "meteo"])
    if sans_plafond:
        sans = v[v.sans_plafond].set_index(["jeu", "scenario", "meteo"])
        raw = raw.copy()
        raw.loc[sans.index, "revenu"] = sans.revenu
    return raw.reset_index()


def courbe(T: dict, jeu: str, annee: int = 2030, duree: float = 2.0):
    """Revenu par kW en fonction de σ (€/MWh) : points de la grille, σ = 0 venant du verdict."""
    v = T["verdict"]
    r0 = v[(v.jeu == jeu) & v.central & (v.annee == annee) & (v.duree_h == duree) & ~v.sans_plafond].revenu.iloc[0]
    n = T["nieme"][T["nieme"].jeu == jeu].sort_values("sigma")
    return np.r_[0.0, n.sigma.to_numpy()], np.r_[r0, n.revenu.to_numpy()]


def figure_verdict(T: dict, lang: str = "en", duree: float = 2.0) -> plt.Figure:
    t, cout, cout_eu = TXT[lang], M.cout_annuel(duree), M.cout_annuel(duree, "bnef_europe")
    fig, axes = plt.subplots(2, 2, figsize=(12, 6.4), sharex=True, sharey=True, constrained_layout=True)
    rng = np.random.default_rng(0)
    for i, annee in enumerate((2030, 2040)):
        for k, sp in enumerate((False, True)):
            ax = axes[i, k]
            d = valeurs(T["verdict"], annee, duree, sp)
            for y, jeu in enumerate(JEUX):
                s = d[d.jeu == jeu]
                ax.scatter(s.revenu[~s.central], y + rng.uniform(-0.18, 0.18, (~s.central).sum()), s=12,
                           color=COLORS[jeu], alpha=0.45, lw=0)
                ax.scatter(s.revenu[s.central], [y] * s.central.sum(), marker="D", s=60, color=COLORS[jeu],
                           edgecolor="white", zorder=3)
            ax.axvline(cout, color=COST, ls="--", lw=1.8, label=t["cout"])
            ax.axvline(cout_eu, color=COST, ls=":", lw=1.5, label=t["cout_eu"])
            ax.set_yticks(range(len(JEUX)), [NOMS[lang][j] for j in JEUX])
            ax.invert_yaxis()
            ax.set_title(f"{annee} — {t['sans' if sp else 'avec']}", loc="left", fontsize=11)
            ax.grid(axis="x", color="#e5e5e0", lw=0.8)
            ax.spines[["top", "right"]].set_visible(False)
    axes[1, 0].set_xlabel(t["x_v"]); axes[1, 1].set_xlabel(t["x_v"])
    axes[0, 1].legend(frameon=False, fontsize=8.5, loc="lower right")
    fig.suptitle(t["titre_v"], x=0.01, ha="left", fontsize=13, fontweight="bold")
    fig.text(0.01, -0.03, t["note_v"], fontsize=9, color="#5f5e5a")
    return fig


def figure_nieme(T: dict, lang: str = "en", s: float = 1.0, nmax: float = 30.0) -> plt.Figure:
    t = TXT[lang]
    fig, ax = plt.subplots(figsize=(8, 4.6), constrained_layout=True)
    n = np.linspace(0, nmax, 241)
    for jeu in JEUX:
        sig, rev = courbe(T, jeu)
        ok = s * n <= sig[-1]
        ax.plot(n[ok], np.interp(s * n[ok], sig, rev), color=COLORS[jeu], lw=2.4, label=NOMS[lang][jeu])
    ax.axhline(M.cout_annuel(2), color=COST, ls="--", lw=1.8, label=t["cout"])
    ax.axhline(M.cout_annuel(2, "bnef_europe"), color=COST, ls=":", lw=1.5, label=t["cout_eu"])
    ax.set_xlabel(t["x_n"]); ax.set_ylabel(t["y_n"]); ax.set_ylim(bottom=0); ax.set_xlim(0, nmax)
    ax.grid(color="#e5e5e0", lw=0.8); ax.spines[["top", "right"]].set_visible(False)
    ax.legend(frameon=False, fontsize=8.5, ncol=3, loc="upper center", bbox_to_anchor=(0.5, -0.14))
    ax.set_title(t["titre_n"], loc="left", fontsize=12, fontweight="bold")
    fig.text(0.01, -0.13, t["note_n"].format(s=s), fontsize=9, color="#5f5e5a")
    return fig


if __name__ == "__main__":
    T = tables()
    out = M.ICI / "figures"
    out.mkdir(exist_ok=True)
    for lang in ("fr", "en"):
        figure_verdict(T, lang).savefig(out / f"verdict_{lang}.png", dpi=150, bbox_inches="tight")
        figure_nieme(T, lang).savefig(out / f"nieme_{lang}.png", dpi=150, bbox_inches="tight")
        print(out / f"verdict_{lang}.png", out / f"nieme_{lang}.png")
