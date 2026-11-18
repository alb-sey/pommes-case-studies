"""Écrit ``notebook.ipynb`` (sans l'exécuter) : le récit du cas L, en anglais.

    python L_industrie_flexible/make_notebook.py
    jupyter nbconvert --to notebook --execute --inplace L_industrie_flexible/notebook.ipynb
"""

from pathlib import Path

import nbformat as nbf

M, C = nbf.v4.new_markdown_cell, nbf.v4.new_code_cell
cells = [
M("""# Case L — When electrified industry modulates its demand, what becomes of prices, and what is the n-th flexible GW worth?

*A wave-2 case: a starting point that runs, not a finished case. Groups build the rest during the week.*

Cases D, E and K look at **one plant** facing a price it does not move. Here, we add **gigawatts** of electrified
industry to France in 2035 and let the model redo the **supply-demand balance** hour by hour: does flexible industry
fill the cheap hours, does it raise the price, and how much is each extra flexible GW worth for the system?

**How.** The France of 2035 from `pommes_cases.systeme_fr` (TYNDP 2026 NT+: fleet, demand, EVs, three weather years;
neighbours at their hourly TYNDP price with a slope, as in cases B and C). On top: 2 to 12 GW *on average* of
industry (17.5 to 105 TWh a year), in five configurations that deliver the same hydrogen or steam over the year:

| configuration | what it is |
|---|---|
| `rigide` (flat) | the same power all year — electrolysis or boiler, the same electricity demand |
| `electrolyse_reservoir` | electrolyser 2 × the flat power, 24 h pressure tank, hydrogen delivered flat |
| `electrolyse_annuelle` | the same electrolyser, hydrogen demanded only over the year (network or salt cavern): the upper bound |
| `chaudiere_hybride` | the flat electric boiler backed by a gas boiler: each hour, the cheaper one |
| `chaudiere_stockage` | electric boiler 2 × the flat power, 12 h heat storage, steam delivered flat |

**Value of flexibility** = system cost with the flat block − system cost with the configuration, same weather year,
same size. The equipment that flexibility needs (oversizing, tank, storage, gas boiler) is costed separately, as
annuities, to tell whether it pays. **A textbook case, not a forecast.**

The grid (29 solves, ≈ 5 min) is `grid.py` → `results.json`; this notebook solves one point live and reads the rest."""),
C("""import logging, sys
from pathlib import Path
logging.disable(logging.WARNING)          # pommes reports every parameter left at its default value
import numpy as np, pandas as pd, matplotlib.pyplot as plt
HERE = Path.cwd() if (Path.cwd() / "model.py").exists() else Path.cwd() / "L_industrie_flexible"
sys.path.insert(0, str(HERE))
import model as M
from pommes_cases.results import read_results
pd.set_option("display.precision", 2)
pd.set_option("display.max_columns", 30)
plt.rcParams.update({"axes.spines.top": False, "axes.spines.right": False, "figure.dpi": 110})
RES = read_results(HERE / "results.json")
F = pd.DataFrame(RES["tables"]["france"])
P = pd.DataFrame(RES["tables"]["prix"])"""),
M("""## 1. A flexible block in pommes

A flexible block is a few components on an extra resource (`h2_industrie` or `vapeur`), added to the France zone by
`ajouter_industrie` through the `ajouts=` hook of `systeme_fr.france_model`:

* a `ConversionTechnology` (electrolyser or electric boiler) with an imposed capacity, 2 × the flat power;
* a `Demand` of hydrogen or steam, flat — except for the annual-demand electrolysis, where a constraint added before
  the solve (`crochet_annuel`) fixes only the yearly energy;
* a `StorageTechnology` (tank, heat storage) or a second boiler burning gas at the TYNDP 2026 gas and CO₂ prices;
* a `NetImport` bounded to zero and a forbidden `LoadShedding` for the new resource — **a pommes trap**: without them,
  the resource would be imported or shed for free as soon as the model has a `NetImport`.

The flat block has no component: it is a fixed electricity demand added to the national one. Let us solve one point
live: 8 GW of electrolysis with a tank, the three weather years stacked in one solve (≈ 15 s)."""),
C("""b, t, series = M.france("electrolyse_reservoir", 8.0, horaires=True)
print({k: round(v, 1) for k, v in t.items() if k.endswith("_s")}, f"{t['variables']:,} variables")
b[["ws", "cout_objectif_meur", "prix_moyen", "heures_prix_bas", "ind_twh", "ind_pointe_gw", "prix_paye_ind",
   "heures_ind_arret", "co2_total_mt"]]"""),
C("""s = series[1]                                 # first weather year: two weeks of spring
h = slice(24 * 100, 24 * 114)
fig, ax = plt.subplots(figsize=(9, 3.2))
ax.plot(s["prix"][h], color="0.3", lw=1.2, label="French price (€/MWh)")
ax2 = ax.twinx(); ax2.fill_between(range(24 * 14), s["elec"][h] / 1e3, color="tab:blue", alpha=.3, label="electrolysis (GW)")
ax2.plot(s["niveau"][h] / s["niveau"].max() * 16, color="tab:blue", lw=1, label="tank level (scaled)")
ax.set_ylabel("€/MWh"); ax2.set_ylabel("GW"); ax.set_xlabel("hour")
fig.legend(loc="upper right", fontsize=8, frameon=False); plt.show()"""),
M("""The electrolyser runs at full power when the price sits on its plateau at ≈ 15.6 €/MWh and stops when it climbs;
the 24 h tank smooths the day, not the week.

## 2. What becomes of prices?"""),
C("""base = F[(F.pente == M.PENTE)].groupby(["gw", "config"])[
    ["prix_moyen", "heures_prix_bas", "prix_p10", "prix_p90", "pointe_totale_gw", "import_twh", "export_twh",
     "nucleaire_twh", "co2_total_mt"]].mean()
base"""),
C("""fig, ax = plt.subplots(figsize=(9, 3.4))
for cfg, gw, c, ls in (("rigide", 0, "0.5", "--"), ("rigide", 12, "k", "-"), ("electrolyse_annuelle", 12, "tab:green", "-")):
    r = F[(F.config == cfg) & (F.gw == gw) & (F.pente == M.PENTE)]
    ax.plot(np.linspace(0, 8760, 49), np.mean(np.vstack(r.monotone), axis=0), color=c, ls=ls, label=f"{cfg}, {gw:g} GW")
ax.set_ylim(0, 150); ax.set_xlabel("hours of the year, sorted"); ax.set_ylabel("€/MWh"); ax.legend(frameon=False); plt.show()
nuc = M.S.parc(M.ANNEE); print("nuclear marginal cost:", round(nuc["prix_nucleaire"] / nuc["rendement_nucleaire"] + nuc["variable_nucleaire"], 2), "€/MWh")"""),
M("""Three things to read:

* **The average price rises with industry, less if it is flexible.** From ≈ 50 €/MWh without added industry to ≈ 55
  with 12 GW flat, ≈ 53 with 12 GW flexible: the flexible block avoids the expensive hours.
* **The cheap hours melt** — 421 hours below 10 €/MWh without added industry, ≈ 155 with 12 GW flat, ≈ 20 with 12 GW
  flexible. Those hours are the ones where neighbours are cheap and France exports: flexible industry takes them.
* **The plateau at 15.6 €/MWh does not move.** It is the marginal cost of nuclear (fuel 2.19 €/MWh_th ÷ 33 % +
  9 €/MWh): ≈ 1,000 hours a year, nuclear modulates below its availability. Flexible industry fills those hours by
  making nuclear produce more (+13 TWh at 12 GW against the flat block) and by importing when neighbours are cheap.
  Nothing is curtailed in this France of 2035 — the cheap energy comes from nuclear modulation and from neighbours.

## 3. What is the n-th flexible GW worth?"""),
C("""v = F[(F.config != "rigide") & (F.gw > 0) & (F.pente == M.PENTE)].groupby(["config", "gw"])[
    ["gain_eur_mwh", "gain_eur_kw", "cout_flex_eur_mwh", "net_meur", "economie_facture_eur_mwh"]].mean()
first = P[P.jeu == "modele"][[f"gain_eur_mwh_{c}" for c in M.FLEXIBLES]].mean()
first.index = M.FLEXIBLES
# marginal value of each step: gain of the step ÷ energy of the step
g = F[(F.config != "rigide") & (F.gw > 0) & (F.pente == M.PENTE)].groupby(["config", "gw"]).gain_meur.mean().unstack()
marg = pd.DataFrame({gw: (g[gw] - (g[prev] if prev else 0)) * 1e6 / ((gw - prev) * 1000 * 8760)
                     for prev, gw in zip((0,) + tuple(g.columns[:-1]), g.columns)})
print("first MW (price taker of the model's own price at 0 GW), €/MWh:"); print(first.round(1).to_string())
print("\\nmarginal value of each step, €/MWh:"); print(marg.round(1).to_string())
v"""),
C("""fig, ax = plt.subplots(figsize=(9, 3.6))
cols = dict(zip(M.FLEXIBLES, ("tab:blue", "tab:green", "tab:orange", "tab:pink")))
for c in M.FLEXIBLES:
    x = [0] + list(v.loc[c].index); y = [first[c]] + list(v.loc[c].gain_eur_mwh)
    ax.plot(x, y, "o-", color=cols[c], label=c)
    ax.plot(v.loc[c].index, v.loc[c].cout_flex_eur_mwh, "--", color=cols[c], lw=1)
ax.set_xlabel("average GW of added industry"); ax.set_ylabel("€ per MWh of the flat block"); ax.set_ylim(0)
ax.legend(frameon=False, fontsize=8, ncol=2); ax.set_title("value of flexibility (solid) and its equipment cost (dashed)", fontsize=10)
plt.show()"""),
M("""**The value barely falls with size**: the 12th GW is worth ≈ 93 to 95 % of the first MW for the tank, the annual
demand and the heat storage; for the hybrid boiler it even rises (the flat block makes the expensive hours more
expensive, and at 8 and 12 GW it makes the system shed load). Why so flat, when the cheap hours vanish? Because the
value is the spread between the hours where the block consumes and those it avoids, and both ends are held by
something the added industry does not exhaust: the nuclear plateau at 15.6 €/MWh (and cheap neighbours) at the bottom,
the neighbours' gas hours at the top. In this model, **the neighbours do not react** (their price is fixed, only a
slope of 0.25 €/MWh per exchanged GW) and **nuclear modulates for free**: two assumptions that a group should
challenge before trusting the flatness (mini-projects below).

**Does flexibility pay?** Compare the solid and dashed lines:

* the **annual-demand electrolysis** (≈ 24-25 €/MWh) roughly pays its oversized electrolyser and a salt cavern
  (≈ 22 €/MWh) — but it needs a cavern of several TWh (≈ 1.1 TWh of hydrogen per average GW, read from the solution);
* the **24 h tank** (≈ 12.5-13 €/MWh) does not pay the oversized electrolyser (≈ 22.7 €/MWh): the daily spread is too
  small for an equipment at ≈ 1,600 €/kW;
* the **hybrid boiler** pays easily (≈ 6 €/MWh against 1.2) — by burning gas in the expensive hours: French emissions
  rise by ≈ 0.4 Mt CO₂ per average GW;
* the **boiler with storage** (≈ 9 €/MWh) does not pay at the PEPS5 storage cost (≈ 11.7 €/MWh), but would at the low
  SINTEF cost:"""),
C("""for st in ("central", "bas"):
    c = M.cout_flexibilite("chaudiere_stockage", 8.0, stockage=st)["total"] * 1e6 / (8000 * 8760)
    print(f"boiler + storage, storage cost {st}: {c:.1f} €/MWh against a value of {v.loc[('chaudiere_stockage', 8.0), 'gain_eur_mwh']:.1f}")
B = M.REPO / "B_ve_pilotes" / "results.json"
if B.exists():
    b_ = pd.DataFrame(read_results(B)["tables"]["france"])
    b_ = b_[(b_.recharge == "pilotee") & (b_.pente == M.PENTE)].groupby("millions")[["recharge_twh", "gain_eur_mwh_tyndp"]].mean()
    print("\\nCase B, smart EVs in the same system (value per MWh charged, against the TYNDP profile):"); print(b_.round(1).to_string())"""),
M("""Smart EV charging (case B) sits in between: ≈ 17.5 → 15 €/MWh from 23 to 96 TWh, a slightly steeper decline than
industry, because cars must charge within their plug-in window.

**Who gets the value?** The bill saving of the flexible industry (price paid × energy, plus gas for the hybrid) is
close to the system value: in this model the industry captures what it brings, because the price it faces moves little.

## 4. Shallower neighbours, and the first MW under the published sets"""),
C("""s4 = F[F.gw.isin([0, M.V("taille_pente_forte")])].groupby(["config", "gw", "pente"])[
    ["prix_moyen", "heures_prix_bas", "gain_eur_mwh", "economie_facture_eur_mwh"]].mean()
s4"""),
C("""P[["jeu", "scenario", "annee", "meteo", "prix_moyen", "heures_bas"] + [f"gain_eur_mwh_{c}" for c in M.FLEXIBLES]]"""),
M("""With a slope four times steeper, France is more alone: the cheap hours are fewer to start with (157 instead of
421), they vanish completely with 8 GW of flexible industry, and the value drops by 3 to 6 % (the hybrid gains a little) — still modest. Under the
published price sets, the first MW is worth **far more or far less depending on the set** (the tank: 10 to 30 €/MWh)
than it loses with size here: the price scenario matters more than the size, in this model.

## 5. The H ↔ L loop: a first round trip

Case H (the other wave-2 industry case) gives, for a CO₂ price, the electricity demand of French industry — but facing
annual prices, without supply-demand balance. Here it is put into this France of 2035, in average GW (TWh ÷ 8.76),
flat or flexible. On the hourly price curve that comes out, the equivalents of H's three tariffs are read (mean of all
hours, of the cheapest 50 % and 25 % — `tarif_moyen`, `tarif_50`, `tarif_25`), and each of H's tariffs receives the
shift the added demand causes on its own equivalent (`delta_elec`, one offset per tariff, the grid fee kept; zero at
zero CO₂ by construction); H redoes its process choice. `boucle_HL/boucle.py` runs it (three iterations, CO₂
0/100/200 €/t, TYNDP 2026); the conventions — only the increment beyond H's zero-CO₂ demand is added, so the TYNDP
native demand and its 8 GW of electrolysers already in this model are not counted twice; only the price shift goes
back — are in `boucle_HL/hypotheses.yaml`."""),
C("""B = read_results(HERE.parent / "boucle_HL" / "results.json")
A = pd.DataFrame(B["tables"]["aller"])
R = pd.DataFrame(B["tables"]["retour"])
CV = pd.DataFrame(B["tables"]["convergence"])
R["steel_families"] = R.familles_steel.map(lambda d: ", ".join(f"{k} {v:.0%}" for k, v in sorted(d.items())))
print("Outward H → L (average of the three weather years):")
print(A.round(2).to_string(index=False))
print("\\nReturn L → H (iteration 0 = case H's grid, no return):")
print(R.drop(columns=["familles_steel", "familles_clinker"]).round(2).to_string(index=False))
print("\\nConvergence (what still moves from one iteration to the next):")
print(CV.round(2).to_string(index=False))"""),
M("""Read off the three tables: at each CO₂ price, how many average GW does H's industry ask for, how far do the three
tariff equivalents move, what offsets go back to H, and do the processes, the electricity demand and the emissions of H
move — and does the next iteration move anything more? (The answer at the time of writing is in `boucle_HL/README.md`
and on the page; groups extend: a return on the flat block's price curve, other price sets, a realistic mix, the
"level" convention against the "shift" one.)

## 6. Going further (mini-projects)

* **The H ↔ L loop.** Case H gives, for a CO₂ price, the electricity demand of French industry (annual prices, no
  supply-demand balance). A first loop is in `boucle_HL/` (section 5); extend it: return on the flat block's price
  curve, other price sets, the "level" convention (H's tariffs = this case's equivalents + grid fee).
* **Let pommes size flexibility**: give the oversizing and the storage an investment cost inside the model.
* **Constrain nuclear modulation** (minimum load, or a modulation cost): the plateau at 15.6 €/MWh is the hidden
  driver of the flat value.
* **Make neighbours react**: the multi-node model of case F, and the emissions avoided outside France.
* **Network tariffs and taxes** (case E), **ramps** (case K), **a realistic mix** of electrolysis, boilers and rigid
  processes at the demand of a scenario (SNBC 3, RTE).

**Left out**: a fleet that adapts to the new demand, reserves and internal grid, ramps of plants and processes,
prices below 0 or above 3,000 €/MWh (load shedding), and one weather year held over the whole life of the equipment."""),
]

nb = nbf.v4.new_notebook(cells=cells, metadata={"kernelspec": {"name": "python3", "display_name": "Python 3"},
                                                "language_info": {"name": "python"}})
nbf.write(nb, Path(__file__).resolve().parent / "notebook.ipynb")
print("notebook.ipynb écrit")
