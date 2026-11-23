"""Écrit ``notebook.ipynb`` (sans l'exécuter) : le récit du cas 2, en anglais.

    python 02_resoudre/make_notebook.py
    jupyter nbconvert --to notebook --execute --inplace 02_resoudre/notebook.ipynb

Le notebook résout en direct une seule année météo (WS032) ; tout le reste vient de ``results.json``. Les verdicts
sont calculés dans les cellules à partir de ``results.json``, pas écrits d'avance. Les tables de ``results.json`` ont
des colonnes et des valeurs en français : la fonction ``en`` du notebook les traduit à l'affichage.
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
at most** live. Measured on the course laptop, a series of one-year solves in one process takes about 0.7 GB of
physical footprint and 2.3 to 2.8 GB of resident memory: fine on Colab or an 8 GB laptop. Three weather years in one
process take 1.0 GB and 3.1 GB; do not run `grid.py` on an 8 GB laptop (6.1 GB of resident memory).

**Data and licences.** Fleet, demand and electric-vehicle charging come from the TYNDP 2026 (« TYNDP 2026 Scenarios »,
ENTSO-E & ENTSOG, draft of June 2026, CC BY 4.0); capacity factors and temperature from the PECD 2026 (Copernicus
Climate Change Service (C3S), Pan-European Climate Database v4.2, CC BY 4.0). `residu_3_annees.csv` and the « résidu »
sheet of `methode_graphique.xlsx` hold data derived from both: cite both attributions when reusing them. The exact
attributions are in `results.json` (printed below)."""),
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
SEUIL = R["meta"]["seuil_bande"] * 100  # the band threshold, in % of the optimum

# results.json speaks French: column names and values are translated for display only
COLS = {"futur": "future", "methode": "method", "bloc_h": "block_h", "temps_s": "time_s", "memoire_go": "memory_gb",
        "memoire_depart_go": "memory_at_start_gb", "cout_meur": "cost_meur", "cout_modele_pct": "method_cost_pct",
        "turbine_gw": "turbine_gw", "batteries_gw": "batteries_gw", "batteries_gwh": "batteries_gwh",
        "surcout_pct": "extra_cost_pct", "dans_la_bande": "in_band", "ecart_rejeu_pct": "replay_gap_pct",
        "ecart_garanti_pct": "guaranteed_gap_pct", "duree_batteries_h": "battery_hours",
        "surcout_batteries_libres_pct": "extra_cost_turbine_alone_pct", "decaler_h": "shift_h",
        "cout_relache_meur": "relaxed_cost_meur", "cout_rejoue_meur": "replayed_cost_meur",
        "bande_min_gw": "band_min_gw", "bande_max_gw": "band_max_gw", "seuil_pct": "threshold_pct",
        "ws": "weather_year", "valeur_eur_mw": "value_eur_per_mw", "part_pct": "share_pct",
        "cout_annuel_x_annees": "annual_cost_times_years", "ecart_relatif": "relative_gap",
        "revenu_eur_mw_an": "revenue_eur_per_mw_yr", "revenu_hors_coupures_eur_mw_an": "revenue_without_cut_hours",
        "heures_au_cout_de_coupure_an": "hours_at_cut_cost_per_yr", "heures_de_marche_an": "running_hours_per_yr",
        "cout_annuel_eur_mw_an": "annual_cost_eur_per_mw_yr", "annees": "weather_years", "lacs": "lakes",
        "delestage_gwh_an": "unserved_gwh_per_yr", "cout_decision_coeur_meur": "core_decision_replayed_meur",
        "regret_pct": "core_decision_regret_pct", "seuil_h_an": "threshold_h_per_yr", "rang": "rank",
        "residu_au_rang_gw": "residual_at_rank_gw", "flexibilites_comptees": "flexibility_counted",
        "defaillance": "cut_cost_eur_mwh", "variables": "variables", "iterations": "iterations", "gap": "gap",
        "tol": "tol"}
VALS = {"monolithe": "monolith", "blocs": "blocks", "benders": "Benders", "multi_fidelite": "multi-fidelity",
        "annee": "yearly", "semaine": "weekly", "somme": "sum", "effacements seuls": "demand response only",
        "lacs, STEP et effacements à leur puissance": "lakes, pumped storage, demand response at full power"}

def en(df):
    \"\"\"A table of results.json with English column names and values (display only).\"\"\"
    out = df.copy()
    for col in out.columns:  # every column holding text (object or string dtype, depending on pandas)
        if out[col].map(lambda v: isinstance(v, str)).any():
            out[col] = out[col].map(lambda v: VALS.get(v, v) if isinstance(v, str) else v)
    return out.rename(columns=COLS)

print(f"year {M.ANNEE}; futures {M.FUTURS} €/MWh; turbine {F:,.0f} €/MW/yr and {c:.1f} €/MWh; "
      f"batteries {M.couts_batteries()[0]:,.0f} €/MW/yr + {M.couts_batteries()[1]:,.0f} €/MWh/yr")
meta = R["meta"]
print(f"results.json: {meta['n_resolutions']} solves, commit {meta['commit']}, {meta['date']}, {meta['versions']}")
for name, d in meta["donnees"].items():
    print(f"data {name}: {d['licence']}, {d['attribution']}")"""),
M("""## 1. One weather year, live

`M.resoudre(weather_years, future, method)` builds the model with `pommes_craft` and solves it with HiGHS. One weather
year (WS032) under both futures:"""),
C("""live = pd.DataFrame([M.resoudre(["WS032"], f) for f in M.FUTURS])
en(live[["futur", "defaillance", "variables", "temps_s", "memoire_go", "cout_meur", "turbine_gw", "batteries_gw",
         "batteries_gwh", "delestage_gwh_an"]])"""),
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

Every decision, the monolith's included, is replayed hourly. A decision is **in the band** if that replayed cost is
within 0.1 % of the optimum (`extra_cost_pct`). `method_cost_pct` is the cost the method itself reports, compared with
the optimum: negative for blocks, a lower bound. All times come from the same grid run on a shared laptop; the same
solve can vary by a factor of up to 4 from one grid run to the next (the monolith of future B: 52.5 s in the previous
run, 13.3 s in this one), while repeated runs within one grid stay within 2 %. Compare methods within one grid run."""),
C("""cols = ["futur", "methode", "bloc_h", "tol", "temps_s", "memoire_go", "iterations", "cout_modele_pct", "turbine_gw",
        "batteries_gw", "batteries_gwh", "surcout_pct", "dans_la_bande", "ecart_rejeu_pct"]
en(T["coeur"][cols])"""),
C("""for f in M.FUTURS:
    co = T["coeur"][T["coeur"].futur == f]
    ok = co[co.dans_la_bande == True]
    blocs = [int(x) for x in ok[ok.methode == "blocs"].bloc_h]
    exacts = [VALS.get(m, m) + ("" if pd.isna(t) else f" {t:g}") for m, t in ok[ok.methode != "blocs"][["methode", "tol"]].values]
    print(f"future {f} ({M.FUTURS[f]:,.0f} €/MWh): in the band: {', '.join(exacts)}; "
          f"block sizes in the band: {', '.join(f'{x} h' for x in blocs) or 'none'}")"""),
M("""**Does the verdict depend on where the blocks fall?** The 2-hour blocks are also solved shifted by one hour, so that
they no longer cut the peaks at the same hours. The margin is how much of the threshold is left."""),
C("""al = T["alignement"].copy()
al["margin_pct_of_threshold"] = (SEUIL - al.surcout_pct) / SEUIL * 100
en(al[["futur", "decaler_h", "turbine_gw", "batteries_gw", "batteries_gwh", "surcout_pct", "dans_la_bande",
       "margin_pct_of_threshold", "ecart_garanti_pct"]])"""),
M("""**Verdict.** At 3,000 €/MWh, the decision of 2-hour blocks stays in the band, narrowly, depending on how the blocks
fall: the margin shrinks a lot when they are shifted by one hour. 3-hour blocks fall outside the band. At 20,000 €/MWh,
no block size is enough: the decision depends on the rarest hours of one weather year, which blocks smooth out. Benders
and multi-fidelity stay in the band **by construction**: their gap tolerance (1e-4) is below the band threshold (1e-3),
and their replayed decision costs their upper bound.

The band itself is known only thanks to the exact methods. Without the monolith, blocks only have their own lower bound
and the replayed cost of their decision: `guaranteed_gap_pct` above is all they can promise on their own, several times
the threshold."""),
M("""## 3. The band of near-optimal decisions

There are two decisions, so the band is drawn along the turbine: **the turbine is imposed, the batteries are
re-optimised** over the three years together, and the curve is the extra cost of the best battery choice for each
turbine. A method's point is placed at its turbine and at the hourly cost of its *whole* decision, turbine and
batteries: a point above the curve means its batteries cost something too. Open circles: 2-hour blocks shifted by one
hour. The band's limits are read on the chords between points; the cost is convex, so the true band is a little
wider."""),
C("""fig, axes = plt.subplots(1, 2, figsize=(11, 4))
for ax, f in zip(axes, M.FUTURS):
    bd = T["bande"][(T["bande"].futur == f) & T["bande"].turbine_gw.notna()].sort_values("turbine_gw")
    ax.plot(bd.turbine_gw, bd.surcout_pct.clip(lower=1e-3), "o-", color="0.5", label="band: batteries re-optimised")
    ax.axhline(SEUIL, color="0.6", ls=":", lw=1)
    co = T["coeur"][(T["coeur"].futur == f) & T["coeur"].surcout_pct.notna()]
    for i, (_, r) in enumerate(co.iterrows()):
        lab = f"{int(r.bloc_h)} h" if r.methode == "blocs" else VALS.get(r.methode, r.methode) + ("" if pd.isna(r.tol) else f" {r.tol:g}")
        y = max(r.surcout_pct, 1e-3)
        ax.scatter(r.turbine_gw, y, s=25)
        ax.annotate(f"{lab}, {r.temps_s:.0f} s", (r.turbine_gw, y), fontsize=7, xytext=(4, 4 if i % 2 else -10),
                    textcoords="offset points")
    for _, r in T["alignement"][(T["alignement"].futur == f) & (T["alignement"].decaler_h > 0)].iterrows():
        ax.scatter(r.turbine_gw, max(r.surcout_pct, 1e-3), s=40, facecolors="none", edgecolors="k")
        ax.annotate("2 h shifted", (r.turbine_gw, max(r.surcout_pct, 1e-3)), fontsize=7, xytext=(4, 6),
                    textcoords="offset points")
    ax.set_yscale("log"); ax.set_ylim(1e-3, 50)
    ax.set_title(f"future {f}: a cut costs {M.FUTURS[f]:,.0f} €/MWh"); ax.set_xlabel("turbine (GW)")
    ax.set_ylabel("extra cost vs optimum (%)")
axes[0].legend(fontsize=8); plt.tight_layout()"""),
C("""en(T["bande"][T["bande"].bande_min_gw.notna() | T["bande"].bande_max_gw.notna()][["futur", "bande_min_gw", "bande_max_gw", "seuil_pct"]])"""),
M("""## 4. Why 2-hour blocks do worse than 3-hour blocks at 20,000 €/MWh

Look at the battery duration (energy divided by power) each method chooses. With blocks, it often comes out at a whole
multiple of the block length: in the relaxed problem, a battery charges and discharges by whole blocks, which can push
it there. At 3,000 €/MWh the hourly optimum wants 2-hour batteries, which 2-hour blocks give. At 20,000 €/MWh it wants
batteries of about 3.4 hours, to get through the long peak of WS037: 3-hour blocks give 3-hour batteries, the closest;
2-hour blocks give 2-hour batteries, too short, and their decision builds more turbine to make up for them.

This is an **observation on these decisions, not a law**: the 2-hour blocks shifted by one hour at 3,000 €/MWh give
batteries of about 2.6 hours, not a multiple of 2 (second table)."""),
C("""co = T["coeur"][T["coeur"].methode.isin(["monolithe", "blocs"])]
display(en(co[["futur", "methode", "bloc_h", "turbine_gw", "batteries_gw", "batteries_gwh", "duree_batteries_h",
               "surcout_pct", "surcout_batteries_libres_pct"]]))
en(T["alignement"][["futur", "decaler_h", "turbine_gw", "batteries_gw", "batteries_gwh", "duree_batteries_h"]])"""),
M("""Two checks rule out an artefact. **The way of replaying**: replaying the monolith's own decision gives back the
optimum (`replay_gap_pct` is zero for it in section 2), and replaying the turbine of each block size alone, with the
batteries re-optimised (`extra_cost_turbine_alone_pct`), separates what the turbine costs from what the batteries cost.
**The alignment of the blocks**: shifting the 2-hour blocks by one hour, so that they no longer cut the peak of WS037 at
the same hours, changes their batteries and their extra cost, but not the order of 2-hour and 3-hour blocks at
20,000 €/MWh. The table shows where each decision loses, weather year by weather year (M€, against the optimum
replayed)."""),
C("""pa = T["par_annee"][T["par_annee"].futur == "B"].copy()
pa["decision"] = [f"blocks {int(b)} h" if m == "blocs" else VALS.get(m, m) for m, b in zip(pa.methode, pa.bloc_h)]
tab = pa.pivot(index="decision", columns="ws", values="ecart_a_l_optimum_meur")
ref = pa[pa.methode == "monolithe"].set_index("ws").cout_rejoue_meur
alB = T["alignement"][T["alignement"].futur == "B"].set_index("decaler_h")
decale = alB.loc[alB.index > 0].iloc[0].cout_rejoue_par_annee_meur
tab.loc["blocks 2 h, shifted by 1 h"] = [decale[w] - ref[w] for w in tab.columns]
tab.columns.name = "weather year"
tab.round(1)"""),
M("""## 5. Size: 3, 10 and 30 weather years (future A)

The monolith grows with every weather year; Benders adds one subproblem per year. Times are medians of three runs on
three years and single runs otherwise; memory is the peak of the process during the solve, which includes what the
process already held when the solve started (`memory_at_start_gb`)."""),
C("""en(T["taille"][["methode", "annees", "tol", "temps_s", "memoire_go", "memoire_depart_go", "variables", "iterations", "gap",
                "turbine_gw", "batteries_gw", "batteries_gwh"]])"""),
M("""## 6. Duals, and what the turbine earns

The slope of a Benders cut is made of dual values: the value of one more MW of turbine in each weather year. At the
optimum, their sum equals the annual cost of the turbine times the number of years (its reduced cost is zero). The same
duality says that the turbine earns, on the model's prices (the duals of the supply-demand balance), exactly its annual
cost: mostly in the few hours priced at the cost of a cut."""),
C("""display(en(T["duales"])); en(T["revenu"])"""),
M("""## 7. The graphical method (for the group member who does not code)

`residu_3_annees.csv` holds the residual demand of the three years: demand minus must-run, wind and sun, available
nuclear and existing thermal plants (semicolon-separated, decimal comma, for a spreadsheet set to French).
`methode_graphique.xlsx` sorts it into a duration curve and reads the turbine at the number of hours per year where a MW
pays. Counting lakes, pumped storage and demand response at full power at the peak, or not at all, brackets turbine +
batteries, the total power the linear programme adds: not the turbine alone, which the linear programme can put below
the lower reading when it also builds batteries. The gap is the limited energy of lakes and storage, which only the
linear programme sees."""),
C("""res = pd.read_csv(HERE / "residu_3_annees.csv", sep=";", decimal=",")
mono = np.sort(res.residu_mw.to_numpy())[::-1] / 1e3
plt.figure(figsize=(7, 3)); plt.plot(np.arange(1, len(mono) + 1) / 3, mono)
plt.xscale("log"); plt.xlabel("hours per year (log scale)"); plt.ylabel("residual demand (GW)")
plt.title("duration curve, 3 weather years")
lp_ = T["coeur"][T["coeur"].methode == "monolithe"].set_index("futur")
g = T["methode_graphique"].copy()
g["lp_turbine_plus_batteries_gw"] = [lp_.loc[f, "turbine_gw"] + lp_.loc[f, "batteries_gw"] for f in g.futur]
en(g[["futur", "seuil_h_an", "rang", "residu_au_rang_gw", "flexibilites_comptees", "turbine_gw",
      "lp_turbine_plus_batteries_gw"]])"""),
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
print(f"own Benders: {r['iterations']} iterations, {r['temps_s']:.0f} s, turbine {r['turbine_gw']:.2f} GW "
      f"(monolith {exact.turbine_gw:.2f}), bounds {r['borne_inf_meur']:,.1f} to {r['borne_sup_meur']:,.1f} M€ "
      f"(monolith {exact.cout_meur:,.1f})")"""),
M("""The turbine may differ from the monolith's while the cost hardly does: around the optimum the cost is flat, which is
why decisions are compared on their cost, not capacity by capacity."""),
M("""**Average year, or worst year?** The core minimises the average cost over the weather years, with equal weights.
Change the objective: the official weights of the weather years, the worst year (one variable above the cost of every
year), the mean of the two worst years. Does the decision stay in the band, judged on its average cost replayed hour by
hour (a turbine inside the band's interval is not enough: its batteries may cost)? What does each criterion gain on
what it targets, compared with the core decision? Can `solve_benders` take these objectives, and can your own Benders?

**Links.** With case 1 (economics): does the turbine pay on energy prices alone, and what is left without the hours of
cuts? With case 3 (modelling): does a simplification of the model push the decision out of the band? Judge it with the
case's criterion, not on the level of the cost: replay the core decision in the model without the simplification, and
compare it with that model's own optimum. The weekly lakes are already measured: they raise the cost level by a few
per cent, yet the core decision, replayed with weekly lakes, stays within the band (`core_decision_regret_pct`)."""),
C("""en(T["lacs"][["lacs", "cout_meur", "surcout_pct", "turbine_gw", "batteries_gw", "batteries_gwh", "delestage_gwh_an",
              "cout_decision_coeur_meur", "regret_pct", "dans_la_bande"]])"""),
]
nb = nbf.v4.new_notebook()
nb["cells"] = cells
nb["metadata"] = {"kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"}}
nbf.write(nb, Path(__file__).resolve().parent / "notebook.ipynb")
print("notebook.ipynb écrit")
