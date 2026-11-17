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
exchanges with countries beyond the seven zones are TYNDP's, imposed. **A textbook case, not a forecast.**

The full grid (30 solves, ≈ 25 min) is in `grid.py` → `results.json`; this notebook solves a few points live (one
weather year, ≈ 2 min) and reads the rest. Everything runs offline from a clone of the repository."""),
C("""import logging, sys
from pathlib import Path
logging.disable(logging.WARNING)          # pommes reports every parameter left at its default value
import numpy as np, pandas as pd, matplotlib.pyplot as plt
HERE = Path.cwd() if (Path.cwd() / "model.py").exists() else Path.cwd() / "F_interconnexion"
sys.path.insert(0, str(HERE))
import model as M, figures as F
from pommes_cases import europe as E
from pommes_cases.results import read_results
pd.set_option("display.precision", 1)
plt.rcParams.update({"axes.spines.top": False, "axes.spines.right": False, "figure.dpi": 110})
RES = read_results(HERE / "results.json")"""),
M("""## 1. The formula on published prices

One MW of line in each direction, used whenever prices differ, earns $\\sum_t |p_X - p_{FR}|$ over the year: the
congestion rent per MW. No model, just two price series. `model.rentes_jeux` computes it for every published series
that has France and the neighbour under the same scenario and weather year (TYNDP 2024, TYNDP 2026 NT+, POMMES on
TYNDP 2026), and compares it with the annualised cost of one MW of line, taken from the Bay of Biscay project
(€3.1bn for 2.2 GW, regulators' figure of 2023; 4 %, 40 years, 1 %/yr O&M):"""),
C("""print(f"annualised cost of one MW of line: {M.cout_annuel_mw() / 1e3:.0f} k€/MW/yr")
J = pd.DataFrame(RES["tables"]["jeux"])
J.assign(rente_k=J.rente_mw / 1e3).groupby(["frontiere", "annee", "jeu"]).rente_k.describe()[["count", "min", "50%", "max"]]"""),
C("""fig = F.figure_rentes(RES, "en")"""),
M("""The rent spans a factor of two to four across price sets for the same year — the *same line, several futures* of
the whole series of cases. In the POMMES set it follows the gas price almost linearly: the rent is the gap between
nuclear France and neighbours where gas sets the price more often."""),
C("""P = J[(J.jeu == "etage1_tyndp2026") & J.scenario.str.contains("_g")].copy()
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
M("""**Reading.** For one gigawatt, all methods agree within about ten per cent. The more gigawatts, the more the
exogenous price overstates: in the multi-node model the neighbour's price moves towards the French one, and each new
gigawatt finds a smaller gap. The France-alone model keeps the full gap on the neighbour's side. The neighbour's
*depth* decides how fast the gap closes — compare Spain (a peninsula, few other links) with Germany (meshed with ten
countries).

Who pockets what? The rent collected on the border by the system operators *falls* in the multi-node model as capacity
grows (the gaps close), while it *rises* seen from France alone (more capacity, same gap):"""),
C("""R = pd.DataFrame(RES["tables"]["lignes"])
for x in ("ES", "DE"):
    print(x, R[(R.frontiere.isin(["", x])) & R.config.isin(["europe", "france_miroir"])]
          .pivot_table(index="delta_gw", columns="config", values=f"rente_realisee_FR{x}").div(1e6).round(0).to_dict())"""),
M("""## 4. Does the line pay back?

Annualised, the Bay of Biscay project costs about 85 k€ per MW and year. Removing its 2.2 GW from the 2035 system
(the TYNDP's *take one out at a time* test) and comparing with its annuity:"""),
C("""cl = M.cout_annuel_mw() * 1000 / 1e6
for c in ("europe", "france_miroir", "france_tyndp"):
    r = R[(R.config == c) & (R.frontiere == "ES") & (R.delta_gw == -2.2)]
    if len(r):
        print(f"{c:15s} loss without 2.2 GW: {-r.gain.iloc[0] / 1e6:5.0f} M€/yr against an annuity of {2.2 * cl:.0f} M€/yr")"""),
M("""## 5. The model against TYNDP (calibration)

The multi-node model is not TYNDP's model: no hydrogen network or storage, no plant dynamics. `calage.py` compares the
seven zones with the published TYNDP 2026 NT+ prices. 2030 fits well, 2035 reasonably; in 2040 the TYNDP has scarcity
hours (its hydrogen turbines keep a margin) that this model does not reproduce, so its 2040 rents are far lower."""),
C("""import json
cal = json.loads((HERE / "calage.json").read_text())
pd.DataFrame([{"year": a, "zone": z, **{k: v[k] for k in ("prix_modele", "prix_tyndp", "correlation")}}
              for a, d in cal["annees"].items() for z, v in d["zones"].items()]).pivot(index="zone", columns="year")"""),
M("""## 6. Reusing the model (for case A, among others)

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
M("""## 7. Going further (mini-projects)

* **The Bay of Biscay project under each price set**: does it pay back, depending on the set and the year?
* **Sharing the rent**: consumers and producers on each side, and the system operators — who wins, who loses?
* **Weather years**: is an interconnector's value made of a few weeks? (the three published years differ a lot)
* **The boundary**: replace the imposed flows to the rest of Europe by exogenous prices — how much does Germany's depth
  depend on it?
* **Calibration**: why does the 2040 model miss TYNDP's scarcity hours? Try a margin on the hydrogen turbines."""),
]

nb = nbf.v4.new_notebook(cells=cells, metadata={"kernelspec": {"name": "python3", "display_name": "Python 3"},
                                                "language_info": {"name": "python"}})
nbf.write(nb, Path(__file__).resolve().parent / "notebook.ipynb")
print("notebook.ipynb écrit")
