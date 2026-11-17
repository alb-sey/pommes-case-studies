"""Cas A — les deux figures, en français et en anglais, depuis ``results.json`` → ``figures/``.

1. ``verdict_{fr,en}.png`` : revenu d'arbitrage d'une batterie de 2 h sous chaque série de chaque jeu, 2030 et
   2040, avec et sans les heures au plafond, face au coût annuel ;
2. ``nieme_{fr,en}.png`` : revenu par kW d'une flotte de 2 h selon sa taille, pour la profondeur de marché calibrée ;
3. ``calibration_{fr,en}.png`` : la pente ``s`` calibrée selon la taille de la flotte ajoutée, par modèle et par année
   (``calibration.json``, ``calibration.py``).

    python A_batteries/figures.py
"""

from __future__ import annotations

import json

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
           "x_v": "revenu d'arbitrage (€/kW/an)", "avec": "avec les heures au plafond", "sans": "sans les heures au plafond", "sans_court": "sans heures au plafond",
           "cout": "coût annuel (TYNDP, millésime 2030)", "cout_eu": "coût annuel (prix Europe 2025)",
           "note_v": "Point : une série (scénario × année météo) ; losange : série centrale du jeu. Énergie seule, preneur de prix.",
           "titre_n": "Le n-ième GW : la flotte creuse l'écart de prix qui la paie",
           "x_n": "taille de la flotte de batteries de 2 h (GW)", "y_n": "revenu par kW (€/kW/an)",
           "note_n": "Séries centrales 2030. Le prix baisse de s = {s} €/MWh par GW quand la flotte décharge (et monte d'autant quand elle charge) ; s calibrée : 1,3 à 2,7. Tirets : sans les heures au plafond.",
           "cout_nrel": "coût annuel (NREL, 2030)",
           "titre_c": "La pente s : de combien le prix français baisse-t-il par GW de batteries ?",
           "x_c": "batteries de 2 h ajoutées en France (GW)", "y_c": "s (€/MWh par GW), équivalente en revenu",
           "multi": "France et six voisins modélisés", "france": "France seule (voisins à prix fixé)",
           "retenue": "valeur retenue",
           "note_c": "Médiane des années météo publiées (3 par année) ; bande : leur étendue. TYNDP 2026 NT+, parc fixé."},
    "en": {"titre_v": "2-hour battery in France: the verdict depends on the price set",
           "x_v": "arbitrage revenue (€/kW/yr)", "avec": "with scarcity hours", "sans": "without scarcity hours", "sans_court": "without scarcity hours",
           "cout": "annual cost (TYNDP, 2030 vintage)", "cout_eu": "annual cost (Europe 2025 prices)",
           "note_v": "Dot: one series (scenario × weather year); diamond: central series of the set. Energy only, price taker.",
           "titre_n": "The n-th GW: the fleet erodes the price spread that pays it",
           "x_n": "size of the 2-hour battery fleet (GW)", "y_n": "revenue per kW (€/kW/yr)",
           "note_n": "Central 2030 series. The price falls by s = {s} €/MWh per GW when the fleet discharges (and rises as much when it charges); calibrated s: 1.3 to 2.7. Dashed: without the scarcity hours.",
           "cout_nrel": "annual cost (NREL, 2030)",
           "titre_c": "The slope s: how much does the French price fall per GW of batteries?",
           "x_c": "2-hour batteries added in France (GW)", "y_c": "s (€/MWh per GW), revenue-equivalent",
           "multi": "France and six modelled neighbours", "france": "France alone (neighbours at a fixed price)",
           "retenue": "retained value",
           "note_c": "Median over the published weather years (3 per year); band: their range. TYNDP 2026 NT+, fixed fleet."},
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


def courbe(T: dict, jeu: str, annee: int = 2030, duree: float = 2.0, sans_plafond: bool = False):
    """Revenu par kW en fonction de σ (€/MWh) : points de la grille, σ = 0 venant du verdict. ``sans_plafond`` : la
    version sans les heures au plafond, si la série en a (sinon la série telle quelle, qui n'en a pas)."""
    v, n = T["verdict"], T["nieme"][T["nieme"].jeu == jeu]
    sp = sans_plafond and bool(n.sans_plafond.any())
    c = v[(v.jeu == jeu) & v.central & (v.annee == annee) & (v.duree_h == duree)]
    r0 = c[c.sans_plafond == sp].revenu.iloc[0]
    n = n[n.sans_plafond == sp].sort_values("sigma")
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
            ax.axvline(M.cout_annuel(duree, "nrel_2030"), color=COST, ls="-.", lw=1.2, label=t["cout_nrel"])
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


def figure_nieme(T: dict, lang: str = "en", s: float = M.PENTE, nmax: float = 30.0) -> plt.Figure:
    t = TXT[lang]
    fig, ax = plt.subplots(figsize=(8, 5.4), constrained_layout=True)
    n = np.linspace(0, nmax, 241)
    for jeu in JEUX:
        sig, rev = courbe(T, jeu)
        ok = s * n <= sig[-1]
        ax.plot(n[ok], np.interp(s * n[ok], sig, rev), color=COLORS[jeu], lw=2.4, label=NOMS[lang][jeu])
        if T["nieme"][T["nieme"].jeu == jeu].sans_plafond.any():
            sig, rev = courbe(T, jeu, sans_plafond=True)
            ok = s * n <= sig[-1]
            ax.plot(n[ok], np.interp(s * n[ok], sig, rev), color=COLORS[jeu], lw=1.6, ls="--",
                    label=f"{NOMS[lang][jeu].split(' (')[0]}, {t['sans_court']}")
    ax.axhline(M.cout_annuel(2), color=COST, ls="--", lw=1.8, label=t["cout"])
    ax.axhline(M.cout_annuel(2, "bnef_europe"), color=COST, ls=":", lw=1.5, label=t["cout_eu"])
    ax.axhline(M.cout_annuel(2, "nrel_2030"), color=COST, ls="-.", lw=1.2, label=t["cout_nrel"])
    ax.set_xlabel(t["x_n"]); ax.set_ylabel(t["y_n"]); ax.set_ylim(bottom=0); ax.set_xlim(0, nmax)
    ax.grid(color="#e5e5e0", lw=0.8); ax.spines[["top", "right"]].set_visible(False)
    ax.legend(frameon=False, fontsize=8, ncol=2, loc="upper center", bbox_to_anchor=(0.5, -0.13))
    ax.set_title(t["titre_n"], loc="left", fontsize=12, fontweight="bold")
    fig.text(0.01, -0.08, t["note_n"].format(s=f"{s:g}" if lang == "en" else f"{s:g}".replace(".", ",")), fontsize=8.5, color="#5f5e5a", wrap=True)
    return fig


def calibration(path=None) -> pd.DataFrame:
    """Les points de ``calibration.json`` (un par modèle, année, WS, taille et durée)."""
    return pd.DataFrame(json.loads((path or M.ICI / "calibration.json").read_text(encoding="utf-8"))["points"])


def figure_calibration(lang: str = "en", cal: pd.DataFrame | None = None) -> plt.Figure:
    t = TXT[lang]
    cal = calibration() if cal is None else cal
    cal = cal[(cal.duree_h == 2) & cal.modele.isin(["multi", "france"])]
    fig, ax = plt.subplots(figsize=(8, 4.6), constrained_layout=True)
    marques = {2030: "s", 2035: "o", 2040: "^"}
    for mod, coul, ls in (("multi", "#2a78d6", "-"), ("france", "#5f5e5a", "--")):
        for annee, mk in marques.items():
            g = cal[(cal.modele == mod) & (cal.annee == annee)].groupby("x_gw").s_rev
            if g.ngroups == 0:
                continue
            x = np.asarray(list(g.groups), float)
            ax.fill_between(x, g.min(), g.max(), color=coul, alpha=0.07, lw=0)
            ax.plot(x, g.median(), ls, color=coul, lw=1.8, marker=mk, ms=6, label=f"{t[mod]}, {annee}")
    val = f"{M.PENTE:g}" if lang == "en" else f"{M.PENTE:g}".replace(".", ",")
    ax.axhline(M.PENTE, color=COST, lw=1.5, ls=":", label=f"{t['retenue']}{':' if lang == 'en' else ' :'} {val}")
    ax.set_xlabel(t["x_c"]); ax.set_ylabel(t["y_c"]); ax.set_ylim(0, None); ax.set_xlim(0, 21)
    ax.grid(color="#e5e5e0", lw=0.8); ax.spines[["top", "right"]].set_visible(False)
    ax.legend(frameon=False, fontsize=8, ncol=2, loc="upper center", bbox_to_anchor=(0.5, -0.14))
    ax.set_title(t["titre_c"], loc="left", fontsize=12, fontweight="bold")
    fig.text(0.01, -0.12, t["note_c"], fontsize=9, color="#5f5e5a")
    return fig


if __name__ == "__main__":
    T = tables()
    out = M.ICI / "figures"
    out.mkdir(exist_ok=True)
    for lang in ("fr", "en"):
        figure_verdict(T, lang).savefig(out / f"verdict_{lang}.png", dpi=150, bbox_inches="tight")
        figure_nieme(T, lang).savefig(out / f"nieme_{lang}.png", dpi=150, bbox_inches="tight")
        figure_calibration(lang).savefig(out / f"calibration_{lang}.png", dpi=150, bbox_inches="tight")
        print(out / f"verdict_{lang}.png", out / f"nieme_{lang}.png", out / f"calibration_{lang}.png")
