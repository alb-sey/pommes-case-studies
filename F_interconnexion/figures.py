"""Cas F — les deux figures, en français et en anglais, depuis ``results.json`` → ``figures/``.

1. ``rentes_{fr,en}.png`` : la rente par MW de FR-ES et FR-DE sous chaque série de prix publiée (2030, 2035, 2040),
   face au coût annualisé d'un MW de ligne ;
2. ``gains_{fr,en}.png`` : ce que rapportent −2,2 à +6 GW sur chaque frontière en 2035, selon le modèle :
   multi-nœuds, France seule au prix du multi-nœuds, France seule aux prix du TYNDP ; premier ordre et coût de la ligne ;
3. ``partage_{fr,en}.png`` : la rente n'est pas le gain — à +1, +3, +6 GW, le gain du multi-nœuds et ce que reçoivent
   la rente, les consommateurs et les producteurs.

    python F_interconnexion/figures.py
"""

from __future__ import annotations

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

import model as M
from pommes_cases.results import read_results

JEUX = ["tyndp2024", "tyndp2026", "etage1_tyndp2026"]
# Palette catégorielle par défaut (slots 1-4), validée en mode clair ; ordre fixe.
COULEURS = {"tyndp2024": "#2a78d6", "tyndp2026": "#eb6834", "etage1_tyndp2026": "#1baf7a",
            "europe": "#2a78d6", "france_miroir": "#eb6834", "france_tyndp": "#eda100"}
NOMS = {"tyndp2024": "TYNDP 2024", "tyndp2026": "TYNDP 2026 NT+", "etage1_tyndp2026": "POMMES / TYNDP 2026"}
TXT = {
    "fr": {"titre_r": "Ce que rapporte un MW de ligne, lu sur les prix publiés",
           "x_r": "rente par MW de ligne, deux sens (k€/MW/an)", "cout": "coût d'un MW de ligne",
           "ES": "France-Espagne", "DE": "France-Allemagne",
           "note_r": "Σ |p_voisin − p_France| sur l'année, chaque point une série (scénario, année météo). Coût : golfe de "
                     "Gascogne, 3,1 Md€ pour 2,2 GW, 4 %, 40 ans, 1 %/an. Rente au premier ordre, sans pertes. Cas d'école, pas une prévision.",
           "titre_g": "Ajouter des gigawatts en 2035 : au prix du voisin inchangé, le prix exogène surestime le gain",
           "x_g": "capacité ajoutée (GW, chaque sens)", "y_g": "gain du système (M€/an)",
           "europe": "multi-nœuds (7 zones)", "france_miroir": "France seule, voisins au prix du multi-nœuds",
           "france_tyndp": "France seule, voisins aux prix du TYNDP", "po": "premier ordre", "cl": "coût de la ligne",
           "note_g": "Parc TYNDP 2026 NT+ 2035, gaz 30,3 €/MWh, CO₂ 197,5 €/t, 3 années météo pondérées. Gain = baisse du "
                     "coût d'exploitation d'une seule année.",
           "titre_p": "La rente n'est pas le gain : qui reçoit quoi quand on ajoute des gigawatts (multi-nœuds, 2035)",
           "gain": "gain du système", "rente": "rente (toutes frontières)", "conso": "consommateurs",
           "prod": "producteurs et autres", "y_p": "M€/an (+ : gain)",
           "note_p": "Consommateurs : demande, VE et PAC au prix horaire de leur zone. Producteurs, stockages, électrolyseurs : par "
                     "différence. Les transferts dépassent de loin le gain."},
    "en": {"titre_r": "What one MW of line earns, read on published prices",
           "x_r": "rent per MW of line, both directions (k€/MW/yr)", "cout": "cost of one MW of line",
           "ES": "France-Spain", "DE": "France-Germany",
           "note_r": "Σ |p_neighbour − p_France| over the year, each dot a series (scenario, weather year). Cost: Bay of "
                     "Biscay, €3.1bn for 2.2 GW, 4 %, 40 years, 1 %/yr. First-order rent, no losses. A textbook case, not a forecast.",
           "titre_g": "Adding gigawatts in 2035: with the neighbour's price unchanged, the exogenous price overstates the gain",
           "x_g": "added capacity (GW, each direction)", "y_g": "system gain (M€/yr)",
           "europe": "multi-node (7 zones)", "france_miroir": "France alone, neighbours at the multi-node price",
           "france_tyndp": "France alone, neighbours at TYNDP prices", "po": "first order", "cl": "line cost",
           "note_g": "TYNDP 2026 NT+ 2035 fleet, gas 30.3 €/MWh, CO₂ 197.5 €/t, 3 weighted weather years. Gain = drop in a "
                     "single year's operating cost.",
           "titre_p": "The rent is not the gain: who gets what when gigawatts are added (multi-node, 2035)",
           "gain": "system gain", "rente": "rent (all borders)", "conso": "consumers",
           "prod": "producers and others", "y_p": "M€/yr (+: gain)",
           "note_p": "Consumers: demand, EVs and heat pumps at their zone's hourly price. Producers, storage, electrolysers: by "
                     "difference. Transfers far exceed the gain."},
}


def figure_rentes(res: dict, lang: str) -> plt.Figure:
    t = TXT[lang]
    d = pd.DataFrame(res["tables"]["jeux"])
    annees = sorted(d.annee.unique())
    fig, axs = plt.subplots(1, 2, figsize=(9.5, 3.8), sharex=True)
    cout = res["meta"]["cout_annuel_mw"] / 1e3
    rng = np.random.default_rng(0)
    for ax, x in zip(axs, M.FRONTIERES):
        for i, a in enumerate(annees):
            for j, jeu in enumerate(JEUX):
                s = d[(d.frontiere == x) & (d.annee == a) & (d.jeu == jeu)]
                yy = i + (j - 1) * 0.22 + rng.uniform(-0.06, 0.06, len(s))
                ax.scatter(s.rente_mw / 1e3, yy, s=np.where(s.central, 40, 14), color=COULEURS[jeu],
                           alpha=0.8, label=NOMS[jeu] if i == 0 else None, lw=0)
        ax.axvline(cout, color="#1f1e1b", ls="--", lw=1.2, label=f"{t['cout']} ({cout:.0f})")
        ax.set_yticks(range(len(annees)), [str(a) for a in annees])
        ax.set_title(t[x], fontsize=11)
        ax.set_xlabel(t["x_r"], fontsize=9)
        ax.grid(axis="x", color="#e5e4de")
    axs[0].set_xlim(0, 1.05 * d.rente_mw.max() / 1e3)  # limite partagée, posée après les deux panneaux
    axs[0].legend(frameon=False, fontsize=7.5, loc="lower right")
    fig.suptitle(t["titre_r"], fontsize=12, x=0.01, ha="left")
    fig.text(0.01, 0.005, t["note_r"], fontsize=7, color="#5f5e5a")
    fig.tight_layout(rect=(0, 0.04, 1, 1))
    return fig


def figure_gains(res: dict, lang: str) -> plt.Figure:
    t = TXT[lang]
    L = pd.DataFrame(res["tables"]["lignes"])
    cl = res["meta"]["cout_annuel_mw"] * 1000 / 1e6
    fig, axs = plt.subplots(1, 2, figsize=(9.5, 3.8), sharey=True)
    for ax, x in zip(axs, M.FRONTIERES):
        ds = np.array([min(res["meta"]["deltas"]), max(res["meta"]["deltas"])])
        for c in ("europe", "france_miroir", "france_tyndp"):
            s = L[(L.config == c) & (L.frontiere == x)].sort_values("delta_gw")
            if s.empty:
                continue
            ref = L[(L.config == c) & (L.frontiere == "")].iloc[0]
            dd = np.r_[0, s.delta_gw]
            gg = np.r_[0, s.gain / 1e6]
            o = np.argsort(dd)
            ax.plot(dd[o], gg[o], "-o", color=COULEURS[c], ms=4, lw=2, label=t[c])
            ax.plot(ds, ds * ref[f"rente_mw_FR{x}"] * 1000 / 1e6, ":", color=COULEURS[c], lw=1)
        ax.plot(ds, ds * cl, "--", color="#1f1e1b", lw=1.2, label=t["cl"])
        ax.axhline(0, color="#1f1e1b", lw=0.6)
        ax.set_title(t[x] if x in t else x, fontsize=11)
        ax.set_xlabel(t["x_g"], fontsize=9)
        ax.grid(color="#e5e4de")
    axs[0].set_ylabel(t["y_g"], fontsize=9)
    axs[0].plot([], [], ":", color="#5f5e5a", label=t["po"])
    axs[0].legend(frameon=False, fontsize=7.5, loc="upper left")
    fig.suptitle(t["titre_g"], fontsize=12, x=0.01, ha="left")
    fig.text(0.01, 0.005, t["note_g"], fontsize=7, color="#5f5e5a")
    fig.tight_layout(rect=(0, 0.04, 1, 1))
    return fig


def figure_partage(res: dict, lang: str) -> plt.Figure:
    t = TXT[lang]
    L = pd.DataFrame(res["tables"]["lignes"])
    L = L[(L.config == "europe") & (L.delta_gw > 0)]
    fig, axs = plt.subplots(1, 2, figsize=(9.5, 3.8), sharey=True)
    parts = (("delta_rente_totale", "rente", "#eda100"), ("gain_consommateurs", "conso", "#1baf7a"),
             ("gain_producteurs", "prod", "#e87ba4"))
    for ax, x in zip(axs, M.FRONTIERES):
        s = L[L.frontiere == x].sort_values("delta_gw")
        xs = np.arange(len(s))
        for j, (col, cle, c) in enumerate(parts):
            ax.bar(xs + (j - 1) * 0.22, s[col] / 1e6, 0.2, color=c, label=t[cle])
        ax.plot(xs, s.gain / 1e6, "o", color="#1f1e1b", ms=6, label=t["gain"])
        ax.axhline(0, color="#1f1e1b", lw=0.6)
        ax.set_xticks(xs, [f"+{d:g} GW" for d in s.delta_gw])
        ax.set_title(t[x], fontsize=11)
        ax.grid(axis="y", color="#e5e4de")
        ax.set_axisbelow(True)
    axs[0].set_ylabel(t["y_p"], fontsize=9)
    axs[1].legend(frameon=False, fontsize=7.5, loc="upper left")
    fig.suptitle(t["titre_p"], fontsize=12, x=0.01, ha="left")
    fig.text(0.01, 0.005, t["note_p"], fontsize=7, color="#5f5e5a")
    fig.tight_layout(rect=(0, 0.04, 1, 1))
    return fig


TXT["fr"].update({"ES": "France-Espagne", "DE": "France-Allemagne"})
TXT["en"].update({"ES": "France-Spain", "DE": "France-Germany"})


def main() -> None:
    res = read_results(M.ICI / "results.json")
    out = M.ICI / "figures"
    out.mkdir(exist_ok=True)
    plt.rcParams.update({"axes.spines.top": False, "axes.spines.right": False, "font.size": 9})
    for lang in ("fr", "en"):
        for nom, f in (("rentes", figure_rentes), ("gains", figure_gains), ("partage", figure_partage)):
            fig = f(res, lang)
            fig.savefig(out / f"{nom}_{lang}.png", dpi=160)
            plt.close(fig)
    print("figures/ : rentes, gains et partage, fr et en")


if __name__ == "__main__":
    main()
