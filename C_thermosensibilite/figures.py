"""Cas C — les trois figures, en français et en anglais, depuis ``results.json`` → ``figures/``.

1. ``pointe_{fr,en}.png`` : le surcoût pour le système électrique de chaque année météo (Md€/an) selon la part du
   chauffage fossile passée aux PAC, contre la température la plus basse de l'année ; en tirets, le combustible que
   les chaudières ne brûlent plus ;
2. ``hiver_{fr,en}.png`` : les deux semaines les plus froides de l'hiver le plus froid (WS060), sans et avec PAC ;
3. ``pente_{fr,en}.png`` : le surcoût selon la thermosensibilité nationale S (levier S, médiane et min. à max. sur les
   30 années météo, voisins moyens et France isolée), et les parts de PAC placées à leur propre S.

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
    "fr": {"titre_p": "Surcoût des PAC pour le système électrique, par année météo",
           "x_p": "température la plus basse de l'année (°C, pondérée par la population)",
           "y_p": "surcoût pour le système électrique (Md€/an)",
           "part": "{:.0%} du chauffage fossile en PAC",
           "evite": "combustible évité",
           "note_p": "France 2035 (TYNDP 2026 NT+), 30 années météo, voisins au prix horaire moyen. Surcoût : exploitation en "
                     "plus et capacité ferme manquante au prix d'une TAC. Tirets : gaz et fioul évités, au gaz et au CO₂ du "
                     "TYNDP 2035. Achat des PAC non compté. Cas d'école, pas une prévision.",
           "titre_h": "Les deux semaines les plus froides de l'hiver le plus froid (WS060)",
           "y_h": "GW", "demande": "demande (VE compris)", "pac": "PAC (tout le fossile)", "defaillance": "puissance manquante",
           "sans": "sans PAC", "avec": "avec PAC", "x_h": "jours",
           "titre_s": "Surcoût selon la thermosensibilité nationale d'hiver",
           "x_s": "thermosensibilité nationale S (GW/°C, pente journalière sous 15 °C, comme RTE)",
           "lev": "demande mise à l'échelle, {v}", "pacs": "fossile en PAC, {v}",
           "v": {"moyens": "voisins au prix moyen", "isolee": "France isolée"}, "tyndp": "TYNDP 2035",
           "note_s": "France 2035, 30 années météo : médiane (trait) et min. à max. (bande). Surcoût par rapport à la "
                     "demande TYNDP 2035 (S = 2,2 GW/°C). Cas d'école, pas une prévision."},
    "en": {"titre_p": "Extra cost of heat pumps for the power system, by weather year",
           "x_p": "coldest temperature of the year (°C, population-weighted)",
           "y_p": "extra cost for the power system (bn€/yr)",
           "part": "{:.0%} of fossil heating to heat pumps",
           "evite": "avoided fuel",
           "note_p": "France 2035 (TYNDP 2026 NT+), 30 weather years, neighbours at the average hourly price. Extra cost: "
                     "extra operation and missing firm capacity at the price of an OCGT. Dashes: avoided gas and oil, at "
                     "TYNDP 2035 gas and CO₂ prices. Heat pumps not paid for. A textbook case, not a forecast.",
           "titre_h": "The two coldest weeks of the coldest winter (WS060)",
           "y_h": "GW", "demande": "demand (EVs included)", "pac": "heat pumps (all fossil heating)",
           "defaillance": "missing capacity", "sans": "without heat pumps", "avec": "with heat pumps", "x_h": "days",
           "titre_s": "Extra cost by national winter temperature sensitivity",
           "x_s": "national temperature sensitivity S (GW/°C, daily slope below 15 °C, as RTE)",
           "lev": "scaled demand, {v}", "pacs": "fossil to heat pumps, {v}",
           "v": {"moyens": "neighbours at average price", "isolee": "France isolated"}, "tyndp": "TYNDP 2035",
           "note_s": "France 2035, 30 weather years: median (line) and min to max (band). Extra cost against TYNDP 2035 "
                     "demand (S = 2.2 GW/°C). A textbook case, not a forecast."},
}


def figure_pointe(res: dict, lang: str) -> plt.Figure:
    t = TXT[lang]
    d = pd.DataFrame(res["tables"]["ws"])
    d = d[(d.voisins == "moyens") & (d.part > 0)]
    fig, ax = plt.subplots(figsize=(7.5, 4.4))
    for part in (0.25, 0.5, 1.0):
        s = d[d.part == part]
        ax.scatter(s.t_min, s.surcout_systeme_meur / 1000, s=28, color=COULEURS[part], label=t["part"].format(part),
                   edgecolor="white", linewidth=0.6, zorder=3)
        ev = s.combustible_evite_meur.iloc[0] / 1000
        ax.axhline(ev, color=COULEURS[part], ls="--", lw=1, zorder=2)
        ax.annotate(f"{t['evite']} {ev:.1f}".replace(".", "," if lang == "fr" else "."), (d.t_min.max(), ev),
                    xytext=(0, 3), textcoords="offset points", ha="right", fontsize=8, color=COULEURS[part])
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


def figure_pente(res: dict, lang: str) -> plt.Figure:
    t = TXT[lang]
    d = pd.DataFrame(res["tables"]["ws"])
    d["s_cible"] = d.s_cible.astype(float)
    fig, ax = plt.subplots(figsize=(7.5, 4.4))
    for v, c in (("moyens", COULEURS["demande"]), ("isolee", "#1f1e1b")):
        base = d[(d.voisins == v) & (d.part == 0) & d.s_cible.isna()]
        g = pd.concat([d[(d.voisins == v) & d.s_cible.notna()],
                       base.assign(s_cible=base.thermosensibilite.median())]).groupby("s_cible").surcout_systeme_meur
        q = g.agg(["min", "median", "max"]) / 1000
        ax.fill_between(q.index, q["min"], q["max"], color=c, alpha=0.15, lw=0)
        ax.plot(q.index, q["median"], color=c, marker="o", ms=4, label=t["lev"].format(v=t["v"][v]))
        pac = d[(d.voisins == v) & (d.part > 0) & d.s_cible.isna()].groupby("part")
        ax.scatter(pac.thermosensibilite.median(), pac.surcout_systeme_meur.median() / 1000, marker="D", s=36,
                   color=COULEURS["pac"], edgecolor=c, linewidth=1, zorder=4, label=t["pacs"].format(v=t["v"][v]))
    s0 = d[(d.voisins == "moyens") & (d.part == 0) & d.s_cible.isna()].thermosensibilite.median()
    ax.axhline(0, color="#1f1e1b", lw=0.8)
    ax.annotate(t["tyndp"], (s0, 0), xytext=(0, 6), textcoords="offset points", ha="center", fontsize=8)
    ax.set_xlabel(t["x_s"])
    ax.set_ylabel(t["y_p"])
    ax.set_title(t["titre_s"], loc="left", fontsize=12)
    ax.grid(alpha=0.3)
    ax.spines[["top", "right"]].set_visible(False)
    ax.legend(frameon=False, fontsize=8)
    fig.text(0.01, 0.005, t["note_s"], fontsize=7, color="#5f5e5a", wrap=True)
    fig.tight_layout(rect=(0, 0.05, 1, 1))
    return fig


def main() -> None:
    res = read_results(M.ICI / "results.json")
    out = M.ICI / "figures"
    out.mkdir(exist_ok=True)
    for lang in ("fr", "en"):
        for nom, f in (("pointe", figure_pointe), ("hiver", figure_hiver), ("pente", figure_pente)):
            fig = f(res, lang)
            fig.savefig(out / f"{nom}_{lang}.png", dpi=160)
            plt.close(fig)
    print(sorted(p.name for p in out.glob("*.png")))


if __name__ == "__main__":
    main()
