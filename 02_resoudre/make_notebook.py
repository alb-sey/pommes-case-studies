"""Écrit ``notebook.ipynb`` (sans l'exécuter) : le récit du cas 2, en anglais.

    python 02_resoudre/make_notebook.py
    jupyter nbconvert --to notebook --execute --inplace 02_resoudre/notebook.ipynb

Le notebook résout en direct une seule année météo (WS032) ; tout le reste vient de ``results.json``. Les verdicts
sont calculés dans les cellules à partir de ``results.json``, pas écrits d'avance.
"""

from pathlib import Path

import nbformat as nbf

M, C = nbf.v4.new_markdown_cell, nbf.v4.new_code_cell
cells = [
M("""# Case 2 — Solving faster without changing the decision

To decide how much **peaking turbine** and **battery** capacity to add to the French fleet of 2035, a model has to see
several weather years at once, and it becomes heavy. Which solution method gives an almost equally good decision,
faster: grouping hours, splitting the problem by weather year (Benders decomposition), or both? How far can the problem
be simplified before the decision changes?

**Scope, said once.** France in 2035 alone (no exchanges with its neighbours), the TYNDP 2026 NT+ fleet fixed except
the turbine and the batteries, weather years of the PECD 2026 sharing these two capacities. Hydro and nuclear
availability are the same in every weather year; lakes have a yearly water budget; perfect foresight. What is judged is
the *method*, not the fleet. **A textbook case, not a forecast.**

**Plan.** (1) one weather year solved live; (2) the methods and the verdict under two futures, where a power cut costs
3,000 or 20,000 €/MWh; (3) the band of near-optimal decisions; (4) why 2-hour blocks do worse than 3-hour blocks at
20,000 €/MWh; (5) size: 3, 10 and 30 weather years; (6) duals, and what the turbine earns; (7) the graphical method;
(8) for fast groups: your own Benders, and other criteria.

The 30 solves of the grid are done by `grid.py` and stored in `results.json`; this notebook solves **one weather year
at most** live (about 1.5 GB of memory: fine on Colab or an 8 GB laptop)."""),
C("""import logging, sys
from pathlib import Path
logging.disable(logging.WARNING)
import numpy as np, pandas as pd, matplotlib.pyplot as plt
HERE = Path.cwd() if (Path.cwd() / "model.py").exists() else Path.cwd() / "02_resoudre"
sys.path.insert(0, str(HERE))
import model as M
from pommes_cases.results import read_results
R = read_results(HERE / "results.json")
T = {k: pd.DataFrame(v) for k, v in R["tables"].items()}
pd.set_option("display.precision", 3); pd.set_option("display.width", 160)
plt.rcParams.update({"axes.spines.top": False, "axes.spines.right": False, "figure.dpi": 110})
F, c = M.cout_turbine(), M.cout_variable_turbine()
print(f"year {M.ANNEE}; futures {M.FUTURS} €/MWh; turbine {F:,.0f} €/MW/yr and {c:.1f} €/MWh; "
      f"batteries {M.couts_batteries()[0]:,.0f} €/MW/yr + {M.couts_batteries()[1]:,.0f} €/MWh/yr")
print(f"results.json: {R['meta']['n_resolutions']} solves, commit {R['meta']['commit']}, {R['meta']['date']}")"""),
M("""## 1. One weather year, live

`M.resoudre(weather_years, future, method)` builds the model with `pommes_craft` and solves it with HiGHS. One weather
year (WS032) under both futures:"""),
C("""live = pd.DataFrame([M.resoudre(["WS032"], f) for f in M.FUTURS])
live[["futur", "defaillance", "variables", "temps_s", "memoire_go", "cout_meur", "turbine_gw", "batteries_gw",
      "batteries_gwh", "delestage_gwh_an"]]"""),
M("""A MW of turbine pays for itself only if it avoids enough hours of power cuts: its annual cost divided by the cost of a
cut minus its variable cost. One weather year alone says little about such rare hours; that is why the core uses the
**three weather years published by the TYNDP 2026 for 2035** (WS032, WS037, WS059), which share the same capacities."""),
C("""for f, v in M.FUTURS.items():
    print(f"future {f}: a MW of turbine pays if it avoids more than {F / (v - c):.1f} hours of cuts per year")"""),
M("""The same year, solved by blocks of 3 consecutive hours (`relax_hours` of pommes): each block becomes one time step.
The problem becomes more permissive, so its cost is a **lower bound** of the true cost (the true cost cannot go
below it). Its decision is then **replayed** hour by hour, turbine and batteries imposed, to get its true cost."""),
C("""b = M.resoudre(["WS032"], "B", "blocs", bloc=3)
rej = M.cout_decision(["WS032"], "B", b["turbine_gw"], (b["batteries_gw"], b["batteries_gwh"]))
exact = live.set_index("futur").loc["B", "cout_meur"]
print(f"3-h blocks: lower bound {b['cout_meur']:,.1f} M€ <= exact optimum {exact:,.1f} M€")
print(f"its decision (turbine {b['turbine_gw']:.2f} GW, batteries {b['batteries_gw']:.2f} GW / {b['batteries_gwh']:.2f} GWh) "
      f"replayed hourly: {rej['cout_rejoue_meur']:,.1f} M€, {(rej['cout_rejoue_meur'] / exact - 1) * 100:+.3f} %")"""),
M("""## 2. The methods and the verdict (three weather years, from `results.json`)

- **monolith**: the whole problem, every hour of every weather year, solved at once (HiGHS);
- **blocks of 2, 3, 6, 24 h** (`relax_hours`): a lower bound; the decision is replayed hourly to get its true cost;
- **Benders** (`pommes.solver.solve_benders`): a master problem chooses the capacities, one subproblem per weather year
  runs the hourly operation with these capacities fixed and returns a cut (the cost of the year and the value of one
  more MW); `tol` is the gap allowed between the lower and the upper bound;
- **multi-fidelity Benders** (`solve_benders_multi_fidelity`): Benders on 24-hour blocks, then 6-hour blocks, then
  hourly, each level starting from the cuts of the previous one.

Every decision, the monolith's included, is replayed hourly (`cout_decision_meur`). A decision is **in the band** if
that cost is within 0.1 % of the optimum. `cout_modele_pct` is the cost the method itself reports, compared with the
optimum: negative for blocks, a lower bound."""),
C("""cols = ["futur", "methode", "bloc_h", "tol", "temps_s", "memoire_go", "iterations", "cout_modele_pct", "turbine_gw",
        "batteries_gw", "batteries_gwh", "surcout_pct", "dans_la_bande", "ecart_rejeu_pct"]
T["coeur"][cols]"""),
C("""for f in M.FUTURS:
    co = T["coeur"][T["coeur"].futur == f]
    ok = co[co.dans_la_bande == True]
    blocs = [int(x) for x in ok[ok.methode == "blocs"].bloc_h]
    exacts = [m if pd.isna(t) else f"{m} {t:g}" for m, t in ok[ok.methode != "blocs"][["methode", "tol"]].values]
    print(f"future {f} ({M.FUTURS[f]:,.0f} €/MWh): in the band: {', '.join(exacts)}; "
          f"block sizes in the band: {', '.join(f'{x} h' for x in blocs) or 'none'}")"""),
M("""**Verdict.** At 3,000 €/MWh, 2-hour blocks are enough; 3-hour blocks fall outside the band. At 20,000 €/MWh, no block
size is enough: the decision depends on the rarest hours of one weather year, which blocks smooth out. Benders, at
either gap, stays in the band."""),
M("""## 3. The band of near-optimal decisions

There are two decisions, so the band is drawn along the turbine: **the turbine is imposed, the batteries are
re-optimised** over the three years together, and the curve is the extra cost of the best battery choice for each
turbine. A method's point is placed at its turbine and at the hourly cost of its *whole* decision, turbine and
batteries: a point above the curve means its batteries cost something too. The band's limits are read on the chords
between points; the cost is convex, so the true band is a little wider."""),
C("""fig, axes = plt.subplots(1, 2, figsize=(11, 4))
for ax, f in zip(axes, M.FUTURS):
    bd = T["bande"][(T["bande"].futur == f) & T["bande"].turbine_gw.notna()].sort_values("turbine_gw")
    ax.plot(bd.turbine_gw, bd.surcout_pct.clip(lower=1e-3), "o-", color="0.5", label="band: batteries re-optimised")
    ax.axhline(0.1, color="0.6", ls=":", lw=1)
    co = T["coeur"][(T["coeur"].futur == f) & T["coeur"].surcout_pct.notna()]
    for i, (_, r) in enumerate(co.iterrows()):
        lab = f"{int(r.bloc_h)} h" if r.methode == "blocs" else (r.methode if pd.isna(r.tol) else f"{r.methode} {r.tol:g}")
        y = max(r.surcout_pct, 1e-3)
        ax.scatter(r.turbine_gw, y, s=25)
        ax.annotate(f"{lab}, {r.temps_s:.0f} s", (r.turbine_gw, y), fontsize=7, xytext=(4, 4 if i % 2 else -10),
                    textcoords="offset points")
    ax.set_yscale("log"); ax.set_ylim(1e-3, 50)
    ax.set_title(f"future {f}: a cut costs {M.FUTURS[f]:,.0f} €/MWh"); ax.set_xlabel("turbine (GW)")
    ax.set_ylabel("extra cost vs optimum (%)")
axes[0].legend(fontsize=8); plt.tight_layout()"""),
C("""T["bande"][T["bande"].bande_min_gw.notna() | T["bande"].bande_max_gw.notna()][["futur", "bande_min_gw", "bande_max_gw", "seuil_pct"]]"""),
M("""## 4. Why 2-hour blocks do worse than 3-hour blocks at 20,000 €/MWh

Look at the battery duration (energy divided by power) each method chooses. With blocks, it comes out at a whole
multiple of the block length: in the relaxed problem, a battery charges and discharges by whole blocks, so it only pays
to store enough energy for a whole number of blocks at full power. At 3,000 €/MWh the hourly optimum wants 2-hour
batteries, which 2-hour blocks can give. At 20,000 €/MWh it wants batteries of about 3.4 hours, to get through the long
peak of WS037: 3-hour blocks give 3-hour batteries, the closest; 2-hour blocks give 2-hour batteries, too short, and
their decision builds more turbine to make up for them."""),
C("""co = T["coeur"][T["coeur"].methode.isin(["monolithe", "blocs"])]
co[["futur", "methode", "bloc_h", "turbine_gw", "batteries_gw", "batteries_gwh", "duree_batteries_h", "surcout_pct",
    "surcout_batteries_libres_pct"]]"""),
M("""Two checks rule out an artefact. **The way of replaying**: replaying the monolith's own decision gives back the
optimum (`ecart_rejeu_pct` is zero for it in section 2), and replaying the turbine of each block size alone, with the
batteries re-optimised (`surcout_batteries_libres_pct`), separates what the turbine costs from what the batteries cost.
**The alignment of the blocks**: shifting the 2-hour blocks by one hour, so that they no longer cut the peak of WS037 at
the same hours, changes their batteries and their extra cost, but not the order of 2-hour and 3-hour blocks. The second
table shows where each decision loses, weather year by weather year (M€, against the optimum replayed)."""),
C("""display(T["alignement"][["decaler_h", "turbine_gw", "batteries_gw", "batteries_gwh", "surcout_pct"]])
pa = T["par_annee"][T["par_annee"].futur == "B"].copy()
pa["decision"] = [f"blocks {int(b)} h" if m == "blocs" else m for m, b in zip(pa.methode, pa.bloc_h)]
tab = pa.pivot(index="decision", columns="ws", values="ecart_a_l_optimum_meur")
ref = pa[pa.methode == "monolithe"].set_index("ws").cout_rejoue_meur
decale = T["alignement"].set_index("decaler_h").loc[1, "cout_rejoue_par_annee_meur"]
tab.loc["blocks 2 h, shifted by 1 h"] = [decale[w] - ref[w] for w in tab.columns]
tab.round(1)"""),
M("""## 5. Size: 3, 10 and 30 weather years (future A)

The monolith grows with every weather year; Benders adds one subproblem per year. Times are medians of three runs on
three years and single runs otherwise; memory is the peak of the process during the solve, which includes what the
process already held when the solve started (`memoire_depart_go`)."""),
C("""T["taille"][["methode", "annees", "tol", "temps_s", "memoire_go", "memoire_depart_go", "variables", "iterations", "gap",
             "turbine_gw", "batteries_gw", "batteries_gwh"]]"""),
M("""## 6. Duals, and what the turbine earns

The slope of a Benders cut is made of dual values: the value of one more MW of turbine in each weather year. At the
optimum, their sum equals the annual cost of the turbine times the number of years (its reduced cost is zero). The same
duality says that the turbine earns, on the model's prices (the duals of the supply-demand balance), exactly its annual
cost: mostly in the few hours priced at the cost of a cut."""),
C("""display(T["duales"]); T["revenu"]"""),
M("""## 7. The graphical method (for the group member who does not code)

`residu_3_annees.csv` holds the residual demand of the three years: demand minus must-run, wind and sun, available
nuclear and existing thermal plants. `methode_graphique.xlsx` sorts it into a duration curve and reads the turbine at
the number of hours per year where a MW pays. Counting lakes, pumped storage and demand response at full power at the
peak, or not at all, brackets the answer: the gap is the limited energy of lakes and storage, which only the linear
programme sees."""),
C("""res = pd.read_csv(HERE / "residu_3_annees.csv")
mono = np.sort(res.residu_mw.to_numpy())[::-1] / 1e3
plt.figure(figsize=(7, 3)); plt.plot(np.arange(1, len(mono) + 1) / 3, mono)
plt.xscale("log"); plt.xlabel("hours per year (log scale)"); plt.ylabel("residual demand (GW)")
plt.title("duration curve, 3 weather years")
T["methode_graphique"][["futur", "seuil_h_an", "rang", "residu_au_rang_gw", "flexibilites_comptees", "turbine_gw"]]"""),
M("""## 8. For fast groups

**Your own Benders.** `M.sous_problemes(years, future)` gives one linear programme per weather year where turbine and
batteries are fixed by three equality constraints; `M.evaluer(lp, x)` returns the cost of that year and its slopes, the
duals of those constraints. Write the master problem (linopy: three capacities, one cost per year) and the loop; a
solution is in `benders_maison.py`. One weather year, future B:"""),
C("""import importlib.util
spec = importlib.util.spec_from_file_location("benders_maison", HERE / "benders_maison.py")
bm = importlib.util.module_from_spec(spec); spec.loader.exec_module(bm)
r = bm.benders_maison(["WS032"], "B", tol=1e-3, verbeux=False)
exact = live.set_index("futur").loc["B"]
print(f"own Benders: {r['iterations']} iterations, turbine {r['turbine_gw']:.2f} GW (monolith {exact.turbine_gw:.2f}), "
      f"bounds {r['borne_inf_meur']:,.1f} to {r['borne_sup_meur']:,.1f} M€ (monolith {exact.cout_meur:,.1f})")"""),
M("""The turbine may differ from the monolith's while the cost hardly does: around the optimum the cost is flat, which is
why decisions are compared on their cost, not capacity by capacity."""),
M("""**Average year, or worst year?** The core minimises the average cost over the weather years, with equal weights.
Change the objective: the official weights of the weather years, the worst year (one variable above the cost of every
year), the mean of the two worst years. Does the turbine leave the band? Can `solve_benders` take these objectives, and
can your own Benders?

**Links.** With case 1 (economics): does the turbine pay on energy prices alone, and what is left without the hours of
cuts? With case 3 (modelling): does a simplification of the model (weekly lakes, a nuclear ramp) move the turbine more
than the gap between solution methods? The weekly lakes are already measured:"""),
C("""T["lacs"]"""),
]
nb = nbf.v4.new_notebook()
nb["cells"] = cells
nb["metadata"] = {"kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"}}
nbf.write(nb, Path(__file__).resolve().parent / "notebook.ipynb")
print("notebook.ipynb écrit")
