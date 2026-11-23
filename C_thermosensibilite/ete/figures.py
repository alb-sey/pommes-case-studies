"""Variante d'été du cas C — les deux figures, en français et en anglais, depuis ``results.json`` → ``figures/``.

1. ``frequence_{fr,en}.png`` : la température moyenne de juin à août des 30 années météo de chaque fenêtre climatique
   (2030, 2035, 2040), contre 1991-2019, 2003 et 2026 ;
2. ``verdict_{fr,en}.png`` : l'été construit (un été comme 2026 dans la France de 2035) — ce qui comble le manque de
   juin à août, le surcoût, et la quinzaine la plus chaude (nucléaire disponible, solde des échanges).

    python C_thermosensibilite/ete/figures.py
"""

from __future__ import annotations

from datetime import date, timedelta

import matplotlib.pyplot as plt
from matplotlib.ticker import FuncFormatter
import numpy as np
import pandas as pd

import model as M
from pommes_cases.results import read_results

# Palette catégorielle par défaut (slots 1-5, validée en mode clair : scripts/validate_palette.js), ordre fixe.
BLEU, ORANGE, AQUA, JAUNE, MAGENTA = "#2a78d6", "#eb6834", "#1baf7a", "#eda100", "#e87ba4"
ENCRE, GRIS = "#1f1e1b", "#8a8984"
COUVRE = (("couvre_exports_en_moins", BLEU), ("couvre_imports_en_plus", ORANGE), ("couvre_gaz", AQUA),
          ("couvre_electrolyse_en_moins", JAUNE), ("couvre_flex", MAGENTA), ("couvre_delestage", ENCRE))
SCEN = ("bride", "bride_clim15", "bride_clim2", "pire")
TXT = {
    "fr": {"titre_f": "Un été comme 2026 est-il dans les 30 années météo du TYNDP ?",
           "x_f": "température moyenne de juin à août (°C, pondérée par la population)",
           "fen": "fenêtre {}", "ref": "1991-2019 (ERA5)", "e03": "2003", "e26": "2026",
           "cpt": "{n03} étés ≥ 2003 · {n26} ≥ 2026", "construit": "été construit",
           "note_f": "30 années simulées par fenêtre (3 modèles climatiques × 10 ans autour de l'année cible, SSP2-4.5), "
                     "PECD v4.2. 2026 : 1991-2019 + 3,6 °C (écart de l'indicateur thermique national, Météo-France). "
                     "Les fenêtres 2030 et 2035 se recouvrent.",
           "titre_v": "Un été comme 2026 dans la France de 2035 : qui comble le nucléaire perdu, et ce que ça coûte",
           "a": "Ce qui comble le manque, juin-août (TWh)", "manque": "manque : nucléaire perdu + demande en plus + hydraulique en moins",
           "b": "Surcoût de l'année (Md€)", "c": "La quinzaine la plus chaude (pire scénario, voisins moyens)",
           "moyens": "voisins au prix moyen", "isolee": "France isolée",
           "couvre_exports_en_moins": "exports en moins", "couvre_imports_en_plus": "imports en plus", "couvre_gaz": "gaz",
           "couvre_electrolyse_en_moins": "électrolyse en moins", "couvre_flex": "stockage et effacements",
           "couvre_delestage": "délestage",
           "bride": "nucléaire bridé", "bride_clim15": "+ clim × 1,5", "bride_clim2": "+ clim × 2", "pire": "+ sécheresse",
           "nuc_ref": "nucléaire disponible, sans bridage", "nuc": "nucléaire disponible, bridé",
           "sol_ref": "exports nets (< 0 : imports), référence", "sol": "exports nets, pire", "gw": "GW", "jours": "jours",
           "note_v": "France 2035 (TYNDP 2026 NT+, parc fixé). Été construit : WS045 réchauffé à l'été 2026. Bridage du nucléaire "
                     "calé sur RTE (été 2026) ; voisins au prix d'années moyennes (ils n'ont pas chaud en même temps) ou France "
                     "isolée. Surcoût : exploitation et puissance manquante au prix d'une TAC, contre le même été sans bridage ni "
                     "clim en plus. Cas d'école, pas une prévision."},
    "en": {"titre_f": "Is a summer like 2026 among the 30 TYNDP weather years?",
           "x_f": "mean June-August temperature (°C, population-weighted)",
           "fen": "{} window", "ref": "1991-2019 (ERA5)", "e03": "2003", "e26": "2026",
           "cpt": "{n03} summers ≥ 2003 · {n26} ≥ 2026", "construit": "constructed summer",
           "note_f": "30 simulated years per window (3 climate models × 10 years around the target year, SSP2-4.5), PECD v4.2. "
                     "2026: 1991-2019 + 3.6 °C (anomaly of the national thermal indicator, Météo-France). The 2030 and 2035 "
                     "windows overlap.",
           "titre_v": "A summer like 2026 in the France of 2035: what replaces the lost nuclear, and what it costs",
           "a": "What fills the gap, June-August (TWh)", "manque": "gap: lost nuclear + extra demand + less hydro",
           "b": "Extra cost of the year (bn€)", "c": "The hottest fortnight (worst scenario, average neighbours)",
           "moyens": "neighbours at average price", "isolee": "France isolated",
           "couvre_exports_en_moins": "fewer exports", "couvre_imports_en_plus": "more imports", "couvre_gaz": "gas",
           "couvre_electrolyse_en_moins": "less electrolysis", "couvre_flex": "storage and demand response",
           "couvre_delestage": "load shedding",
           "bride": "derated nuclear", "bride_clim15": "+ AC × 1.5", "bride_clim2": "+ AC × 2", "pire": "+ drought",
           "nuc_ref": "nuclear available, not derated", "nuc": "nuclear available, derated",
           "sol_ref": "net exports (< 0: imports), reference", "sol": "net exports, worst", "gw": "GW", "jours": "days",
           "note_v": "France 2035 (TYNDP 2026 NT+, fixed fleet). Constructed summer: WS045 warmed to summer 2026. Nuclear derating "
                     "calibrated on RTE (summer 2026); neighbours at the price of average years (not hot at the same time) or France "
                     "isolated. Extra cost: operation and missing capacity at the price of an OCGT, against the same summer without "
                     "derating or extra AC. A textbook case, not a forecast."},
}


def _num(x: float, lang: str, d: int = 1) -> str:
    s = f"{x:.{d}f}"
    return s.replace(".", ",") if lang == "fr" else s


def _fmt(lang: str) -> FuncFormatter:
    return FuncFormatter(lambda v, _: _num(v, lang, 0 if abs(v - round(v)) < 1e-9 else 1))


def _style(ax):
    ax.grid(alpha=0.3)
    ax.spines[["top", "right"]].set_visible(False)


def figure_frequence(res: dict, lang: str) -> plt.Figure:
    t = TXT[lang]
    fr = res["tables"]["frequence"]
    fig, ax = plt.subplots(figsize=(8, 3.6))
    rng = np.random.default_rng(0)
    for i, f in enumerate(fr):
        v = np.array(list(f["etes"].values()))
        ax.scatter(v, i + rng.uniform(-0.12, 0.12, len(v)), s=30, color=BLEU, edgecolor="white", linewidth=0.8, zorder=3)
        ax.annotate(t["cpt"].format(n03=f["n_2003"], n26=f["n_2026"]), (18.0, i + 0.3), fontsize=8, color=ENCRE)
    i35 = [f["fenetre"] for f in fr].index(2035)
    ax.scatter([M.SEUIL_2026], [i35], s=60, facecolor="white", edgecolor=ORANGE, linewidth=2, zorder=4)
    ax.annotate(t["construit"], (M.SEUIL_2026, i35), xytext=(6, -12), textcoords="offset points", fontsize=8, color=ENCRE)
    for x, lab, ls in ((M.V("era5_jja_ref"), t["ref"], ":"), (M.SEUIL_2003, t["e03"], "--"), (M.SEUIL_2026, t["e26"], "-")):
        ax.axvline(x, color=GRIS, ls=ls, lw=1.2, zorder=1)
        ax.annotate(lab, (x, len(fr) - 0.45), xytext=(3, 0), textcoords="offset points", fontsize=8, color=ENCRE)
    ax.set_yticks(range(len(fr)), [t["fen"].format(f["fenetre"]) for f in fr])
    ax.set_ylim(-0.5, len(fr) - 0.3)
    ax.set_xlabel(t["x_f"])
    ax.set_title(t["titre_f"], loc="left", fontsize=12)
    _style(ax)
    fig.text(0.01, 0.005, t["note_f"], fontsize=7, color="#5f5e5a", wrap=True)
    fig.tight_layout(rect=(0, 0.08, 1, 1))
    return fig


def figure_verdict(res: dict, lang: str) -> plt.Figure:
    t = TXT[lang]
    d = pd.DataFrame(res["tables"]["ans"])
    d = d[(d.ws == M.CONSTRUIT) & (d.invest == "aucun")].copy()
    d["couvre_flex"] = d.couvre_stockage + d.couvre_effacement
    d["manque"] = d.couvre_nucleaire_perdu + d.couvre_demande_en_plus + d.couvre_hydraulique_en_moins
    fig = plt.figure(figsize=(12, 7.6))
    gs = fig.add_gridspec(2, 2, width_ratios=(1.5, 1), height_ratios=(1.25, 1), hspace=0.75)
    ax, bx, cx = fig.add_subplot(gs[0, 0]), fig.add_subplot(gs[0, 1]), fig.add_subplot(gs[1, :])
    # A : ce qui comble le manque
    lignes = [(v, s) for v in ("moyens", "isolee") for s in SCEN]
    y = np.arange(len(lignes))[::-1] + np.array([0.5 if v == "moyens" else 0 for v, _ in lignes])
    for (v, s), yy in zip(lignes, y):
        r = d[(d.voisins == v) & (d.scenario == s)].iloc[0]
        pos = neg = 0.0
        for col, coul in COUVRE:
            x = float(r[col])
            if abs(x) < 1e-3:
                continue
            g = pos if x > 0 else neg
            ax.barh(yy, x, left=g, height=0.7, color=coul, edgecolor="white", linewidth=1,
                    hatch="////" if col == "couvre_delestage" else None, label=t[col])
            pos, neg = (pos + x, neg) if x > 0 else (pos, neg + x)
        ax.plot([r.manque] * 2, [yy - 0.42, yy + 0.42], color=ENCRE, lw=2, zorder=4)
    ax.set_yticks(y, [f"{t[s]}" for _, s in lignes], fontsize=8)
    for v, yy in (("moyens", y[0] + 0.62), ("isolee", y[len(SCEN)] + 0.62)):
        ax.annotate(t[v], (0, yy), fontsize=8.5, fontweight="bold", color=ENCRE, va="center")
    ax.axvline(0, color=ENCRE, lw=0.8)
    ax.set_ylim(y.min() - 0.6, y.max() + 0.95)
    h, lab = ax.get_legend_handles_labels()
    u = dict(zip(lab, h))
    u[t["manque"]] = plt.Line2D([], [], color=ENCRE, lw=2)
    ax.legend(u.values(), u.keys(), frameon=False, fontsize=7.5, loc="upper center", bbox_to_anchor=(0.45, -0.1), ncol=3)
    ax.xaxis.set_major_formatter(_fmt(lang))
    ax.set_title(t["a"], loc="left", fontsize=10)
    _style(ax)
    # B : surcoût
    w = 0.38
    for k, (v, coul) in enumerate((("moyens", BLEU), ("isolee", ORANGE))):
        s = d[d.voisins == v].set_index("scenario").loc[list(SCEN)]
        yy = np.arange(len(SCEN))[::-1] + (w / 2 if k == 0 else -w / 2)
        bx.barh(yy, s.surcout_meur / 1000, height=w, color=coul, edgecolor="white", label=t[v])
        for a, b in zip(yy, s.surcout_meur / 1000):
            bx.annotate(_num(b, lang), (b, a), xytext=(3, 0), textcoords="offset points", va="center", fontsize=7.5)
    bx.set_yticks(np.arange(len(SCEN))[::-1], [t[s] for s in SCEN], fontsize=8)
    bx.legend(frameon=False, fontsize=7.5, loc="upper center", bbox_to_anchor=(0.5, -0.1), ncol=2)
    bx.set_xlim(0, d.surcout_meur.max() / 1000 * 1.15)
    bx.xaxis.set_major_formatter(_fmt(lang))
    bx.set_title(t["b"], loc="left", fontsize=10)
    _style(bx)
    # C : la quinzaine la plus chaude
    ext = {e["cle"]: e for e in res["tables"]["extraits"]}
    ref, pire = ext[f"{M.CONSTRUIT}|reference|aucun|moyens"], ext[f"{M.CONSTRUIT}|pire|aucun|moyens"]
    x = (pire["debut"] + np.arange(len(pire["prix"]))) / 24
    jours = np.arange(np.ceil(x[0]), x[-1], 2)
    sol = lambda e: np.array(e["export"]) - np.array(e["import"])  # noqa: E731
    cx.plot(x, ref["nucleaire_dispo"], color=BLEU, ls="--", lw=1.5, label=t["nuc_ref"])
    cx.plot(x, pire["nucleaire_dispo"], color=BLEU, lw=2, label=t["nuc"])
    cx.plot(x, sol(ref), color=ORANGE, ls="--", lw=1.2, label=t["sol_ref"])
    cx.plot(x, sol(pire), color=ORANGE, lw=1.6, label=t["sol"])
    cx.axhline(0, color=ENCRE, lw=0.8)
    cx.set_xticks(jours, [(date(2035, 1, 1) + timedelta(days=int(j))).strftime("%d/%m") for j in jours])
    cx.set_ylabel(t["gw"])
    cx.legend(frameon=False, fontsize=7.5, ncol=4, loc="upper center", bbox_to_anchor=(0.5, -0.12))
    cx.set_title(t["c"], loc="left", fontsize=10)
    _style(cx)
    fig.suptitle(t["titre_v"], x=0.01, ha="left", fontsize=12)
    fig.text(0.01, 0.005, t["note_v"], fontsize=7, color="#5f5e5a", wrap=True)
    fig.subplots_adjust(left=0.11, right=0.98, top=0.9, bottom=0.14, wspace=0.3)
    return fig


def main() -> None:
    res = read_results(M.ICI / "results.json")
    out = M.ICI / "figures"
    out.mkdir(exist_ok=True)
    for lang in ("fr", "en"):
        for nom, f in (("frequence", figure_frequence), ("verdict", figure_verdict)):
            fig = f(res, lang)
            fig.savefig(out / f"{nom}_{lang}.png", dpi=160)
            plt.close(fig)
    print(sorted(p.name for p in out.glob("*.png")))


if __name__ == "__main__":
    main()
