"""Cas D — les trois figures, en français et en anglais, depuis ``results.json`` → ``figures/``.

1. ``hybridation_{fr,en}.png`` : coût de l'hydrogène des six configurations sans règle, série centrale de chaque jeu,
   2030 et 2040 ;
2. ``regle_{fr,en}.png`` : 2030, ce que coûte la règle de l'hydrogène renouvelable, en corrélation mensuelle puis
   horaire, à 100 % et à la part de RED III (42 %) d'hydrogène renouvelable ;
3. ``sensibilites_{fr,en}.png`` : le surcoût de l'horaire selon le plafond du PPA (1,5, 2, 3 fois la consommation de
   l'électrolyseur), et la valeur de la cavité saline avec les prix publiés et écrêtés à 300 €/MWh.

    python D_electrolyseur/figures.py
"""

from __future__ import annotations

import matplotlib.pyplot as plt
import pandas as pd

import model as M
from pommes_cases.results import read_results

JEUX = ["tyndp2024", "tyndp2026", "etage1_tyndp2026", "fos_sur_mer"]
SANS = ["reformeur", "electrolyseur", "electrolyseur_reservoir", "electrolyseur_cavite", "hybride", "hybride_reservoir"]
REGLE100 = ["electrolyseur", "rfnbo_mensuelle", "rfnbo_horaire", "rfnbo_horaire_cavite", "rfnbo_horaire_sans_clause"]
REGLE42 = ["hybride", "rfnbo_red3_mensuelle", "rfnbo_red3_horaire"]
# Palette catégorielle par défaut (8 slots), validée (scripts/validate_palette.js, mode clair) ; une couleur par
# configuration dans chaque figure, l'électrolyseur sur réseau en bleu dans les deux.
SLOTS = ["#2a78d6", "#eb6834", "#1baf7a", "#eda100", "#e87ba4", "#008300", "#4a3aa7", "#e34948"]
COULEURS_H = dict(zip(["electrolyseur", "reformeur", "electrolyseur_reservoir", "electrolyseur_cavite", "hybride",
                       "hybride_reservoir"], [SLOTS[0], SLOTS[1], SLOTS[3], SLOTS[2], SLOTS[5], SLOTS[4]]))
COULEURS_R = dict(zip(REGLE100 + REGLE42, SLOTS))
NOMS = {
    "fr": {"tyndp2024": "TYNDP 2024", "tyndp2026": "TYNDP 2026 NT+", "etage1_tyndp2026": "POMMES / TYNDP 2026",
           "fos_sur_mer": "fos-sur-mer",
           "reformeur": "reformeur seul", "electrolyseur": "électrolyseur seul (réseau)",
           "electrolyseur_reservoir": "électrolyseur + réservoirs",
           "electrolyseur_cavite": "électrolyseur + cavité saline",
           "hybride": "hybride électrolyseur-reformeur", "hybride_reservoir": "hybride + réservoirs",
           "rfnbo_mensuelle": "RFNBO, corrélation mensuelle", "rfnbo_horaire": "RFNBO, corrélation horaire",
           "rfnbo_horaire_cavite": "RFNBO horaire, avec cavité",
           "rfnbo_horaire_sans_clause": "RFNBO horaire, sans clause de prix bas",
           "rfnbo_red3_mensuelle": "part RED III, mensuelle", "rfnbo_red3_horaire": "part RED III, horaire"},
    "en": {"tyndp2024": "TYNDP 2024", "tyndp2026": "TYNDP 2026 NT+", "etage1_tyndp2026": "POMMES / TYNDP 2026",
           "fos_sur_mer": "fos-sur-mer",
           "reformeur": "reformer only", "electrolyseur": "electrolyser only (grid)",
           "electrolyseur_reservoir": "electrolyser + tanks", "electrolyseur_cavite": "electrolyser + salt cavern",
           "hybride": "electrolyser-reformer hybrid", "hybride_reservoir": "hybrid + tanks",
           "rfnbo_mensuelle": "RFNBO, monthly matching", "rfnbo_horaire": "RFNBO, hourly matching",
           "rfnbo_horaire_cavite": "RFNBO hourly, with cavern",
           "rfnbo_horaire_sans_clause": "RFNBO hourly, no low-price clause",
           "rfnbo_red3_mensuelle": "RED III share, monthly", "rfnbo_red3_horaire": "RED III share, hourly"},
}
TXT = {
    "fr": {"titre_h": "Hydrogène en continu : électrolyseur, stockage ou reformeur ?",
           "titre_r": "2030 : ce que coûte la règle de l'hydrogène renouvelable",
           "x": "coût de l'hydrogène (€/kg)", "p100": "100 % renouvelable", "p42": "part de RED III : 42 % renouvelable",
           "note": "Série centrale de chaque jeu ; gaz et CO₂ du même scénario. Site archétype, 100 MW d'H₂ en ruban. "
                   "Sans tarif de réseau ni subvention. Cas d'école, pas une prévision.",
           "titre_s": "Ce dont dépendent les chiffres : le plafond du PPA et les heures de défaillance",
           "s_plafond": "2030 : surcoût de l'horaire sur le mensuel (€/kg)\nselon le plafond du PPA",
           "plafond": "PPA ≤ {x} × la consommation", "s_cavite": "Valeur de la cavité saline (€/kg)\nprix publiés et écrêtés à 300 €/MWh",
           "publies": "{a}, prix publiés", "plafonnes": "{a}, prix écrêtés", "xs": "€/kg"},
    "en": {"titre_h": "Hydrogen around the clock: electrolyser, storage or reformer?",
           "titre_r": "2030: what the renewable hydrogen rule costs",
           "x": "hydrogen cost (€/kg)", "p100": "100 % renewable", "p42": "RED III share: 42 % renewable",
           "note": "Central series of each set; gas and CO₂ from the same scenario. Archetype site, 100 MW of flat H₂ "
                   "demand. No grid tariff, no subsidy. A textbook case, not a forecast.",
           "titre_s": "What the numbers depend on: the PPA cap and the scarcity hours",
           "s_plafond": "2030: extra cost of hourly over monthly (€/kg)\nby PPA cap",
           "plafond": "PPA ≤ {x} × consumption", "s_cavite": "Value of the salt cavern (€/kg)\npublished prices and capped at 300 €/MWh",
           "publies": "{a}, published prices", "plafonnes": "{a}, capped prices", "xs": "€/kg"},
}


def table(path=None) -> pd.DataFrame:
    return pd.DataFrame(read_results(path or M.ICI / "results.json")["tables"]["sites"])


def _panneau(ax, c: pd.DataFrame, configs: list[str], noms: dict, titre: str, xmax: float, couleurs: dict):
    h = 0.8 / len(configs)
    for i, jeu in enumerate(JEUX):
        v = c[c.jeu == jeu].set_index("config").cout_kg
        best = v.reindex(configs).idxmin()
        for k, cfg in enumerate(configs):
            if cfg not in v:
                continue
            y = i + (k - (len(configs) - 1) / 2) * h
            ax.barh(y, v[cfg], height=h * 0.85, color=couleurs[cfg], label=noms[cfg] if i == 0 else None)
            ax.text(v[cfg] + 0.05, y, f"{v[cfg]:.2f}", va="center", fontsize=7,
                    fontweight="bold" if cfg == best else "normal", color="#1f1e1b")
    ax.set_yticks(range(len(JEUX)), [noms[j] for j in JEUX])
    ax.set_title(titre, loc="left", fontweight="bold")
    ax.set_xlim(0, xmax)
    ax.grid(axis="x", color="#e5e4de", lw=0.8)
    ax.set_axisbelow(True)
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)


def _finir(fig, axes, T, titre, ncol=3):
    axes[0].invert_yaxis()  # axes partagés : une seule inversion
    for ax in axes:
        ax.set_xlabel(T["x"])
    h, l = [], []
    for ax in axes:
        for hh, ll in zip(*ax.get_legend_handles_labels()):
            if ll not in l:
                h.append(hh), l.append(ll)
    fig.legend(h, l, loc="lower center", bbox_to_anchor=(0.5, 0.05), ncol=ncol, frameon=False, fontsize=8.5)
    fig.suptitle(titre, x=0.01, ha="left", fontweight="bold")
    fig.text(0.01, 0.01, T["note"], fontsize=7.5, color="#5f5e5a")
    fig.subplots_adjust(left=0.17, right=0.98, top=0.88, bottom=0.27, wspace=0.08)


def figure_hybridation(d: pd.DataFrame, lang: str = "en") -> plt.Figure:
    N, T = NOMS[lang], TXT[lang]
    c = d[(d.groupe == "central") & d.config.isin(SANS)]
    fig, axes = plt.subplots(1, 2, figsize=(11, 6), sharey=True)
    for ax, annee in zip(axes, (2030, 2040)):
        _panneau(ax, c[c.annee == annee], SANS, N, str(annee), c.cout_kg.max() * 1.15, COULEURS_H)
    _finir(fig, axes, T, T["titre_h"])
    return fig


def figure_regle(d: pd.DataFrame, lang: str = "en") -> plt.Figure:
    N, T = NOMS[lang], TXT[lang]
    c = d[(d.groupe == "central") & (d.annee == 2030)]
    fig, axes = plt.subplots(1, 2, figsize=(11, 6), sharey=True, gridspec_kw={"width_ratios": [1.4, 1]})
    xmax = c[c.config.isin(REGLE100 + REGLE42)].cout_kg.max() * 1.15
    _panneau(axes[0], c, REGLE100, N, T["p100"], xmax, COULEURS_R)
    _panneau(axes[1], c, REGLE42, N, T["p42"], xmax, COULEURS_R)
    _finir(fig, axes, T, T["titre_r"])
    return fig


def surcout_plafond(d: pd.DataFrame) -> pd.DataFrame:
    """2030 : horaire − mensuel (€/kg) par jeu, selon le plafond du PPA (colonnes : 1,5, 2, 3)."""
    c = d[(d.annee == 2030) & (d.config == "rfnbo_horaire") & ((d.groupe == "central") | (d.famille == "ppa_max"))]
    mens = d[(d.groupe == "central") & (d.annee == 2030) & (d.config == "rfnbo_mensuelle")].set_index("jeu").cout_kg
    v = c.pivot_table(index="jeu", columns="ppa_max", values="cout_kg")
    return v.sub(mens, axis=0).reindex(JEUX)


def valeur_cavite(d: pd.DataFrame) -> pd.DataFrame:
    """Valeur de la cavité (électrolyseur seul − électrolyseur avec cavité, €/kg), prix publiés et écrêtés."""
    c = d[d.groupe.isin(["central", "plafonne"]) & d.config.isin(["electrolyseur", "electrolyseur_cavite"])]
    v = c.pivot_table(index=["jeu", "annee", "groupe"], columns="config", values="cout_kg")
    return (v["electrolyseur"] - v["electrolyseur_cavite"]).unstack(["annee", "groupe"]).reindex(JEUX)


def figure_sensibilites(d: pd.DataFrame, lang: str = "en") -> plt.Figure:
    N, T = NOMS[lang], TXT[lang]
    fig, axes = plt.subplots(1, 2, figsize=(11, 6.5))
    for ax, (v, series, titre) in zip(axes, (
            (surcout_plafond(d), [(x, T["plafond"].format(x=f"{x:g}".replace(".", "," if lang == "fr" else ".")))
                                  for x in sorted(surcout_plafond(d).columns)], T["s_plafond"]),
            (valeur_cavite(d), [((a, g), T["publies" if g == "central" else "plafonnes"].format(a=a))
                                for a in (2030, 2040) for g in ("central", "plafonne")], T["s_cavite"]))):
        h = 0.8 / len(series)
        for k, (col, lab) in enumerate(series):
            ys = [i + (k - (len(series) - 1) / 2) * h for i in range(len(JEUX))]
            vals = v[col].to_numpy()
            ax.barh(ys, vals, height=h * 0.85, color=SLOTS[k], label=lab)
            for y, x in zip(ys, vals):
                ax.text(x + 0.02, y, f"{x:.2f}", va="center", fontsize=7, color="#1f1e1b")
        ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.1), ncol=2, fontsize=8, frameon=False)
        ax.set_yticks(range(len(JEUX)), [N[j] for j in JEUX] if ax is axes[0] else [""] * len(JEUX))
        ax.set_title(titre, loc="left", fontweight="bold", fontsize=10)
        ax.invert_yaxis()
        ax.set_xlabel(T["xs"])
        ax.set_xlim(0, v.max().max() * 1.2)
        ax.grid(axis="x", color="#e5e4de", lw=0.8)
        ax.set_axisbelow(True)
        for s in ("top", "right"):
            ax.spines[s].set_visible(False)
    fig.suptitle(T["titre_s"], x=0.01, ha="left", fontweight="bold")
    fig.text(0.01, 0.01, T["note"], fontsize=7.5, color="#5f5e5a")
    fig.subplots_adjust(left=0.17, right=0.98, top=0.86, bottom=0.25, wspace=0.12)
    return fig


def main() -> None:
    d = table()
    out = M.ICI / "figures"
    out.mkdir(exist_ok=True)
    for lang in ("fr", "en"):
        for nom, f in (("hybridation", figure_hybridation), ("regle", figure_regle), ("sensibilites", figure_sensibilites)):
            fig = f(d, lang)
            fig.savefig(out / f"{nom}_{lang}.png", dpi=150)
            plt.close(fig)
    print("figures :", sorted(p.name for p in out.glob("*.png")))


if __name__ == "__main__":
    main()
