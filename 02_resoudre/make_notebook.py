"""Écrit ``notebook.ipynb`` (sans l'exécuter) : le récit du cas 2, en anglais.

    python 02_resoudre/make_notebook.py
    jupyter nbconvert --to notebook --execute --inplace 02_resoudre/notebook.ipynb
"""

from pathlib import Path

import nbformat as nbf

M, C = nbf.v4.new_markdown_cell, nbf.v4.new_code_cell
cells = [
M("""# Case 2 — Solve faster without changing the decision

To decide how much **peaking turbine** and how many **batteries** to add to the French fleet of 2035, a model has to
see several weather years at once, and it gets heavy. Which solution method gives an almost-as-good decision, faster:
grouping hours, splitting the problem by weather year (Benders decomposition), or both? How far can one simplify
before the decision changes?

**Scope, said once.** France in 2035 alone (no neighbours), TYNDP 2026 NT+ fleet fixed except the turbine and the
batteries, weather years of the PECD 2026 sharing these two capacities, lakes on a yearly budget, perfect foresight.
What is judged is the *method*, not the fleet. **A textbook case, not a forecast.**

**Plan.** (1) one weather year solved live; (2) the methods and the verdict under two futures (a power cut costs
3,000 or 20,000 €/MWh); (3) the band of near-optimal decisions; (4) why 2-hour blocks do worse than 3-hour blocks at
20,000 €/MWh; (5) size: 3, 10 and 30 weather years; (6) duals, and what the turbine earns; (7) the graphical method;
(8) for fast groups: your own Benders, and other criteria.

The heavy computations (30 solves, ≈ 40 min) are done by `grid.py` and stored in `results.json`; this notebook
solves **one weather year at most** live (≈ 1 min in all, 1.5 GB: fine on Colab or an 8 GB laptop)."""),
C("""import logging, sys, json
from pathlib import Path
logging.disable(logging.WARNING)
import numpy as np, pandas as pd, matplotlib.pyplot as plt
HERE = Path.cwd() if (Path.cwd() / "model.py").exists() else Path.cwd() / "02_resoudre"
sys.path.insert(0, str(HERE))
import model as M
from pommes_cases.results import read_results
R = read_results(HERE / "results.json")
T = {k: pd.DataFrame(v) for k, v in R["tables"].items()}
pd.set_option("display.precision", 3)
plt.rcParams.update({"axes.spines.top": False, "axes.spines.right": False, "figure.dpi": 110})
print(f"year {M.ANNEE}; futures {M.FUTURS} €/MWh; turbine {M.cout_turbine():,.0f} €/MW/yr, "
      f"{M.cout_variable_turbine():.1f} €/MWh; batteries {M.couts_batteries()[0]:,.0f} €/MW/yr + {M.couts_batteries()[1]:,.0f} €/MWh/yr")"""),
M("""## 1. One weather year, live

`M.resoudre(weather_years, future, method)` builds the model in `pommes_craft` and solves it. One weather year (WS032,
a mild one) under both futures:"""),
C("""live = pd.DataFrame([M.resoudre(["WS032"], f) for f in M.FUTURS])
live[["futur", "defaillance", "variables", "temps_s", "cout_meur", "turbine_gw", "batteries_gw", "batteries_gwh", "delestage_gwh_an"]]"""),
M("""A mild year alone builds little or no turbine: with a cut at 3,000 €/MWh, a MW of turbine pays only if it avoids
more than `annual cost / (3000 − variable cost)` ≈ 19 hours of cuts a year. That is why the core uses the **three weather
years published by the TYNDP 2026 for 2035** (WS032, WS037, WS059), which share the same capacities.

The same year, grouped by blocks of 3 consecutive hours (`relax_hours` of pommes): the problem becomes more permissive,
so its cost is a **lower bound** of the true cost; then its decision is **replayed** hour by hour."""),
C("""b = M.resoudre(["WS032"], "B", "blocs", bloc=3)
rej = M.cout_decision(["WS032"], "B", b["turbine_gw"], (b["batteries_gw"], b["batteries_gwh"]))
exact = live.set_index("futur").loc["B", "cout_meur"]
print(f"3-h blocks: lower bound {b['cout_meur']:,.1f} M€ <= exact {exact:,.1f} M€; "
      f"its decision replayed hourly: {rej['cout_rejoue_meur']:,.1f} M€ (+{(rej['cout_rejoue_meur']/exact-1)*100:.3f} %)")"""),
M("""## 2. The methods and the verdict (three weather years, from `results.json`)

- **monolith**: the whole problem, every hour of every weather year, solved at once (HiGHS);
- **blocks of 2, 3, 6, 24 h** (`relax_hours`): a lower bound; the decision is replayed hourly to get its true cost;
- **Benders** (`pommes.solver.solve_benders`): a master problem chooses the capacities, one subproblem per weather year
  runs the hourly dispatch and returns a cut; `tol` is the gap allowed between the two bounds;
- **multi-fidelity Benders**: Benders on 24-h blocks, then 6-h blocks, then hourly, each level starting from the cuts of
  the previous one.

A decision is **in the band** if its cost, replayed hourly, is within 0.1 % of the optimum."""),
C("""cols = ["futur", "methode", "bloc_h", "tol", "temps_s", "memoire_go", "iterations", "turbine_gw", "batteries_gw",
        "batteries_gwh", "surcout_pct", "dans_la_bande"]
T["coeur"][cols]"""),
M("""**Verdict.** At 3,000 €/MWh, 2-hour blocks are enough (in the band); 3-hour blocks fall just outside. At
20,000 €/MWh, no block size is enough: the turbine is sized on a single peak of one year, which blocks smooth out. The
block size that suffices depends on the *second* decision, the batteries, which blocks trim (section 4). Benders at
`tol = 1e-4` always stays in the band."""),
M("""## 3. The band of near-optimal decisions

With two decisions, the band is drawn along the turbine: **the turbine is imposed, the batteries are re-optimised** over
the three years together; the curve is the extra cost of the best battery choice for each turbine. A method's point is
placed at its turbine and at the hourly cost of its *full* decision (turbine and batteries): a point above the curve
means its batteries cost something too."""),
C("""fig, axes = plt.subplots(1, 2, figsize=(11, 4))
for ax, f in zip(axes, M.FUTURS):
    bd = T["bande"][(T["bande"].futur == f) & T["bande"].turbine_gw.notna()].sort_values("turbine_gw")
    ax.plot(bd.turbine_gw, bd.surcout_pct, "o-", color="0.4", label="band (batteries re-optimised)")
    ax.axhline(0.1, color="0.6", ls=":", lw=1)
    co = T["coeur"][(T["coeur"].futur == f) & T["coeur"].surcout_pct.notna()]
    for _, r in co.iterrows():
        lab = f"{int(r.bloc_h)} h" if r.methode == "blocs" else (r.methode if pd.isna(r.tol) else f"{r.methode} {r.tol:g}")
        ax.scatter(r.turbine_gw, max(r.surcout_pct, 1e-3), s=25)
        ax.annotate(f"{lab}, {r.temps_s:.0f} s", (r.turbine_gw, max(r.surcout_pct, 1e-3)), fontsize=7, xytext=(3, 3), textcoords="offset points")
    ax.set_yscale("log"); ax.set_ylim(1e-3, 30)
    ax.set_title(f"future {f}: cut at {M.FUTURS[f]:,.0f} €/MWh"); ax.set_xlabel("turbine (GW)"); ax.set_ylabel("extra cost (%)")
axes[0].legend(fontsize=8); plt.tight_layout()"""),
C("""T["bande"][T["bande"].bande_min_gw.notna() | T["bande"].bande_max_gw.notna()]"""),
M("""## 4. Why 2-hour blocks do worse than 3-hour blocks at 20,000 €/MWh

Look at the battery duration (energy / power) each block size chooses: it comes out at the length of the block. Inside
a block, the relaxation only sees averages, so the battery is chosen to shift energy from one block to the next. At
3,000 €/MWh the hourly optimum wants 2-hour batteries: 2-hour blocks match it. At 20,000 €/MWh it wants longer ones,
to cover one long peak: 3-hour blocks come closer than 2-hour blocks. Two checks rule out an artefact: shifting the
blocks by one hour, and replaying the turbine alone with the batteries re-optimised."""),
C("""co = T["coeur"][T["coeur"].methode.isin(["monolithe", "blocs"])].copy()
co["duree_h"] = co.batteries_gwh / co.batteries_gw.where(co.batteries_gw > 0)
display(co[["futur", "methode", "bloc_h", "turbine_gw", "batteries_gw", "batteries_gwh", "duree_h", "surcout_pct", "surcout_batteries_libres_pct"]])
T["alignement"]"""),
M("""## 5. Size: 3, 10 and 30 weather years (future A)

The monolith grows with every weather year; Benders adds one subproblem per year and its iteration count barely
moves. Times are medians of three runs on three years, single runs otherwise."""),
C("""T["taille"][["methode", "annees", "tol", "temps_s", "memoire_go", "variables", "iterations", "gap", "turbine_gw", "batteries_gw"]]"""),
M("""## 6. Duals, and what the turbine earns

The slope of a Benders cut is made of dual values: the value of one more MW of turbine in each weather year. At the
optimum, their sum equals the annual cost of the turbine times the number of years. The same duality says the turbine
earns, on the model's prices (the duals of the supply-demand balance), exactly its annual cost: mostly in the few
hours priced at the cost of a cut."""),
C("""display(T["duales"]); T["revenu"]"""),
M("""## 7. The graphical method (for the group member who does not code)

`residu_3_annees.csv` holds the residual demand of the three years (demand − must-run − wind and sun − available
nuclear − existing thermal); `methode_graphique.xlsx` sorts it and reads the turbine at the number of hours where a MW
pays. Counting lakes, pumped storage and demand response at full power at the peak, or not at all, brackets the
answer: the gap is the limited energy of lakes and storage, which only the linear programme sees."""),
C("""res = pd.read_csv(HERE / "residu_3_annees.csv")
mono = np.sort(res.residu_mw.to_numpy())[::-1] / 1e3
plt.figure(figsize=(7, 3)); plt.plot(np.arange(1, len(mono) + 1) / 3, mono)
plt.xscale("log"); plt.xlabel("hours per year (log)"); plt.ylabel("residual demand (GW)"); plt.title("duration curve, 3 weather years")
T["methode_graphique"][["futur", "seuil_h_an", "flexibilites_comptees", "turbine_gw"]]"""),
M("""## 8. For fast groups

**Your own Benders.** `M.sous_problemes(years, future)` gives one linear programme per weather year where turbine and
batteries are fixed by three equality constraints; `M.evaluer(lp, x)` returns the cost of that year and its slopes
(the duals of those constraints). Write the master (linopy: three capacities, one cost per year) and the loop; a
solution is in `benders_maison.py`. One weather year:"""),
C("""import importlib.util
spec = importlib.util.spec_from_file_location("benders_maison", HERE / "benders_maison.py")
bm = importlib.util.module_from_spec(spec); spec.loader.exec_module(bm)
r = bm.benders_maison(["WS032"], "A", tol=1e-3, verbeux=False)
print({k: round(v, 3) if isinstance(v, float) else v for k, v in r.items() if k != "historique"})"""),
M("""**Average year, or worst year?** The core minimises the average cost over the weather years, with equal weights.
Change the objective (a few lines on `annualised_totex` before the solve): the official weights of the weather years,
the worst year (one variable above the cost of every year), the mean of the worst years (a CVaR). Does the turbine
leave the band? Can `solve_benders` take these objectives, and can your own Benders?

**Links.** With case 1 (economics): does the turbine pay on energy prices alone? With case 3 (modelling): does a
modelling simplification (weekly lakes, a nuclear ramp) move the turbine more than the gap between solution methods?
The weekly lakes are already measured:"""),
C("""T["lacs"]"""),
]
nb = nbf.v4.new_notebook()
nb["cells"] = cells
nb["metadata"] = {"kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"}}
nbf.write(nb, Path(__file__).resolve().parent / "notebook.ipynb")
print("notebook.ipynb écrit")
