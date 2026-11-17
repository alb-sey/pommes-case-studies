"""Cas B — les deux figures, en français et en anglais, depuis ``results.json`` → ``figures/``.

1. ``gain_{fr,en}.png`` : ce que le pilotage fait gagner à une voiture sous chaque série de prix publiée (2030, 2040),
   contre les deux références (recharge à l'arrivée, profil Fixed du TYNDP) ;
2. ``heures_{fr,en}.png`` : la France de 2035, de 0 à 33 millions de voitures : les heures sous 10 €/MWh, et le gain du
   pilotage par voiture (valeur pour le système, économie sur la facture) contre chaque référence.

    python B_ve_pilotes/figures.py
"""

from __future__ import annotations

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

import model as M
from pommes_cases.results import read_results

JEUX = ["tyndp2024", "tyndp2026", "etage1_tyndp2026", "fos_sur_mer"]
# Palette catégorielle par défaut (slots 1-5), validée en mode clair ; ordre fixe.
COULEURS = {"tyndp2024": "#2a78d6", "tyndp2026": "#eb6834", "etage1_tyndp2026": "#1baf7a", "fos_sur_mer": "#eda100",
            "arrivee": "#e87ba4", "tyndp": "#eb6834", "pilotee": "#2a78d6"}
NOMS = {"fr": {"tyndp2024": "TYNDP 2024", "tyndp2026": "TYNDP 2026 NT+", "etage1_tyndp2026": "POMMES / TYNDP 2026",
               "fos_sur_mer": "fos-sur-mer"},
        "en": {"tyndp2024": "TYNDP 2024", "tyndp2026": "TYNDP 2026 NT+", "etage1_tyndp2026": "POMMES / TYNDP 2026",
               "fos_sur_mer": "fos-sur-mer"}}
TXT = {
    "fr": {"titre_g": "Ce que le pilotage fait gagner à une voiture, face aux prix publiés",
           "x_g": "gain du pilotage (€ par voiture et par an)",
           "ref_arrivee": "contre la recharge à l'arrivée", "ref_tyndp": "contre le profil Fixed du TYNDP",
           "note_g": "Recharge pilotée contre deux recharges non pilotées de même énergie ({kwh:.0f} kWh/an), voiture preneuse de "
                     "prix.\nGros points : série centrale. Énergie seule, sans tarif de réseau. Cas d'école, pas une prévision.",
           "titre_h": "La France de 2035 : quand la flotte grandit, les heures bon marché fondent",
           "x_h": "voitures électriques (millions)", "y_h1": "heures sous 10 €/MWh", "y_h2": "€ par voiture et par an",
           "arrivee": "recharge à l'arrivée", "tyndp": "profil Fixed du TYNDP", "pilotee": "recharge pilotée",
           "systeme": "valeur pour le système", "facture": "économie sur la facture", "contre": "contre",
           "sans": "sans VE", "flotte": "flotte du TYNDP",
           "hors": "hors défaillance évitée",
           "note_h": "Parc TYNDP 2026 NT+ 2035, 3 années météo publiées (moyenne), voisins au prix horaire du TYNDP. Contre la "
                     "recharge à l'arrivée,\nla défaillance évitée (3 000 €/MWh) ajoute {d1:.0f} € par voiture à 16,6 millions, "
                     "{d2:.0f} € à {m2:.0f} millions."},
    "en": {"titre_g": "What smart charging earns a car, facing the published prices",
           "x_g": "smart-charging gain (€ per car per year)",
           "ref_arrivee": "against charging on arrival", "ref_tyndp": "against the TYNDP Fixed profile",
           "note_g": "Smart charging against two unmanaged patterns of the same energy ({kwh:,.0f} kWh/yr), price-taking car.\n"
                     "Large dots: central series. Energy only, no grid tariff. A textbook case, not a forecast.",
           "titre_h": "France in 2035: as the fleet grows, the cheap hours melt away",
           "x_h": "electric cars (millions)", "y_h1": "hours below 10 €/MWh", "y_h2": "€ per car per year",
           "arrivee": "charging on arrival", "tyndp": "TYNDP Fixed profile", "pilotee": "smart charging",
           "systeme": "value for the system", "facture": "bill saving", "contre": "against",
           "sans": "no EVs", "flotte": "TYNDP fleet",
           "hors": "without avoided load shedding",
           "note_h": "TYNDP 2026 NT+ 2035 fleet, 3 published weather years (mean), neighbours at the TYNDP hourly price. Against "
                     "charging on arrival,\navoided load shedding (3,000 €/MWh) adds {d1:.0f} € per car at 16.6 million, "
                     "{d2:.0f} € at {m2:.0f} million."},
}


def figure_gain(res: dict, lang: str) -> plt.Figure:
    t, n = TXT[lang], NOMS[lang]
    d = pd.DataFrame(res["tables"]["prix"])
    fig, axs = plt.subplots(1, 2, figsize=(9, 3.8), sharex=True)
    for ax, annee in zip(axs, (2030, 2040)):
        for i, j in enumerate(JEUX):
            s = d[(d.annee == annee) & (d.jeu == j)]
            for k, (r, plein) in enumerate((("arrivee", True), ("tyndp", False))):
                y = i + (0.18 if plein else -0.18) + (np.arange(len(s)) % 5 - 2) * 0.03
                ax.scatter(s[f"gain_{r}"], y, s=np.where(s.central, 60, 14), alpha=0.8, lw=0.9,
                           color=COULEURS[j] if plein else "none", edgecolor="white" if plein else COULEURS[j],
                           label=t[f"ref_{r}"] if (i == 0 and annee == 2030) else None)
        ax.set_yticks(range(len(JEUX)), [n[j] for j in JEUX] if annee == 2030 else [""] * len(JEUX))
        ax.set_title(str(annee), loc="left", fontsize=11)
        ax.set_xlabel(t["x_g"])
        ax.grid(axis="x", alpha=0.3)
        ax.spines[["top", "right"]].set_visible(False)
    leg = axs[0].legend(frameon=False, fontsize=7.5, loc="lower right")
    for h in leg.legend_handles:
        h.set_edgecolor("#5f5e5a")
    fig.suptitle(t["titre_g"], x=0.01, ha="left", fontsize=12)
    fig.text(0.01, 0.005, t["note_g"].format(kwh=res["meta"]["flotte"]["energie_kwh"]), fontsize=7, color="#5f5e5a")
    fig.tight_layout(rect=(0, 0.07, 1, 1))
    return fig


def figure_heures(res: dict, lang: str) -> plt.Figure:
    t = TXT[lang]
    d = pd.DataFrame(res["tables"]["france"])
    d = d[d.pente == res["meta"]["pente"]]
    cols = ["heures_prix_bas"] + [f"{k}_{r}" for r in M.REFERENCES for k in ("gain", "economie_facture", "defaillance_evitee")]
    d = d.assign(**{c: d[c].astype(float) for c in cols})
    m = d.groupby(["millions", "recharge"])[cols].mean().reset_index()
    fig, axs = plt.subplots(1, 2, figsize=(9.5, 3.8))
    zero = m[m.millions == 0]
    for r in ("arrivee", "tyndp", "pilotee"):
        s = pd.concat([zero, m[(m.millions > 0) & (m.recharge == r)]]).sort_values("millions")
        axs[0].plot(s.millions, s.heures_prix_bas, "o-", color=COULEURS[r], label=t[r])
    axs[0].annotate(t["sans"], (0, zero.heures_prix_bas.iloc[0]), textcoords="offset points", xytext=(6, 4), fontsize=8)
    p = m[(m.recharge == "pilotee") & (m.millions > 0)]
    axs[1].plot(p.millions, p.gain_tyndp, "o-", color=COULEURS["tyndp"], label=f"{t['systeme']}, {t['contre']} {t['tyndp']}")
    axs[1].plot(p.millions, p.economie_facture_tyndp, "s--", color=COULEURS["tyndp"], ms=4,
                label=f"{t['facture']}, {t['contre']} {t['tyndp']}")
    axs[1].plot(p.millions, p.gain_arrivee - p.defaillance_evitee_arrivee, "o-", color=COULEURS["arrivee"],
                label=f"{t['systeme']}, {t['contre']} {t['arrivee']}, {t['hors']}")
    axs[1].set_ylim(0, None)
    dv = p.set_index("millions").defaillance_evitee_arrivee
    for ax, y in zip(axs, (t["y_h1"], t["y_h2"])):
        ax.axvline(16.6, color="#5f5e5a", lw=0.8, ls=":")
        ax.set_xlabel(t["x_h"])
        ax.set_ylabel(y)
        ax.grid(alpha=0.3)
        ax.spines[["top", "right"]].set_visible(False)
    axs[0].legend(frameon=False, fontsize=7.5)
    axs[1].legend(frameon=False, fontsize=6.5, loc="center left")
    fig.suptitle(t["titre_h"], x=0.01, ha="left", fontsize=12)
    fig.text(0.01, 0.005, t["note_h"].format(d1=dv.get(16.6, float("nan")), d2=dv.iloc[-1], m2=dv.index[-1]),
             fontsize=7, color="#5f5e5a")
    fig.tight_layout(rect=(0, 0.06, 1, 1))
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
