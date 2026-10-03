"""Les deux figures des posts, en français et en anglais, au millésime imprimé.

* `valeur_stockage` (post 1) — à gauche, la valeur de la cavité sous obligation de 100 % selon le CAPEX de
  l'électrolyseur, pour trois prix du gaz ; à droite, la même valeur sans obligation et avec, aux trois CAPEX
  résolus par la modélisation pommes ;
* `non_hybridation` (post 2) — à gauche, le surcoût de l'obligation selon la part électrolytique imposée, avec
  et sans cavité ; à droite, le coût de chaque tonne de CO2 évitée, marche par marche.

Points : modélisation pommes (moyenne des 11 années). Courbes : modèle réduit (`grille.py`), qui la redonne aux
points résolus. Usage : `python figures.py` → `figures/figure_<nom>_<fr|en>.png` (fond opaque).
"""
from __future__ import annotations

import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

import analyse  # noqa: E402
import fos_case as fc  # noqa: E402

FIG = fc.ICI / "figures"
# Style des posts (charte « mines », police Roboto) s'il est là ; sinon le style par défaut de matplotlib.
sys.path.insert(0, str(Path.home() / "Documents/Communication/Linkedin/linkedinposts"))
try:
    import style_commun as style
    style.use("mines")
    INK, INK2, MUTED, SURFACE = style.INK, style.INK2, style.MUTED, style.SURFACE
    dress = style.dress
except ImportError:                                           # hors du Mac de Robin
    style = None
    INK, INK2, MUTED, SURFACE = "#0E3658", "#3D4F63", "#9D9D9D", "#FFFFFF"

    def dress(ax):
        for s in ("top", "right"):
            ax.spines[s].set_visible(False)
        ax.grid(ls=":", lw=0.4, color="#D8D8D8")
        ax.set_axisbelow(True)

#: Prix du gaz : une grandeur ordonnée → une seule teinte, du clair au foncé (étiquetée en direct).
COUL_GAZ = {15: "#5DA9DE", 30: "#005E9E", 65: "#0B2E4F"}
#: Avec / sans cavité (palette validée : écart CVD ≥ 23, contraste ≥ 3:1).
COUL_CAV = {True: "#005E9E", False: "#C77F00"}

MILLESIME = {
    "fr": ("Fos-sur-Mer sans aciérie : 83,5 kt/an d'hydrogène (raffinage, méthanol) ; cavité saline de Manosque, "
           "plafond 200 GWh. Parc électrique européen 2030,\nmoyenne de 11 années climatiques (1983-2014) ; taxe "
           "carbone 100 €/t. Modélisation POMMES, PERSEE, MINES Paris - PSL (2026). Prix de l'électricité : "
           "T. Knibiehly (thèse, PERSEE)."),
    "en": ("Fos-sur-Mer without the steel plant: 83.5 kt/yr of hydrogen (refining, methanol); Manosque salt cavern, "
           "capped at 200 GWh. 2030 European power system,\naverage of 11 weather years (1983-2014); carbon tax "
           "€100/t. POMMES modelling, PERSEE, MINES Paris - PSL (2026). Electricity prices: T. Knibiehly "
           "(PhD, PERSEE)."),
}


def _fmt(x: float, lang: str, n: int = 2) -> str:
    s = f"{x:,.{n}f}"
    return s.replace(",", " ").replace(".", ",") if lang == "fr" else s


def _cadre(fig, ax_titre, titre: str, lang: str, note: str) -> None:
    fig.text(0.012, 0.975, titre, fontsize=15, color=INK, weight="bold", va="top")
    fig.text(0.012, 0.915, MILLESIME[lang], fontsize=8.6, color=INK2, va="top", linespacing=1.45)
    fig.text(0.012, 0.012, note, fontsize=8.0, color=INK2, va="bottom", linespacing=1.45)


# ============================================================================================ post 1
T1 = {
    "fr": dict(
        titre="La valeur d'un stockage d'hydrogène dépend du coût de l'électrolyseur, et autant du prix du gaz",
        g_titre="Sous obligation de 100 % d'électrolyse", d_titre="Sans obligation, le reformeur suffit comme flexibilité",
        x="CAPEX de l'électrolyseur (€/kW électrique)", y="valeur de la cavité (€ par kg d'hydrogène servi)",
        gaz="gaz {g} €/MWh", pommes="points : modélisation POMMES\ncourbes : modèle réduit\nbande : 11 années (gaz 30)",
        sans="sans obligation", avec="obligation 100 %", capex="{c} €/kW",
        note=("Valeur = coût annuel du hub sans cavité − coût avec cavité (cavité et canalisation de 110 km payées), "
              "par kg d'hydrogène servi. Le prix du gaz n'agit qu'à travers les prix\nhoraires de l'électricité "
              "européenne : il en fixe l'écart entre heures creuses et heures chères. Rendement 68 % (courbes) ; "
              "65, 71 et 68 % aux trois points (417, 1 000, 1 350 €/kW)."),
        lab="{v} €/kg\n{p} % du coût", trait="trait : étendue des 11 années"),
    "en": dict(
        titre="The value of hydrogen storage depends on the electrolyser's cost, and just as much on the gas price",
        g_titre="Under a 100% electrolysis mandate", d_titre="No mandate: the reformer is flexibility enough",
        x="Electrolyser CAPEX (€/kW electric)", y="value of the cavern (€ per kg of hydrogen served)",
        gaz="gas €{g}/MWh", pommes="dots: POMMES modelling\ncurves: reduced model\nband: 11 weather years (gas 30)",
        sans="no mandate", avec="100% mandate", capex="€{c}/kW",
        note=("Value = annual cost of the hub without the cavern − with it (cavern and 110 km pipeline paid for), per "
              "kg of hydrogen served. Gas prices act only through European hourly\nelectricity prices: they set the "
              "gap between cheap and expensive hours. Efficiency 68% (curves); 65, 71 and 68% at the three dots "
              "(417, 1,000, 1,350 €/kW)."),
        lab="€{v}/kg\n{p}% of cost", trait="whisker: range over 11 years"),
}


def figure_valeur_stockage(lang: str) -> Path:
    t = T1[lang]
    V = analyse.valeur_pommes()
    G = analyse.grille("stockage")
    G = G[(G.demande_kt == round(fc.kt_par_an(fc.DEMANDE_FOS_MW), 2)) & (G.volume_max_gwh == 200)]
    fig = plt.figure(figsize=(13.5, 6.6), facecolor=SURFACE)
    gs = fig.add_gridspec(1, 2, width_ratios=[2.15, 1], left=0.065, right=0.985, top=0.76, bottom=0.17, wspace=0.22)
    ax, bx = fig.add_subplot(gs[0]), fig.add_subplot(gs[1])

    y_etiq = -1.0                                              # étiquettes empilées, sans chevauchement
    for g in fc.GAZ:
        p = V[(V.obligation == 1) & (V.demande_europe == 1000) & (V.gaz_eur_mwh == g)]
        p = p.groupby("capex_eur_kw").valeur_eur_kg.mean()
        ax.scatter(p.index, p.values, s=58, facecolor=SURFACE, edgecolor=COUL_GAZ[g], lw=2, zorder=5)
        s = G[G.gaz == g].groupby("capex").valeur_eur_par_kg.agg(["mean", "min", "max"])
        if s.empty:
            continue
        if g == 30:
            ax.fill_between(s.index, s["min"], s["max"], color=COUL_GAZ[g], alpha=0.12, lw=0)
        ax.plot(s.index, s["mean"], color=COUL_GAZ[g], lw=2.2)
        y_etiq = max(s["mean"].iloc[-1], 0.07, y_etiq + 0.14)
        ax.text(s.index[-1] + 25, y_etiq, t["gaz"].format(g=g), color=INK, fontsize=9.5,
                va="center", ha="left", weight="bold")
    # étiquette du point central
    c = V[(V.obligation == 1) & (V.demande_europe == 1000) & (V.gaz_eur_mwh == 30) & (V.capex_eur_kw == 1350)]
    v, pc = c.valeur_eur_kg.mean(), 100 * c.part_cout.mean()
    ax.annotate(t["lab"].format(v=_fmt(v, lang), p=_fmt(pc, lang, 0)), (1350, v), (1480, v + 0.55), fontsize=9.2,
                color=INK, ha="left", arrowprops=dict(arrowstyle="-", color=INK2, lw=0.8))
    c4 = V[(V.obligation == 1) & (V.demande_europe == 1000) & (V.gaz_eur_mwh == 30) & (V.capex_eur_kw == 417)]
    v4, p4 = c4.valeur_eur_kg.mean(), 100 * c4.part_cout.mean()
    ax.annotate(t["lab"].format(v=_fmt(v4, lang), p=_fmt(p4, lang, 0)), (417, v4), (560, v4 + 0.45), fontsize=9.2,
                color=INK, ha="left", arrowprops=dict(arrowstyle="-", color=INK2, lw=0.8))
    ax.text(0.99, 0.97, t["pommes"], transform=ax.transAxes, fontsize=8.6, color=INK2, ha="right", va="top",
            linespacing=1.4)
    dress(ax)
    ax.set_xlim(150, 2280)
    ax.set_ylim(0, None)
    ax.set_xlabel(t["x"], fontsize=10, color=INK)
    ax.set_ylabel(t["y"], fontsize=10, color=INK)
    ax.set_title(t["g_titre"], fontsize=12, color=INK, loc="left", weight="bold")

    # à droite : sans obligation contre obligation 100 %, gaz 30, trois CAPEX (pommes)
    niv = list(fc.NIVEAUX)
    x = np.arange(len(niv))
    for k, (ob, lab, col) in enumerate(((0.0, t["sans"], "#9D9D9D"), (1.0, t["avec"], COUL_GAZ[30]))):
        s = V[(V.obligation == ob) & (V.gaz_eur_mwh == 30) & (V.demande_europe == 1000)]
        m = [s[s.niveau_capex == n].valeur_eur_kg.mean() for n in niv]
        lo = [s[s.niveau_capex == n].valeur_eur_kg.min() for n in niv]
        hi = [s[s.niveau_capex == n].valeur_eur_kg.max() for n in niv]
        xs = x + (k - 0.5) * 0.38
        bx.bar(xs, m, width=0.36, color=col, label=lab)
        bx.errorbar(xs, m, yerr=[np.subtract(m, lo), np.subtract(hi, m)], fmt="none", ecolor=INK2, lw=0.9, capsize=2.5)
        for xi, mi, hii in zip(xs, m, hi):
            bx.text(xi, hii + 0.04, _fmt(max(mi, 0.0), lang), ha="center", va="bottom", fontsize=8.8, color=INK)
    bx.set_ylim(0, bx.get_ylim()[1] * 1.12)
    bx.set_xticks(x, [t["capex"].format(c=_fmt(fc.NIVEAUX[n][0], lang, 0)) for n in niv], fontsize=9.5)
    dress(bx)
    leg = bx.legend(frameon=False, fontsize=9, loc="upper right", title=t["trait"], title_fontsize=8.6)
    leg.get_title().set_color(INK2)
    bx.set_title(t["d_titre"], fontsize=12, color=INK, loc="left", weight="bold")
    bx.set_ylabel(t["y"], fontsize=9, color=INK2)

    _cadre(fig, ax, t["titre"], lang, t["note"])
    FIG.mkdir(exist_ok=True)
    out = FIG / f"figure_valeur_stockage_{lang}.png"
    fig.savefig(out, dpi=170, facecolor=SURFACE)
    plt.close(fig)
    return out


# ============================================================================================ post 2
T2 = {
    "fr": dict(
        titre="Se passer du reformeur au gaz : les dernières tonnes de CO₂ coûtent le plus, et le stockage les rend moins chères",
        g_titre="Surcoût de l'obligation, hors taxe carbone", d_titre="Coût de chaque marche d'obligation",
        x="part électrolytique imposée de l'hydrogène servi", y="surcoût par rapport au hub libre (M€/an)",
        y2="€ par tonne de CO₂ évitée", avec="avec cavité", sans="sans cavité",
        reformeur="plus de\nreformeur", chlore="le chlore\naussi", pommes="points : modélisation POMMES ; courbes : modèle réduit ;\n"
        "moyenne de 11 années climatiques",
        note=("Électrolyseur à 1 350 €/kW, gaz 30 €/MWh. Hub libre : l'optimum sans obligation (le reformeur "
              "existant fait presque tout ; l'électrolyse n'entre que 3 années sur 11). Surcoût hors taxe : la taxe carbone,\n"
              "un transfert, est retirée. Le chlore coproduit par KEM ONE (43 MW, 13,5 % de l'hydrogène) n'émet "
              "rien mais compte comme non électrolytique : à 86,5 %, le reformeur ne tourne (presque) plus ; au-delà, "
              "on remplace le chlore."),
        marche="{a} à {b} %", rien="n'évite\nrien",
        fin="+{a} à {b}\nM€/an\npour moins\nde {e} kt"),
    "en": dict(
        titre="Doing without the gas reformer: the last tonnes of CO₂ cost the most, and storage makes them cheaper",
        g_titre="Extra cost of the mandate, excluding carbon tax", d_titre="Cost of each step of the mandate",
        x="mandated electrolytic share of hydrogen served", y="extra cost vs the unconstrained hub (€m/yr)",
        y2="€ per tonne of CO₂ avoided", avec="with cavern", sans="without cavern",
        reformeur="no more\nreformer", chlore="chlorine\ntoo", pommes="dots: POMMES modelling; curves: reduced model;\naverage of 11 weather years",
        note=("Electrolyser at €1,350/kW, gas €30/MWh. Unconstrained hub: the optimum with no mandate (the existing "
              "reformer does almost everything; electrolysis is built in 3 years out of 11). Extra cost excluding tax: the carbon\ntax, "
              "a transfer, is removed. Chlorine co-produced by KEM ONE (43 MW, 13.5% of the hydrogen) emits "
              "nothing but counts as non-electrolytic: at 86.5% the reformer (almost) no longer runs; beyond, chlorine "
              "is replaced."),
        marche="{a} to {b}%", rien="avoids\nnothing",
        fin="+€{a}-{b}m\na year\nfor less\nthan {e} kt"),
}


def figure_non_hybridation(lang: str, niveau: str = "rte_ref", gaz: int = 30) -> Path:
    t = T2[lang]
    O = analyse.obligation_pommes()
    O = O[O.niveau_capex == niveau]
    G = analyse.obligation_reduit()
    G = G[(G.niveau_capex == niveau) & (G.gaz == gaz)]
    fig = plt.figure(figsize=(13.5, 6.6), facecolor=SURFACE)
    gs = fig.add_gridspec(1, 2, width_ratios=[1.5, 1], left=0.065, right=0.985, top=0.76, bottom=0.17, wspace=0.2)
    ax, bx = fig.add_subplot(gs[0]), fig.add_subplot(gs[1])
    for cav in (False, True):
        s = G[G.avec_cavite == cav].groupby("obligation").surcout_hors_taxe_meur_an.agg(["mean", "min", "max"])
        ax.plot(100 * s.index, s["mean"], color=COUL_CAV[cav], lw=2.2)
        ax.text(101.5, s["mean"].iloc[-1], t["avec" if cav else "sans"], color=INK, fontsize=9.5, va="center",
                weight="bold")
        p = O[O.avec_cavite == cav].groupby("obligation").surcout_hors_taxe_meur_an.mean()
        ax.scatter(100 * p.index, p.values, s=52, facecolor=SURFACE, edgecolor=COUL_CAV[cav], lw=2, zorder=5)
    sr = 100 * (1 - fc.CHLORE_MW / fc.DEMANDE_FOS_MW)
    # la dernière marche : remplacer le chlore, qui n'émettait rien
    m = G.groupby(["avec_cavite", "obligation"])[["surcout_hors_taxe_meur_an", "evite_kt"]].mean()
    f_sr = round(sr / 100, 4)
    dc = [m.loc[(c, 1.0), "surcout_hors_taxe_meur_an"] - m.loc[(c, f_sr), "surcout_hors_taxe_meur_an"] for c in (False, True)]
    de = [m.loc[(c, 1.0), "evite_kt"] - m.loc[(c, f_sr), "evite_kt"] for c in (False, True)]
    ax.text(93.2, 0.5 * (m.loc[(True, f_sr), "surcout_hors_taxe_meur_an"] + 25), t["fin"].format(
        a=_fmt(min(dc), lang, 0), b=_fmt(max(dc), lang, 0), e=_fmt(max(de), lang, 0)), fontsize=8.6, color=INK,
        ha="center", va="center", linespacing=1.35)
    for xv, lab in ((sr, t["reformeur"]), (100, t["chlore"])):
        ax.axvline(xv, color=MUTED, lw=0.8, ls="--", zorder=1)
        ax.text(xv - 1, ax.get_ylim()[1] * 0.02 + 2, lab, fontsize=8.6, color=INK2, ha="right", va="bottom")
    ax.text(0.01, 0.97, t["pommes"], transform=ax.transAxes, fontsize=8.6, color=INK2, va="top")
    dress(ax)
    ax.set_xlim(0, 112)
    ax.set_ylim(0, None)
    ax.set_xlabel(t["x"] + " (%)", fontsize=10, color=INK)
    ax.set_ylabel(t["y"], fontsize=10, color=INK)
    ax.set_title(t["g_titre"], fontsize=12, color=INK, loc="left", weight="bold")

    # à droite : coût marginal des marches, jusqu'à « plus de reformeur »
    M = analyse.marches(G, ["avec_cavite"])
    bornes = [0.0, 0.3, 0.45, 0.6, 0.75, round(1 - fc.CHLORE_MW / fc.DEMANDE_FOS_MW, 4)]
    x = np.arange(len(bornes) - 1)
    for k, cav in enumerate((False, True)):
        m = M[M.avec_cavite == cav].set_index("obligation")
        vals = []
        for a, b in zip(bornes[:-1], bornes[1:]):
            dc = m.loc[b, "surcout_hors_taxe_meur_an"] - m.loc[a, "surcout_hors_taxe_meur_an"]
            de = m.loc[b, "evite_kt"] - m.loc[a, "evite_kt"]
            vals.append(dc * 1e3 / de)
        xs = x + (k - 0.5) * 0.38
        bx.bar(xs, vals, width=0.36, color=COUL_CAV[cav], label=t["avec" if cav else "sans"])
        for xi, vi in zip(xs, vals):
            bx.text(xi, vi + 6, _fmt(vi, lang, 0), ha="center", va="bottom", fontsize=8.4, color=INK)
    bx.set_xticks(x, [t["marche"].format(a=_fmt(100 * a, lang, 0), b=_fmt(100 * b, lang, 0 if abs(100 * b - round(100 * b)) < 1e-6 else 1))
                      for a, b in zip(bornes[:-1], bornes[1:])], fontsize=8.8)
    dress(bx)
    bx.legend(frameon=False, fontsize=9, loc="upper left")
    bx.set_ylabel(t["y2"], fontsize=10, color=INK)
    bx.set_title(t["d_titre"], fontsize=12, color=INK, loc="left", weight="bold")

    _cadre(fig, ax, t["titre"], lang, t["note"])
    FIG.mkdir(exist_ok=True)
    out = FIG / f"figure_non_hybridation_{lang}.png"
    fig.savefig(out, dpi=170, facecolor=SURFACE)
    plt.close(fig)
    return out


def main() -> None:
    for lang in ("fr", "en"):
        for f in (figure_valeur_stockage, figure_non_hybridation):
            try:
                print(f(lang))
            except FileNotFoundError as e:
                print(f"{f.__name__} ({lang}) : grille manquante, {e}")


if __name__ == "__main__":
    main()
