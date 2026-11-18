"""Cas E — les deux figures, en français et en anglais, depuis ``results.json`` → ``figures/``.

1. ``verdict_{fr,en}.png`` : coût de la vapeur des cinq configurations sous la série centrale de chaque jeu de prix,
   2030 et 2040, au CO₂ de l'ETS2 ;
2. ``gaz_{fr,en}.png`` : coût de la vapeur selon le prix du gaz, jeu POMMES (le gaz de la chaudière est celui qui a
   produit les prix de l'électricité) ;
3. ``reseau_{fr,en}.png`` : le verdict de 1. avec le tarif de réseau HTA, le réseau du gaz et les taxes (option du
   TURPE la moins chère pour chaque configuration).

Les valeurs citées dans les notes (CO₂ de l'ETS2, puissance) sont lues dans ``hypotheses.yaml``.

    python E_vapeur/figures.py
"""

from __future__ import annotations

import matplotlib.pyplot as plt
import pandas as pd

import model as M
from pommes_cases.results import read_results

JEUX = ["tyndp2024", "tyndp2026", "etage1_tyndp2026", "fos_sur_mer"]
CONFIGS = ["gaz", "electrique", "electrique_stockage", "hybride", "hybride_stockage"]
# Palette catégorielle par défaut (slots 1-5), validée (scripts/validate_palette.js, mode clair) ; ordre fixe.
COULEURS = {"electrique": "#2a78d6", "gaz": "#eb6834", "hybride": "#1baf7a", "electrique_stockage": "#eda100",
            "hybride_stockage": "#e87ba4"}
NOMS = {
    "fr": {"tyndp2024": "TYNDP 2024", "tyndp2026": "TYNDP 2026 NT+", "etage1_tyndp2026": "POMMES / TYNDP 2026",
           "fos_sur_mer": "fos-sur-mer",
           "gaz": "gaz seul", "electrique": "électrique seul", "electrique_stockage": "électrique + stockage",
           "hybride": "hybride gaz-électrique", "hybride_stockage": "hybride + stockage"},
    "en": {"tyndp2024": "TYNDP 2024", "tyndp2026": "TYNDP 2026 NT+", "etage1_tyndp2026": "POMMES / TYNDP 2026",
           "fos_sur_mer": "fos-sur-mer",
           "gaz": "gas only", "electrique": "electric only", "electrique_stockage": "electric + storage",
           "hybride": "gas-electric hybrid", "hybride_stockage": "hybrid + storage"},
}
TXT = {
    "fr": {"titre_v": "Vapeur à 180 °C : quelle chaudière, selon le futur des prix ?",
           "x_v": "coût de la vapeur (€/MWh)",
           "note_v": "Série centrale de chaque jeu ; gaz du même scénario ; CO₂ de l'ETS2 ({co2} €/t). Usine archétype, {mw} MW, "
                     "deux postes. Prix de gros, sans tarif de réseau ni taxes. Cas d'école, pas une prévision.",
           "titre_r": "Avec le tarif de réseau et les taxes",
           "note_r": "Plus le TURPE 7 HTA (option la moins chère), le réseau du gaz et les taxes hors TVA (Eurostat 2025).",
           "titre_g": "Quand le gaz monte, l'électricité monte aussi",
           "x_g": "prix du gaz du scénario (€/MWh)", "y_g": "coût de la vapeur (€/MWh)",
           "note_g": "Prix POMMES sur le TYNDP 2026, un contexte par prix du gaz (demande 100 %, météo par défaut) ; CO₂ ETS2. "
                     "Les configurations avec stockage se confondent ici avec leur version sans stockage."},
    "en": {"titre_v": "Steam at 180 °C: which boiler, depending on the price future?",
           "x_v": "steam cost (€/MWh)",
           "note_v": "Central series of each set; gas from the same scenario; ETS2 CO₂ ({co2} €/t). Archetype plant, {mw} MW, "
                     "two shifts. Wholesale prices, no grid tariff or taxes. A textbook case, not a forecast.",
           "titre_r": "With the grid tariff and taxes",
           "note_r": "Plus TURPE 7 HTA (cheaper option), the gas grid and taxes excluding VAT (Eurostat 2025).",
           "titre_g": "When gas goes up, electricity goes up too",
           "x_g": "scenario gas price (€/MWh)", "y_g": "steam cost (€/MWh)",
           "note_g": "POMMES prices on TYNDP 2026, one context per gas price (100 % demand, default weather); ETS2 CO₂. "
                     "The configurations with storage coincide here with their storage-free versions."},
}


def fmt(x: float, lang: str) -> str:
    s = f"{x:g}"
    return s.replace(".", ",") if lang == "fr" else s


def table(path=None) -> pd.DataFrame:
    return pd.DataFrame(read_results(path or M.ICI / "results.json")["tables"]["sites"])


def meilleure_option(d: pd.DataFrame) -> pd.DataFrame:
    """Les lignes « réseau et taxes », l'option du TURPE la moins chère pour chaque (année, jeu, configuration), au
    format des lignes centrales (``groupe == "central"``)."""
    r = d[d.famille == "reseau"]
    return r.loc[r.groupby(["annee", "jeu", "config"]).cout_vapeur.idxmin()].assign(groupe="central")


def figure_verdict(d: pd.DataFrame, lang: str = "en", reseau: bool = False) -> plt.Figure:
    N, T = NOMS[lang], TXT[lang]
    c = meilleure_option(d) if reseau else d[d.groupe == "central"]
    fig, axes = plt.subplots(1, 2, figsize=(11, 5.2), sharey=True)
    h = 0.15
    for ax, annee in zip(axes, (2030, 2040)):
        for i, jeu in enumerate(JEUX):
            v = c[(c.jeu == jeu) & (c.annee == annee)].set_index("config").cout_vapeur
            best = v.idxmin()
            for k, cfg in enumerate(CONFIGS):
                y = i + (k - 2) * h
                ax.barh(y, v[cfg], height=h * 0.85, color=COULEURS[cfg], label=N[cfg] if i == 0 else None)
                ax.text(v[cfg] + 1, y, f"{v[cfg]:.0f}", va="center", fontsize=7.5,
                        fontweight="bold" if cfg == best else "normal", color="#1f1e1b")
        ax.set_yticks(range(len(JEUX)), [N[j] for j in JEUX])
        ax.set_title(str(annee), loc="left", fontweight="bold")
        ax.set_xlabel(T["x_v"])
        ax.set_xlim(0, c.cout_vapeur.max() * 1.12)
        ax.grid(axis="x", color="#e5e4de", lw=0.8)
        ax.set_axisbelow(True)
        for s in ("top", "right"):
            ax.spines[s].set_visible(False)
    axes[0].invert_yaxis()  # axes partagés : une seule inversion
    fig.legend(*axes[0].get_legend_handles_labels(), loc="lower center", bbox_to_anchor=(0.5, 0.045), ncol=5,
               frameon=False, fontsize=8.5)
    fig.suptitle(T["titre_r" if reseau else "titre_v"], x=0.01, ha="left", fontweight="bold")
    note = T["note_v"].format(co2=fmt(M.V("co2_ets2"), lang), mw=fmt(M.V("puissance_appelee"), lang))
    fig.text(0.01, 0.01, note if not reseau else note.split(". ")[0] + ". " + T["note_r"], fontsize=7.5, color="#5f5e5a")
    fig.subplots_adjust(left=0.17, right=0.98, top=0.86, bottom=0.25, wspace=0.08)
    return fig


def figure_gaz(d: pd.DataFrame, lang: str = "en") -> plt.Figure:
    N, T = NOMS[lang], TXT[lang]
    g = d[d.famille == "gaz"]
    fig, axes = plt.subplots(1, 2, figsize=(10, 4.4), sharey=True)
    for ax, annee in zip(axes, (2030, 2040)):
        for cfg in ("gaz", "electrique", "hybride"):
            s = g[(g.annee == annee) & (g.config == cfg)].sort_values("gaz")
            ax.plot(s.gaz, s.cout_vapeur, color=COULEURS[cfg], lw=2, marker="o", ms=4, label=N[cfg])
            dy = -5 if cfg == "hybride" else (5 if cfg == "electrique" else 0)
            ax.annotate(N[cfg], (s.gaz.iloc[-1], s.cout_vapeur.iloc[-1]), xytext=(4, dy), textcoords="offset points",
                        fontsize=8, va="center", color="#1f1e1b")
        ax.set_title(str(annee), loc="left", fontweight="bold")
        ax.set_xlabel(T["x_g"])
        ax.set_xlim(12, 80)
        ax.grid(color="#e5e4de", lw=0.8)
        for s in ("top", "right"):
            ax.spines[s].set_visible(False)
    axes[0].set_ylabel(T["y_g"])
    axes[0].set_ylim(0, None)
    axes[1].legend(frameon=False, fontsize=8, loc="upper left")
    fig.suptitle(T["titre_g"], x=0.01, ha="left", fontweight="bold")
    fig.text(0.01, 0.005, T["note_g"], fontsize=7.5, color="#5f5e5a")
    fig.tight_layout(rect=(0, 0.04, 1, 0.97))
    return fig


def main() -> None:
    d = table()
    out = M.ICI / "figures"
    out.mkdir(exist_ok=True)
    for lang in ("fr", "en"):
        for nom, f in (("verdict", figure_verdict), ("gaz", figure_gaz),
                       ("reseau", lambda d, lang: figure_verdict(d, lang, reseau=True))):
            fig = f(d, lang)
            fig.savefig(out / f"{nom}_{lang}.png", dpi=150)
            plt.close(fig)
    print("figures :", sorted(p.name for p in out.glob("*.png")))


if __name__ == "__main__":
    main()
