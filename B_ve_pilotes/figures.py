"""Cas B — les deux figures, en français et en anglais, depuis ``results.json`` → ``figures/``.

1. ``gain_{fr,en}.png`` : ce que le pilotage fait gagner à une voiture sous chaque série de prix publiée (2030, 2040) ;
2. ``heures_{fr,en}.png`` : la France de 2035, de 0 à 33 millions de voitures : les heures sous 10 €/MWh, et le gain du
   pilotage par voiture.

    python B_ve_pilotes/figures.py
"""

from __future__ import annotations

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

import model as M
from pommes_cases.results import read_results

JEUX = ["tyndp2024", "tyndp2026", "etage1_tyndp2026", "fos_sur_mer"]
# Palette catégorielle par défaut (slots 1-4), validée en mode clair ; ordre fixe.
COULEURS = {"tyndp2024": "#2a78d6", "tyndp2026": "#eb6834", "etage1_tyndp2026": "#1baf7a", "fos_sur_mer": "#eda100",
            "naturelle": "#eb6834", "pilotee": "#2a78d6"}
NOMS = {"fr": {"tyndp2024": "TYNDP 2024", "tyndp2026": "TYNDP 2026 NT+", "etage1_tyndp2026": "POMMES / TYNDP 2026",
               "fos_sur_mer": "fos-sur-mer"},
        "en": {"tyndp2024": "TYNDP 2024", "tyndp2026": "TYNDP 2026 NT+", "etage1_tyndp2026": "POMMES / TYNDP 2026",
               "fos_sur_mer": "fos-sur-mer"}}
TXT = {
    "fr": {"titre_g": "Ce que le pilotage fait gagner à une voiture, face aux prix publiés",
           "x_g": "gain du pilotage (€ par voiture et par an)",
           "note_g": "Recharge pilotée contre recharge naturelle, même énergie (2 900 kWh/an), voiture preneuse de prix. "
                     "Gros points : série centrale. Énergie seule, sans tarif de réseau. Cas d'école, pas une prévision.",
           "titre_h": "La France de 2035 : quand la flotte grandit, les heures bon marché fondent",
           "x_h": "voitures électriques (millions)", "y_h1": "heures sous 10 €/MWh", "y_h2": "gain du pilotage (€/voiture/an)",
           "naturelle": "recharge naturelle", "pilotee": "recharge pilotée", "sans": "sans VE", "tyndp": "flotte du TYNDP",
           "note_h": "Parc TYNDP 2026 NT+ 2035, 3 années météo publiées (moyenne), voisins au prix horaire du TYNDP."},
    "en": {"titre_g": "What smart charging earns a car, facing the published prices",
           "x_g": "smart-charging gain (€ per car per year)",
           "note_g": "Smart versus natural charging, same energy (2,900 kWh/yr), price-taking car. Large dots: central "
                     "series. Energy only, no grid tariff. A textbook case, not a forecast.",
           "titre_h": "France in 2035: as the fleet grows, the cheap hours melt away",
           "x_h": "electric cars (millions)", "y_h1": "hours below 10 €/MWh", "y_h2": "smart-charging gain (€/car/yr)",
           "naturelle": "natural charging", "pilotee": "smart charging", "sans": "no EVs", "tyndp": "TYNDP fleet",
           "note_h": "TYNDP 2026 NT+ 2035 fleet, 3 published weather years (mean), neighbours at the TYNDP hourly price."},
}


def figure_gain(res: dict, lang: str) -> plt.Figure:
    t, n = TXT[lang], NOMS[lang]
    d = pd.DataFrame(res["tables"]["prix"])
    fig, axs = plt.subplots(1, 2, figsize=(9, 3.6), sharex=True)
    for ax, annee in zip(axs, (2030, 2040)):
        for i, j in enumerate(JEUX):
            s = d[(d.annee == annee) & (d.jeu == j)]
            y = i + (np.arange(len(s)) % 7 - 3) * 0.05
            ax.scatter(s.gain, y, s=np.where(s.central, 60, 14), color=COULEURS[j], alpha=0.75, edgecolor="white", lw=0.5)
        ax.set_yticks(range(len(JEUX)), [n[j] for j in JEUX] if annee == 2030 else [""] * len(JEUX))
        ax.set_title(str(annee), loc="left", fontsize=11)
        ax.set_xlabel(t["x_g"])
        ax.grid(axis="x", alpha=0.3)
        ax.spines[["top", "right"]].set_visible(False)
    fig.suptitle(t["titre_g"], x=0.01, ha="left", fontsize=12)
    fig.text(0.01, 0.005, t["note_g"], fontsize=7, color="#5f5e5a")
    fig.tight_layout(rect=(0, 0.05, 1, 1))
    return fig


def figure_heures(res: dict, lang: str) -> plt.Figure:
    t = TXT[lang]
    d = pd.DataFrame(res["tables"]["france"])
    d = d[d.pente == res["meta"]["pente"]] if "pente" in d else d
    m = d.groupby(["millions", "pilotee"])[["heures_prix_bas", "gain_vehicule"]].mean().reset_index()
    fig, axs = plt.subplots(1, 2, figsize=(9, 3.6))
    zero = m[m.millions == 0].heures_prix_bas.iloc[0]
    for pil, cle in ((False, "naturelle"), (True, "pilotee")):
        s = pd.concat([m[m.millions == 0], m[(m.millions > 0) & (m.pilotee == pil)]]).sort_values("millions")
        axs[0].plot(s.millions, s.heures_prix_bas, "o-", color=COULEURS[cle], label=t[cle])
    axs[0].annotate(t["sans"], (0, zero), textcoords="offset points", xytext=(6, 4), fontsize=8)
    s = m[m.pilotee & (m.millions > 0)]
    axs[1].plot(s.millions, s.gain_vehicule, "o-", color=COULEURS["pilotee"])
    axs[1].set_ylim(0, s.gain_vehicule.max() * 1.3)
    for ax, y in zip(axs, (t["y_h1"], t["y_h2"])):
        ax.axvline(16.6, color="#5f5e5a", lw=0.8, ls=":")
        ax.set_xlabel(t["x_h"])
        ax.set_ylabel(y)
        ax.grid(alpha=0.3)
        ax.spines[["top", "right"]].set_visible(False)
    axs[0].legend(frameon=False, fontsize=8)
    axs[1].annotate(t["tyndp"], (16.6, axs[1].get_ylim()[1] * 0.92), xytext=(4, 0), textcoords="offset points", fontsize=8)
    fig.suptitle(t["titre_h"], x=0.01, ha="left", fontsize=12)
    fig.text(0.01, 0.005, t["note_h"], fontsize=7, color="#5f5e5a")
    fig.tight_layout(rect=(0, 0.05, 1, 1))
    return fig


def main() -> None:
    res = read_results(M.ICI / "results.json")
    out = M.ICI / "figures"
    out.mkdir(exist_ok=True)
    for lang in ("fr", "en"):
        for nom, f in (("gain", figure_gain), ("heures", figure_heures)):
            fig = f(res, lang)
            fig.savefig(out / f"{nom}_{lang}.png", dpi=160)
            plt.close(fig)
    print(sorted(p.name for p in out.glob("*.png")))


if __name__ == "__main__":
    main()
