"""Écrit ``notebook.ipynb`` (sans l'exécuter) : le récit du cas F, en anglais.

    python F_interconnexion/make_notebook.py
    jupyter nbconvert --to notebook --execute --inplace F_interconnexion/notebook.ipynb
"""

from pathlib import Path

import nbformat as nbf

M, C = nbf.v4.new_markdown_cell, nbf.v4.new_code_cell
cells = [
M("""# Case F — What is a France-Spain or France-Germany interconnector worth?

Adding one gigawatt of line between France and a neighbour: **how much does the European system gain, and does the
answer depend on how the neighbour is modelled?**

**Two ways of answering, compared on the same system** (TYNDP 2026 National Trends+ fleet, 2035, three published
weather years):

1. **Multi-node model** — France and its six neighbours (BE, CH, DE, ES, Northern Italy, GB) are modelled, each with its
   demand, fleet and hourly dispatch; lines are a transport model. Add capacity on a border, re-run: the line's value is
   the drop in system operating cost.
2. **France alone, neighbours at an exogenous price** — France is modelled, each neighbour is a price series at which
   France can buy and sell within the line capacities. Its shortest form needs no model at all: the **congestion rent**
   of the TYNDP cost-benefit analysis, read on published prices,
   $\\sum_t (p_X - p_{FR})^+ C_{FR \\to X} + (p_{FR} - p_X)^+ C_{X \\to FR}$.

**The point.** The two agree for the first gigawatt, then part: an exogenous price does not see that the line moves
the neighbour's price (the *feedback effect*). We measure when that matters.

**Scope, said once.** Transport model between countries (no Kirchhoff laws, no losses, no internal grid), fixed fleet,
no plant dynamics or reserves, hydrogen valued through a demand curve read in the TYNDP outputs, perfect foresight;
exchanges with countries beyond the seven zones are TYNDP's, imposed. Model prices have a floor at 0 €/MWh and a
scarcity cap at 3,000 €/MWh. A line's value is the operating-cost saving of **a single year, 2035**, set against an
annuity; neither security of supply, nor reserves, nor the internal reinforcements a new line needs are counted.
**A textbook case, not a forecast.**

The full grid (30 solves, ≈ 25 min) is in `grid.py` → `results.json`; this notebook solves a few points live (one
weather year, ≈ 2 min) and reads the rest. Everything runs offline from a clone of the repository."""),
C("""import logging, sys
from pathlib import Path
logging.disable(logging.WARNING)          # pommes reports every parameter left at its default value
import numpy as np, pandas as pd, matplotlib.pyplot as plt
HERE = Path.cwd() if (Path.cwd() / "model.py").exists() else Path.cwd() / "F_interconnexion"
sys.path.insert(0, str(HERE))
import json
import model as M, figures as F
from pommes_cases import europe as E
from pommes_cases.results import read_results
pd.set_option("display.float_format", lambda v: f"{v:,.2f}")
plt.rcParams.update({"axes.spines.top": False, "axes.spines.right": False, "figure.dpi": 110})
RES = read_results(HERE / "results.json")"""),
M("""## 1. The formula on published prices

One MW of line in each direction, used whenever prices differ, earns $\\sum_t |p_X - p_{FR}|$ over the year: the
congestion rent per MW. No model, just two price series. `model.rentes_jeux` computes it for every published series
that has France and the neighbour under the same scenario and weather year (TYNDP 2024, TYNDP 2026 NT+, POMMES on
TYNDP 2026), and compares it with the annualised cost of one MW of line, taken from the Bay of Biscay project
(€3.1bn for 2.2 GW, regulators' figure of 2023 in 2023 money). The annuity uses a 4 % real rate (ENTSO-E's 4th CBA
Guideline, p. 26), a 40-year life (ENTSO-E assesses over 25 years; its footnote 18 puts the actual life "rather towards
40 years and longer") and 1 %/yr O&M (ENTSO-E's range is 0.7-2.2 %). None of these is a fact about the future; the
table below shows how much the verdict moves with them:"""),
C("""print(f"annualised cost of one MW of line: {M.cout_annuel_mw() / 1e3:.0f} k€/MW/yr")
J = pd.DataFrame(RES["tables"]["jeux"])
J.assign(rente_k=J.rente_mw / 1e3).groupby(["frontiere", "annee", "jeu"]).rente_k.describe()[["count", "min", "50%", "max"]]"""),
C("""J35 = J[J.annee == M.ANNEE]
rows = []
for taux, duree in [(0.03, 50), (0.04, 40), (0.04, 25), (0.06, 40), (0.08, 25)]:
    c = M.cout_annuel_mw(taux, duree)
    rows.append({"rate": f"{taux:.0%}", "life (yr)": duree, "cost (k€/MW/yr)": round(c / 1e3),
                 **{f"FR-{x} series paying": f"{(J35[J35.frontiere == x].rente_mw > c).sum()}/{(J35.frontiere == x).sum()}"
                    for x in M.FRONTIERES}})
pd.DataFrame(rows)"""),
M("""The count of "series that pay for the line" is an upper bound three times over: first-order rent (prices unchanged),
no losses (2-3 % on a DC link take 4-7 % off the rent), and **a single year** compared with an annuity, as if every
year of the line's life were 2035. The page has two sliders (rate 3-8 %, life 25-50 years) that redo this count."""),
C("""fig = F.figure_rentes(RES, "en")"""),
M("""The rent spans a factor of two to four across price sets for the same year — the *same line, several futures* of
the whole series of cases. In the POMMES set it follows the gas price almost linearly: the rent is the gap between
nuclear France and neighbours where gas sets the price more often."""),
C("""P = J[(J.jeu == "etage1_tyndp2026") & J.scenario.str.startswith("tyndp_g")].copy()  # voisins aux hypothèses du TYNDP
P["gas"] = P.scenario.str.extract(r"_g(\\w+)-")[0]
P.groupby(["frontiere", "annee", "gas"]).rente_mw.mean().div(1e3).unstack("gas").round(0)"""),
M("""## 2. The multi-node model

`pommes_cases.europe` builds the seven zones from the TYNDP 2026 NT+ outputs (`data/europe/`, CC BY 4.0). Each zone
gets a *status*: `"modele"` (modelled), `"prix"` (exogenous price) or `"fixe"` (imposed TYNDP flows). In pommes_craft, a
line is a `Link` carrying a `TransportTechnology` of fixed capacity, one per direction; an exogenous-price zone is an
`Area` with a `NetImport` at that price (and a zero `LoadShedding`, otherwise pommes would let it shed load for free).

Live, one weather year (WS037): the seven zones, then +1 GW on France-Spain (≈ 30 s each)."""),
C("""ws = ["WS037"]
ref = M.resoudre("europe", ws=ws, garder_prix=True)
print({k: round(v, 1) for k, v in ref["temps"].items()})
ref["bilan"][["zone", "prix_moyen", "heures_prix_bas", "nucleaire_twh", "thermique_twh", "electrolyse_twh", "export_net_twh"]]"""),
M("""The nodal price is the dual of each zone's balance. One MW more on a border is worth the hourly price gap, summed:
that is the dual of the line's capacity constraint, and exactly the congestion rent per MW of section 1, read on the
model's own prices."""),
C("""for x in ("ES", "DE"):
    print(f"FR-{x}: rent per MW {ref['rente_mw_FR' + x] / 1e3:.0f} k€/MW/yr (FR → {x}: {ref['rente_mw_FR' + x + '_export'] / 1e3:.0f})")
es1 = M.resoudre("europe", "ES", 1.0, ws=ws)
print(f"+1 GW France-Spain: exact gain {(ref['cout_pondere'] - es1['cout_pondere']) / 1e6:.0f} M€/yr, "
      f"first order {ref['rente_mw_FRES'] * 1000 / 1e6:.0f} M€/yr")"""),
M("""The exact gain is a bit below the first-order value. That is convexity: the optimal operating cost $V(C)$ is convex
in the capacity $C$, its slope is minus the rent per MW, so $\\Delta C \\times$ rent overstates the gain of an addition
(and understates the loss of a removal). The gap is the second-order term — the price gap closing as the line grows.

## 3. France alone: what the exogenous price does not see

Now France alone, its neighbours at **the prices the multi-node model just computed**. At the start, nothing differs:
same French price, hour by hour (an LP decomposes)."""),
C("""mi = M.resoudre("france_miroir", ws=ws, prix_miroir=ref["prix"], garder_prix=True)
print("largest hourly gap in the French price:", np.abs(mi["prix"]["FR"][1] - ref["prix"]["FR"][1]).max(), "€/MWh")
mi1 = M.resoudre("france_miroir", "ES", 1.0, ws=ws, prix_miroir=ref["prix"])
print(f"+1 GW France-Spain seen from France alone: {(mi['cout_pondere'] - mi1['cout_pondere']) / 1e6:.0f} M€/yr")"""),
M("""Seen from France alone the gain is close to the first-order value: only the French price can move, the Spanish one
cannot. The full grid (three weather years) adds more gigawatts:"""),
C("""fig = F.figure_gains(RES, "en")
L = pd.DataFrame(RES["tables"]["lignes"])
L = L[L.frontiere != ""].assign(gain_meur=lambda d: d.gain / 1e6, first_order_meur=lambda d: d.premier_ordre / 1e6,
                                 ratio=lambda d: d.gain / d.premier_ordre)
L.pivot_table(index=["frontiere", "delta_gw"], columns="config", values="gain_meur").round(0)"""),
C("""L.pivot_table(index=["frontiere", "delta_gw"], columns="config", values="ratio").round(2)"""),
M("""**Reading.** For one gigawatt, all methods agree within about 15 per cent (the largest gap is France-Germany at
TYNDP's published prices, where the price set differs, not the method). At the same starting price, the more
gigawatts, the more the exogenous price overstates: in the multi-node model the neighbour's price moves towards the
French one, and each new gigawatt finds a smaller gap. The France-alone model keeps the full gap on the neighbour's
side. The neighbour's *depth* decides how fast the gap closes. Spain has few other links in the model (its exchanges
with Portugal are imposed). Germany's depth comes from its own fleet — in TYNDP 2026 NT+ 2035, about 26 GW of
electrolysers and 40 GW of batteries absorb what the line brings — while its links to the Netherlands, Poland,
Austria… are imposed TYNDP flows, which makes it *less* deep than in reality."""),
C("""print({x: {k: round(E.parc(M.ANNEE, x)[k] / 1e3, 1) for k in ("capacite_electrolyse", "capacite_batterie")} for x in ("DE", "ES")})"""),
M("""## 4. The rent is not the gain

The congestion rent (flow × price gap) goes to the system operators; it is a **transfer**, paid by someone else. The
system gain is the drop in operating cost. Multiplying each zone's balance by its price gives the split:

$$\\text{gain} = \\Delta\\text{rent} + \\text{consumers' gain} + \\text{producers' gain},$$

where consumers pay demand, EVs and heat pumps at their zone's hourly price, and producers (with storage, electrolysers,
must-run plants and imposed exchanges) are obtained by difference. In the multi-node model (three weather years):"""),
C("""R = pd.DataFrame(RES["tables"]["lignes"])
r0 = R[(R.config == "europe") & (R.frontiere == "")].iloc[0]
P = R[(R.config == "europe") & (R.delta_gw > 0)].copy()
P["rent_border"] = [r[f"rente_realisee_FR{r.frontiere}"] - r0[f"rente_realisee_FR{r.frontiere}"] for _, r in P.iterrows()]
cols = {"gain": "system gain", "rent_border": "Δ rent, this border", "delta_rente_totale": "Δ rent, all borders",
        "gain_conso_FR": "FR consumers", "gain_conso_ES": "ES consumers", "gain_conso_DE": "DE consumers",
        "gain_consommateurs": "all consumers", "gain_producteurs": "producers (by difference)"}
P.set_index(["frontiere", "delta_gw"])[list(cols)].rename(columns=cols).div(1e6).round(0)"""),
C("""fig = F.figure_partage(RES, "en")"""),
M("""The transfers dwarf the gain: a line that moves prices moves money between consumers and producers in every country,
far more than it saves. Reading the rent as the value of the line is wrong twice over — it is not the gain, and it falls
as the line grows. (Prices in degenerate hours are not unique, so the split is less firm than the gain; see the
README.)

## 5. Several gas prices

The grid runs at TYNDP's 2035 gas and CO₂ prices. `combustibles.py` redoes +1 and +6 GW on France-Spain on one weather
year (WS037) with gas at 15 and 65 €/MWh (the neighbours' contexts of the POMMES set), CO₂ unchanged, for the
multi-node model, France alone at the multi-node prices, and France alone at the POMMES published prices at the same
gas price:"""),
C("""G = pd.DataFrame(json.loads((HERE / "combustibles.json").read_text())["lignes"])
G.assign(gain_meur=G.gain / 1e6).pivot_table(index="gaz", columns=["config", "delta_gw"], values="gain_meur").round(0)"""),
M("""WS037 gives lower gains than the weighted average (+1 GW at TYNDP gas: 112 against 164 M€/yr), so read the ratios.
From gas at 15 to gas at 65 €/MWh, the multi-node gain goes from about 0.85 to 1.2 times its value at TYNDP gas: the
gain is the gap between nuclear France and a Spain where gas sets the price. Applied to the grid's weighted gains (an
order of magnitude only), +6 GW would be worth roughly 530 to 730 M€/yr, against 512 M€/yr at the default annuity and
626 M€/yr over 25 years: **whether the line pays depends on gas and on the annualisation**. The ratio of the multi-node
gain to France alone's at the same starting price barely moves (0.61 to 0.63 at +6 GW): **the case's message holds
under all three gas prices**. Facing the POMMES set's published prices at the same gas, France alone sees a gain far
more sensitive to gas (52 to 146 M€/yr for +1 GW): those prices come from another model, with another French price."""),
C("""g = G[G.config != "france_pommes"].pivot_table(index="gaz", columns=["config", "delta_gw"], values="gain")
(g["europe"] / g["france_miroir"]).round(2)"""),
M("""## 6. Does the Bay of Biscay line pay back?

Removing its 2.2 GW (read from `hypotheses.yaml`, `gascogne_mw`) from the 2035 system — the TYNDP's *take one out at a
time* test — and comparing the loss with its annual cost (annuity plus O&M) under a few annualisations. One year,
2035, stands for every year of the line's life:"""),
C("""for taux, duree in [(0.04, 40), (0.04, 25), (0.08, 25)]:
    cl = M.cout_annuel_mw(taux, duree) * 1000 / 1e6
    out = {c: -R[(R.config == c) & (R.frontiere == "ES") & (R.delta_gw == M.RETRAIT)].gain.iloc[0] / 1e6
           for c in ("europe", "france_miroir", "france_tyndp")}
    print(f"{taux:.0%}, {duree} yr: annual cost {-M.RETRAIT * cl:.0f} M€/yr; loss without the line",
          {c: round(v) for c, v in out.items()})"""),
M("""## 7. The model against TYNDP (calibration)

The multi-node model is not TYNDP's model: no hydrogen network or storage, no plant dynamics, reserves or combined heat.
`calage.py` compares the seven zones with the published TYNDP 2026 NT+ outputs under each of the three weather years of
the grid (weighted averages). 2030 fits well. In 2035, the case's year, prices correlate well (0.83-0.92) and the
France-Spain rent is right (−2 %), but the France-Germany rent is 32 % too high, France sends about 5 TWh more to
Germany than in the TYNDP, and thermal plants run much less (Germany 20 against 41 TWh, Spain 2 against 12): the
France-Germany gains are to be read with care. 2040 has scarcity hours in the TYNDP (its hydrogen price rises to
1,490 €/MWh in WS071, its hydrogen turbines keep a margin and pull the price to ≈ 2,830 €/MWh); since the calibration
session of 22/11/2026, the model reproduces them with scarcity tranches on the hydrogen turbines (`tranches_h2_rarete`
in `hypotheses.yaml`, applied from 2040 only): the German correlation and the FR-DE rent now follow the TYNDP (see the
tables below), with a German average price still a bit low."""),
C("""cal = json.loads((HERE / "calage.json").read_text())
keys = ("prix_modele", "prix_tyndp", "correlation", "thermique_modele_twh", "thermique_tyndp_twh")
pd.DataFrame([{"year": a, "zone": z, **{k: v[k] for k in keys}}
              for a, d in cal["annees"].items() for z, v in d["zones"].items() if z in ("FR", "DE", "ES")]).set_index(["year", "zone"]).round(2)"""),
C("""pd.DataFrame([{"year": a, "border": f"FR-{x}", "rent model (k€/MW/yr)": v["modele"] / 1e3, "rent TYNDP": v["tyndp"] / 1e3,
               "flow FR→X model (TWh)": v["flux_modele_twh"], "flow TYNDP (TWh)": v["flux_tyndp_twh"]}
              for a, d in cal["annees"].items() for x, v in d["rentes"].items()]).round(1)"""),
M("""## 8. Reusing the model (for case A, among others)

The same model answers other questions about France's neighbours. For example, the slope $s$ of case A — how much
the French price falls per GW of batteries — comes from injecting $x$ GW of batteries in France and reading the price
(`capacites={"FR": {...}}`; one weather year, ≈ 30 s):"""),
C("""from pommes_cases.solve import solve_with_extra_constraints
m = E.modele("bat", 2035, ws, capacites={"FR": {"capacite_batterie": 5000, "capacite_batterie_gwh": 10000}})
lp = solve_with_extra_constraints(m, E.hooks(m))
p5 = E.prix_zones(m, lp)["FR"][1]
p0 = ref["prix"]["FR"][1]
print(f"France with 5 GW / 10 GWh of batteries: daily spread {np.mean([np.ptp(p5[d*24:(d+1)*24]) for d in range(365)]):.1f} "
      f"€/MWh against {np.mean([np.ptp(p0[d*24:(d+1)*24]) for d in range(365)]):.1f} without")"""),
M("""## 9. Going further (mini-projects)

* **The Bay of Biscay project under each price set**: does it pay back, depending on the set, the year and the
  annualisation? Add 2030 and 2040 instead of repeating 2035 over the line's life.
* **Sharing the gain by country**: consumers and producers on each side, and the system operators — who wins, who loses,
  and how firm is the split when prices are not unique?
* **Weather years**: is an interconnector's value made of a few weeks? (the three published years differ a lot)
* **The boundary**: replace the imposed flows to the rest of Europe by exogenous prices — how much does Germany's depth
  depend on it?
* **Calibration**: the 2040 scarcity tranches on the hydrogen turbines are fitted on the TYNDP's published outputs — refit them on another scenario, or replace them with an actual hydrogen network and storage."""),
]

nb = nbf.v4.new_notebook(cells=cells, metadata={"kernelspec": {"name": "python3", "display_name": "Python 3"},
                                                "language_info": {"name": "python"}})
nbf.write(nb, Path(__file__).resolve().parent / "notebook.ipynb")
print("notebook.ipynb écrit")
