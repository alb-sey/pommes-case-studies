"""Écrit ``notebook.ipynb`` (sans l'exécuter) : le récit du cas 3, en anglais.

    python 03_simplifications/make_notebook.py
    jupyter nbconvert --to notebook --execute --inplace 03_simplifications/notebook.ipynb

Le notebook résout deux points en direct (trois années météo chacun) et relit ``results.json`` pour le reste. Il ne
trace pas la figure du mini-projet (la part de l'écart comblée par chaque interrupteur, sous les deux jeux de prix) :
c'est le travail du groupe (choix du cas).
"""

from pathlib import Path

import nbformat as nbf

M, C = nbf.v4.new_markdown_cell, nbf.v4.new_code_cell
cells = [
M("""# Case 3 — What the model does not see: which simplification changes the answer?

Every case of this repository rests on a simplified linear programme: an hourly dispatch with perfect foresight,
neighbours summarised by a price, power plants that can move from full output to zero at no cost. Each README says
what its model does not see; none measures what that blind spot costs.

**The question.** Our model of France in 2035 (the system of cases C and L) computes an hourly electricity price. For
the same weather year, a model of the whole of Europe publishes another one: the **reference**. Where does the gap
come from, and is it large enough to change the answer of another case — *does a 2-hour battery pay for itself?*

**The method.** Remove one simplification at a time and measure, on a single quantity, how much of the gap to the
reference it closes. The quantity is the revenue of a 2-hour battery (case A): a **probe**, i.e. a measuring
instrument, chosen because it depends almost entirely on the shape of prices within the day.

* **Four switches**: the slope of the exchanges with the neighbours (from almost zero to infinite, i.e. France
  isolated); a minimum nuclear output; a ramp limit on nuclear output; the hydro reservoirs, managed by the day, the
  week (the base) or the year.
* **Two references**, each over the three published weather years (WS032, WS037, WS059): the TYNDP 2026 (ENTSO-E,
  National Trends+, draft of June 2026) and POMMES "stage 1" (our model of Europe on the TYNDP assumptions). Each
  set gives both the neighbours' prices and the French reference.

**A textbook case, not a forecast.** The grid (`grid.py` → `results.json`, 27 solves: 24 of France and 3 of the
battery, 4 to 7 min and 8.7 to 9.4 GB of memory) is versioned; this notebook solves two points live (3.4 GB of memory at most)
and reads the rest.

**On an 8 GB laptop**: solve one weather year per trial (`M.resoudre(["WS037"])`), restart the kernel between two
trials (memory grows from one solve to the next), and do not run `grid.py`."""),
C("""import logging, sys
from pathlib import Path
logging.disable(logging.WARNING)          # pommes reports every parameter left at its default value
import numpy as np, pandas as pd, matplotlib.pyplot as plt
HERE = Path.cwd() if (Path.cwd() / "model.py").exists() else Path.cwd() / "03_simplifications"
sys.path.insert(0, str(HERE))
import model as M
from pommes_cases.results import read_results
pd.set_option("display.precision", 2)
plt.rcParams.update({"axes.spines.top": False, "axes.spines.right": False, "figure.dpi": 110})
RES = read_results(HERE / "results.json")
T = pd.DataFrame(RES["tables"]["series"])
COSTS = RES["meta"]["couts_batterie"]
print(f"{RES['meta']['n_resolutions']} solves, commit {RES['meta']['commit']}, battery annual cost:",
      {k: round(v, 1) for k, v in COSTS.items()}, "€/kW/yr")"""),
M("""## 1. The base model and its reference

`M.resoudre` builds France in 2035 from `pommes_cases.systeme_fr` (TYNDP 2026 NT+ fleet, fixed; demand and EV charging
of the TYNDP; neighbours at their hourly price with a slope of 0.25 €/MWh per GW, calibrated on the TYNDP; reservoirs
bounded week by week) and stacks the three weather years in one solve. `M.sonde_batterie` computes the revenue of a
1 GW, 2-hour battery that takes prices as given (case A, `arbitrage`). Let us solve the base live (≈ 10 s) and put
the battery in front of three prices: the model's, the published reference, and the neighbours' price alone."""),
C("""b, model_price, info = M.resoudre()                       # the three weather years, neighbours at TYNDP 2026 prices
print({k: round(v, 1) for k, v in info.items() if k.endswith("_s")}, f"{info['variables']:,} variables")
series = {}
for w in M.WS:
    series[f"model|{w}"] = model_price[w]
    series[f"reference|{w}"] = M.reference("tyndp2026", w)
    series[f"neighbours|{w}"] = M.prix_voisins("tyndp2026", w)
bat, _ = M.sonde_batterie(series)
bat[["price", "ws"]] = bat.etiquette.str.split("|", expand=True)
bat.pivot(index="price", columns="ws", values="revenu").loc[["model", "reference", "neighbours"]]"""),
M("""The battery earns less on the model's price than on the reference, every year. And it earns almost as much on the
neighbours' price alone as on the model's price: how close are the two series hour by hour?"""),
C("""rows = []
for w in M.WS:
    p, r, v = series[f"model|{w}"], series[f"reference|{w}"], series[f"neighbours|{w}"]
    rows.append({"ws": w, "corr(model, neighbours)": np.corrcoef(p, v)[0, 1], "corr(model, reference)": np.corrcoef(p, r)[0, 1],
                 "hours < 5 €/MWh, model": int((p < 5).sum()), "hours < 5 €/MWh, reference": int((r < 5).sum()),
                 "mean model": p.mean(), "mean reference": r.mean()})
pd.DataFrame(rows).set_index("ws").round(3)"""),
C("""w = "WS037"
fig, ax = plt.subplots(1, 2, figsize=(10, 3.4))
for lab, col in (("reference", "0.2"), ("model", "tab:blue"), ("neighbours", "tab:orange")):
    p = series[f"{lab}|{w}"]
    ax[0].plot(np.sort(p)[::-1], color=col, lw=1.3, label=lab)
    ax[1].plot(M.profil_journalier(p), color=col, lw=1.3, label=lab)
ax[0].set(title=f"Duration curve, {w}", xlabel="hours", ylabel="€/MWh", ylim=(0, 200))
ax[1].set(title="Average day (price / annual mean)", xlabel="hour of the day")
ax[1].legend(frameon=False, fontsize=8); plt.tight_layout(); plt.show()"""),
M("""## 2. Removing one simplification: a minimum nuclear output

A linear programme lets the 63 GW of French nuclear plants move from full output to zero at no cost and with no
delay. `M.crochet_nucleaire` adds, just before the solve, a constraint the model does not have: a **hook** (see
`gabarit_crochet.py`). Here, nuclear output must stay above 70 % of the available capacity. The share of the gap closed
is `(revenue with the switch − base) / (reference − base)`: 0 for the base, 1 at the reference."""),
C("""_, rigid_price, info = M.resoudre(plancher_nucleaire=0.7)   # ≈ 10 s
bat2, _ = M.sonde_batterie({w: rigid_price[w] for w in M.WS})
base = bat.pivot(index="price", columns="ws", values="revenu")
out = pd.DataFrame({"base": base.loc["model"], "minimum 70 %": bat2.set_index("etiquette").revenu,
                    "reference": base.loc["reference"]})
out["share of the gap closed"] = [M.part_ecart(r["minimum 70 %"], r["base"], r["reference"]) for _, r in out.iterrows()]
out["hours < 5 €/MWh"] = [int((rigid_price[w] < 5).sum()) for w in out.index]
out"""),
M("""## 3. The grid: your figure

`results.json` (and `results.csv`, which opens in a spreadsheet: `;` separator, decimal comma) holds one row per
French price: for each price set (`jeu`) and each weather year, the base, ten variants with one simplification removed
(`pente_*`, `plancher_*`, `rampe_*`, `lacs_*`), one combination of two, and France isolated (`jeu = aucun`); plus the
reference and the neighbours' price alone. Each row carries the probes and, for the battery and the other probes, the
share of the gap closed (`part_*`), the gap of the base (`ecart_*`, reference − base) and the gap left on that row
(`ecart_net_*`, reference − probe), in the probe's own unit.

**When the share means nothing.** If the gap of the base is under 10 % of the base probe, or changes sign from one
weather year to another, `part_*` is left empty (NaN): read `ecart_*` and `ecart_net_*` instead.

**The figure of the mini-project is yours to build**: one panel per price set, one line per switch, one dot per
weather year, the share of the gap closed on the x-axis. The helper below reads one switch; it is applied here to the
point solved live, and the grid gives the same numbers."""),
C("""def shares(jeu, variante, probe="batterie_revenu"):
    d = T[(T.jeu == jeu) & (T.variante == variante)].set_index("ws")
    return d[[probe, f"part_{probe}", f"ecart_{probe}", f"ecart_net_{probe}"]]

shares("tyndp2026", "plancher_70")"""),
C("""print("variants of each price set:", sorted(T[T.jeu == "tyndp2026"].variante.unique()))"""),
M("""## 4. Does the verdict change?

The battery pays for itself when its revenue reaches its annual cost: 34.8 €/kW/yr at the TYNDP cost of capital, or
25.1 at 2025 European prices (case A). How many of the three weather years pass each bar, on the model's price and on
the reference? Redo the count for every switch: a switch that moves a year across a bar changes the decision, not only
a number. Look at the margins too: some years sit less than 1 €/kW/yr from a bar, and the year of the euros of the
price sets is not checked (about ±5 % on revenue)."""),
C("""rows = []
for jeu in M.JEUX:
    for var in ("base", "reference"):
        r = T[(T.jeu == jeu) & (T.variante == var)].batterie_revenu
        rows.append({"price set": jeu, "price": var, "revenue (min–max)": f"{r.min():.1f} – {r.max():.1f}",
                     **{f"years ≥ {c:.1f}": int((r >= c - 1e-9).sum()) for c in COSTS.values()}})
pd.DataFrame(rows)"""),
M("""**France isolated** (infinite slope) is another system, not a simplification removed: it lacks capacity even
without heat pumps, and the battery earns most of its revenue in the hours paid at the value of lost load
(3,000 €/MWh, a choice of the case). Read it without those hours."""),
C("""T[T.jeu == "aucun"][["variante", "ws", "batterie_revenu", "batterie_revenu_hors_plafond", "heures_plafond", "defaillance_gwh"]]"""),
M("""## 5. For fast groups

**Does the ranking of the simplifications depend on the question asked?** `M.sondes(price, ws)` computes, without any
solve, three other probes: an electrolyser that runs below 42 €/MWh (its margin, €/kW/yr), a peaking turbine (its rent
above its variable cost, €/kW/yr) and the solar capture price (€/MWh, and its value factor). They are already in
`results.json` for every row. On the base and the reference of WS037:"""),
C("""pd.DataFrame({lab: M.sondes(series[f"{lab}|WS037"], "WS037") for lab in ("model", "reference")}).round(2)"""),
M("""**A fifth simplification of your own.** A trial can remove a simplification or add one, to measure what it costs.
`gabarit_crochet.py` shows two ways to change what the model sees: a hook (`M.resoudre(crochet=...)`, example: pumped
hydro that only sees the day, a simplification removed) or a change of the data before the model is built
(`transformer=...`: nuclear availability without seasons, a 3-hour time step, two simplifications added;
`systeme=...`: 5 GW of shiftable demand, written as a lossless storage of 5 GW and 20 GWh, which nothing limits to the
day). Run it, check that the change bites, measure the probe, and compare with the base and the reference.

**Limits.** The reference is another model, not reality: what "the gap to the reference" measures depends on what that
model represents. The value of lost load (3,000 €/MWh) is a choice of the case. When a gap is under 10 % of the base
probe, or changes sign from one weather year to another, the share of it closed is meaningless: read the gaps
themselves (`ecart_*`, `ecart_net_*`). The battery of the probe takes prices as
given; a fleet of several GW would move them (market depth, case A)."""),
]

nb = nbf.v4.new_notebook(cells=cells, metadata={"kernelspec": {"name": "python3", "display_name": "Python 3"},
                                                 "language_info": {"name": "python"}})
nbf.write(nb, Path(__file__).resolve().parent / "notebook.ipynb")
print("notebook.ipynb écrit (à exécuter : jupyter nbconvert --to notebook --execute --inplace)")
