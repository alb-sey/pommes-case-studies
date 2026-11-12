"""Cas C — les deux figures, en français et en anglais, depuis ``results.json`` → ``figures/``.

1. ``pointe_{fr,en}.png`` : le coût de la pointe de chaque année météo (Md€/an) selon la part du chauffage fossile
   passée aux PAC, contre la température la plus basse de l'année ;
2. ``hiver_{fr,en}.png`` : les deux semaines les plus froides de l'hiver le plus froid (WS060), sans et avec PAC.

    python C_thermosensibilite/figures.py
"""

from __future__ import annotations

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

import model as M
from pommes_cases.results import read_results

# Palette catégorielle par défaut (slots 1-4), validée en mode clair ; ordre fixe.
COULEURS = {0.25: "#1baf7a", 0.5: "#eda100", 1.0: "#eb6834", "demande": "#2a78d6", "pac": "#eb6834", "defaillance": "#1f1e1b"}
TXT = {
    "fr": {"titre_p": "Le coût de la pointe d'hiver, année météo par année météo",
           "x_p": "température la plus basse de l'année (°C, pondérée par la population)",
           "y_p": "coût de la pointe (Md€/an)",
           "part": "{:.0%} du chauffage fossile en PAC",
           "note_p": "France 2035 (TYNDP 2026 NT+), 30 années météo, voisins au prix horaire moyen. Coût de la pointe : "
                     "exploitation en plus, puissance manquante au prix d'une TAC, gaz qu'elle brûle. Cas d'école, pas une prévision.",
           "titre_h": "Les deux semaines les plus froides de l'hiver le plus froid (WS060)",
           "y_h": "GW", "demande": "demande (VE compris)", "pac": "PAC (tout le fossile)", "defaillance": "puissance manquante",
           "sans": "sans PAC", "avec": "avec PAC", "x_h": "jours"},
    "en": {"titre_p": "The cost of the winter peak, weather year by weather year",
           "x_p": "coldest temperature of the year (°C, population-weighted)",
           "y_p": "cost of the peak (bn€/yr)",
           "part": "{:.0%} of fossil heating to heat pumps",
           "note_p": "France 2035 (TYNDP 2026 NT+), 30 weather years, neighbours at the average hourly price. Cost of the "
                     "peak: extra operating cost, missing capacity at the price of a gas turbine, the gas it burns. A textbook case.",
           "titre_h": "The two coldest weeks of the coldest winter (WS060)",
           "y_h": "GW", "demande": "demand (EVs included)", "pac": "heat pumps (all fossil heating)",
           "defaillance": "missing capacity", "sans": "without heat pumps", "avec": "with heat pumps", "x_h": "days"},
}


def figure_pointe(res: dict, lang: str) -> plt.Figure:
    t = TXT[lang]
    d = pd.DataFrame(res["tables"]["ws"])
    d = d[(d.voisins == "moyens") & (d.part > 0)]
    fig, ax = plt.subplots(figsize=(7.5, 4.4))
    for part in (0.25, 0.5, 1.0):
        s = d[d.part == part]
        ax.scatter(s.t_min, s.cout_pointe_meur / 1000, s=28, color=COULEURS[part], label=t["part"].format(part),
                   edgecolor="white", linewidth=0.6, zorder=3)
    ax.set_xlabel(t["x_p"])
    ax.set_ylabel(t["y_p"])
    ax.set_title(t["titre_p"], loc="left", fontsize=12)
    ax.grid(alpha=0.3)
    ax.spines[["top", "right"]].set_visible(False)
    ax.legend(frameon=False, fontsize=9)
    fig.text(0.01, 0.005, t["note_p"], fontsize=7, color="#5f5e5a", wrap=True)
    fig.tight_layout(rect=(0, 0.06, 1, 1))
    return fig


def figure_hiver(res: dict, lang: str) -> plt.Figure:
    t = TXT[lang]
    ext = {e["cle"]: e for e in res["tables"]["extraits"]}
    fig, axs = plt.subplots(1, 2, figsize=(9, 3.8), sharey=True)
    for ax, cle, titre in zip(axs, ("WS060|0", "WS060|1"), (t["sans"], t["avec"])):
        e = ext[cle]
        x = np.arange(len(e["demande"])) / 24
        dem, pac, ens = np.array(e["demande"]), np.array(e["pac"]), np.array(e["defaillance"])
        ax.fill_between(x, 0, dem, color=COULEURS["demande"], alpha=0.85, lw=0, label=t["demande"])
        ax.fill_between(x, dem, dem + pac, color=COULEURS["pac"], alpha=0.85, lw=0, label=t["pac"])
        ax.fill_between(x, dem + pac - ens, dem + pac, facecolor="none", edgecolor=COULEURS["defaillance"], hatch="////",
                        lw=0, label=t["defaillance"])
        ax.set_title(titre, loc="left", fontsize=11)
        ax.set_xlabel(t["x_h"])
        ax.grid(alpha=0.3)
        ax.spines[["top", "right"]].set_visible(False)
    axs[0].set_ylabel(t["y_h"])
    axs[1].legend(frameon=False, fontsize=8, loc="lower right")
    fig.suptitle(t["titre_h"], x=0.01, ha="left", fontsize=12)
    fig.tight_layout()
    return fig


def main() -> None:
    res = read_results(M.ICI / "results.json")
    out = M.ICI / "figures"
    out.mkdir(exist_ok=True)
    for lang in ("fr", "en"):
        for nom, f in (("pointe", figure_pointe), ("hiver", figure_hiver)):
            fig = f(res, lang)
            fig.savefig(out / f"{nom}_{lang}.png", dpi=160)
            plt.close(fig)
    print(sorted(p.name for p in out.glob("*.png")))


if __name__ == "__main__":
    main()
