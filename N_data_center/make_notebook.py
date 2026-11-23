"""Écrit ``notebook.ipynb`` (sans l'exécuter) : le récit du cas N, en anglais.

    python N_data_center/make_notebook.py
    jupyter nbconvert --to notebook --execute --inplace N_data_center/notebook.ipynb
"""

from pathlib import Path

import nbformat as nbf

M, C = nbf.v4.new_markdown_cell, nbf.v4.new_code_cell
cells = [
M("""# Case N — A data centre on the grid: which flexibilities, which connection, and what does the n-th GW do to the system?

Data centres are the new large consumers: 1.5 % of world electricity in 2024, about 3 % in 2030 (IEA); in France about
10 TWh today and 21 to 32 TWh in 2035 (RTE). The bottleneck is the **grid connection**, not the energy: 18 GW of signed
connection requests at RTE in May 2026, against 5 GW at the end of 2024. Can a data centre be integrated "smoothly",
and what can it offer the system in return?

**What the model sees.** POMMES is an hourly investment and dispatch model. It sees **adequacy**: scarcity hours, load
shedding, prices, and what a large rigid block of demand changes to all of this. It sees **neither frequency, nor
inertia, nor reserves, nor the grid itself** — the "stability" of a sudden loss of load (1,500 MW of data centres
switching at once to backup in Virginia, 10/07/2024, NERC) is outside the model and must be said so.

Two levels:

1. **The site** (price taker): a data centre with 100 MW of requested connection drawing a flat 85 MW, under six
   published French hourly price series. Its levers: backup generators (running cost from the oil and CO₂ prices of
   the scenario behind each price series: €238/MWh in 2030, €318/MWh in 2035, €399/MWh in 2040, €187/MWh under
   TYNDP 2024; 0.69 t CO₂/MWh; ≤ 500 h/yr), UPS (with a wear cost), an optional 2 h battery, compute shifting within the day (3 %), compute
   throttling (30 %, at a cost of lost compute) and shutdown. We build the **merit order** of these levers, then ask the
   **flexible connection** question in three layers: (1) request what you use (85 MW rather than 100); (2) accept
   only C = 80 to 60 MW during the hours of highest French residual demand — who covers the gap, at what cost and with
   how much CO₂?; (3) compare with the avoided upstream reinforcement (CRE charges) or with the time gained while
   waiting for grid works (capacity charge).
2. **The system** (with supply-demand balance, as in case L): 2 to 10 GW of data centres added to France in 2035
   (TYNDP 2026 NT+ fleet, three weather years), as a rigid flat block, with generators, or with flexible compute; plus
   a sensitivity with a quarter less import capacity.

Background note (sources, status of each figure, in French): `note_data_centers.md`. The 29 solves of `grid.py` are
stored in `results.json`; one site solve is run live below."""),
C("""import logging, sys
from pathlib import Path
logging.disable(logging.WARNING)          # pommes reports every parameter left at its default value
import numpy as np, pandas as pd, matplotlib.pyplot as plt
HERE = Path.cwd() if (Path.cwd() / "model.py").exists() else Path.cwd() / "N_data_center"
sys.path.insert(0, str(HERE))
import model as M
from pommes_cases.results import read_results
pd.set_option("display.precision", 1)
plt.rcParams.update({"axes.spines.top": False, "axes.spines.right": False, "figure.dpi": 110})
DOC = read_results(HERE / "results.json")
TAB = DOC["tables"]
print(f"results.json: {DOC['meta']['n_resolutions']} solves, grid commit {DOC['meta']['commit']}, {DOC['meta']['date']}")"""),
M("""## 1. The prices the site faces

Generators and throttling only pay when the price exceeds their cost. How many hours does each series have above the
generators' running cost (oil and CO₂ of the scenario behind the series), above €620/MWh (the default cost of lost
compute), and at the price cap (≥ €1,000/MWh, the price model's shortage hours)?"""),
C("""rows = []
for s in M.SERIES:
    p, cg = s.prix(), s.groupes()
    rows.append({"series": s.id, "mean": p.mean(), "max": p.max(), "generators €/MWh": cg,
                 "h > generators": int((p > cg).sum()), "h > 620": int((p > M.V("calcul_perdu")).sum()),
                 "h at cap": int((p >= M.PLAFOND).sum())})
pd.DataFrame(rows).set_index("series")"""),
M("""## 2. One live solve: the site under the central series

Each configuration is an independent pommes area in the same LP (`pommes_cases.blocks.site_model`). The hook adds the
import limit (P, or C during limited hours), the generators' annual hour cap and the UPS wear cost."""),
C("""cs = [M.Config("rigid"), M.Config("generators", ["groupes"]), M.Config("existing", ["groupes", "onduleurs", "deplacable", "bridage", "arret"]),
      M.Config("c60_n177", ["groupes", "onduleurs", "deplacable", "bridage", "arret"], raccordement=0.6, limitation_h=177)]
df, info = M.site(M.CENTRALE, cs)
print(f"{info['variables']:,} variables, solved in {info['resolution_s']:.1f} s")
df.set_index("config")[["gain_eur", "groupes_mwh", "groupes_heures", "groupes_prix_declenchement", "co2_t"]]"""),
M("""## 3. The merit order of the site's flexibilities, under six price series

Gain = cost of the rigid site − cost with the lever (purchases, fuel, lost compute, wear included), €k per year. Rows
ending in `_sp` redo the computation without the price-cap hours (brought down to the highest remaining price)."""),
C("""m = pd.DataFrame(TAB["merite"])
m = m[m.config != "rigide"]
piv = m.pivot(index="config", columns="serie", values="gain_eur") / 1000
piv.round(0)"""),
C("""g = m[m.config == "groupes_500"].set_index("serie")[["groupes_cout", "groupes_mwh", "groupes_heures", "groupes_prix_declenchement", "co2_t", "h_plafond"]]
L = M.P_MW * M.V("facteur_charge")
cap = L * M.V("capacite_eur_mw")
print(f"Capacity mechanism, generators certified (outside the model, not verified for diesel backup): {cap / 1e3:,.0f} k€/yr; "
      f"primary reserve, 25 MW battery: {M.V('batterie_part') * M.P_MW * M.V('fcr_eur_mw') / 1e3:,.0f} k€/yr; "
      f"battery annuity: {DOC['meta']['cout_batterie_eur_an'] / 1e3:,.0f} k€/yr")
print("capacity / energy of all existing levers, by series:", (cap / m[m.config == "existants"].set_index("serie").gain_eur).round(1).to_dict())
g"""),
M("""**Reading.** On energy prices alone, the generators run only a handful of hours a year under the TYNDP 2026 series
of 2030-2035; storage-like levers (compute shifting, the battery) earn steadily on daily spreads, the UPS little once
its wear is paid. Where the levers earn more (2040, TYNDP 2024, PPE, fos-sur-mer), it comes from the series' most
expensive hours: without the price-cap hours, most of the generators' gain vanishes in three series. A capacity
mechanism would pay 7 times the energy gain under TYNDP 2026 2030-2035, but only 1.4 to 2.4 times under PPE and
TYNDP 2024, and less than energy under the 2040 series and fos-sur-mer — and the two do not add up: they pay for the
same scarcity."""),
M("""## 4. The flexible connection, in three layers

The site requests P = 100 MW and draws L = 85 MW.

1. **Request what you use**: requesting 85 MW avoids 15 MW of reinforcement without any limitation (checked below:
   C = 85 MW during 366 h costs almost nothing).
2. **Flexibility**: the site is guaranteed only C = 80, 70 or 60 MW during the N hours of highest French residual
   demand (N = 85, 177, 366 h: the hours with any curtailment in Duke 2025 for 0.25, 0.5 and 1 % of annual energy).
   These are national peak hours, known in advance — not a local grid constraint. Extra cost is measured against the
   same site without limitation.
3. **Savings**: (85 − C) MW of avoided upstream reinforcement, at the CRE's shared-reinforcement charges (€60-132k/MW,
   €100k/MW central, annuity at 8 % over 40 years), or — as "time gained" — the capacity charge one would pay for a
   firm connection while waiting for grid works (€20-40k/MW/yr, CRE 2025-166). The network tariff only counts if the
   limited hours cover all of its peak hours: they cover 8 to 30 % of them, so it saves nothing."""),
C("""r = pd.DataFrame(TAB["raccordement"])
r["variant"] = r.config.str.rsplit("_c", n=1).str[0]
ref = r[r.raccordement == 1.0].set_index(["serie", "variant"]).cout_total_eur
r["extra_keur"] = (r.cout_total_eur - [ref[(s, "base" if v == "juste" else v)] for s, v in zip(r.serie, r.variant)]) / 1e3
r["mw_avoided"] = (M.L_MW - M.P_MW * r.raccordement).clip(lower=0)
af = M.annuite_renforcement() / M.V("renforcement_eur_mw")
r["breakeven_keur_mw"] = r.extra_keur / (r.mw_avoided * af)
r["per_mw_keur_yr"] = r.extra_keur / r.mw_avoided
print("layer 1 check (C = 85 MW, 366 h), extra cost k€/yr:", r[r.variant == "juste"].set_index("serie").extra_keur.round(1).to_dict())
print(f"layer 1 savings: {(M.P_MW - M.L_MW) * M.annuite_renforcement() / 1e3:.0f} k€/yr of annuity, "
      f"{(M.P_MW - M.L_MW) * M.V('part_capacitaire_eur_mw_an') / 1e3:.0f} k€/yr of capacity charge")
c35 = r[(r.serie == "tyndp2026_NT+_2035") & (r.variant == "base") & (r.raccordement < 1)]
c35.pivot(index="raccordement", columns="limitation_h", values="extra_keur").round(0)"""),
C("""fig, ax = plt.subplots(figsize=(7, 3.6))
for n, d in c35.groupby("limitation_h"):
    d = d.sort_values("raccordement")
    ax.plot(100 * d.raccordement, d.extra_keur, marker="o", label=f"extra cost, N = {n} h")
cs = np.array([85, 80, 70, 60])
ax.plot(cs, (M.L_MW - cs) * M.annuite_renforcement() / 1e3, "k--", label="avoided reinforcement, €100k/MW")
ax.plot(cs, (M.L_MW - cs) * M.V("part_capacitaire_eur_mw_an") / 1e3, "k:", label="time gained, €30k/MW/yr")
ax.set_xlabel("connection C (MW)"); ax.set_ylabel("k€/yr"); ax.invert_xaxis(); ax.legend(frameon=False)
plt.show()"""),
M("""Break-even reinforcement cost (€k/MW, extra cost ÷ avoided MW ÷ annuity factor) and extra cost per avoided MW
(€k/MW/yr, to compare with the €20-40k/MW/yr capacity charge), under all six series where the connection layer is
computed:"""),
C("""b = r[(r.variant == "base") & (r.raccordement < 1)]
display(b.pivot_table(index=["serie", "raccordement"], columns="limitation_h", values="breakeven_keur_mw").round(0))
b.pivot_table(index=["serie", "raccordement"], columns="limitation_h", values="per_mw_keur_yr").round(1)"""),
C("""v = r[(r.serie == "tyndp2026_NT+_2035") & (r.raccordement == 0.6)]
v.set_index(["variant", "limitation_h"])[["extra_keur", "co2_t", "groupes_mwh", "bridage_mwh", "arret_mwh"]].round(0)"""),
M("""**Reading.** Requesting what you use is almost free and avoids 15 MW. Below 85 MW, the generators cover almost all
of the gap as long as their hour cap allows; with a 50 h cap (US rule) or without generators, throttling takes over at
the cost of lost compute. At the CRE's reinforcement charges, the limitation hardly pays beyond 85 h; counted as time
gained (capacity charge while waiting for the works), it often does. The extra cost is lower in 2040, because in many
limited hours the price already exceeds the generators' running cost: they run anyway."""),
M("""## 5. The system: 2 to 10 GW of data centres in France in 2035"""),
C("""s = pd.DataFrame(TAB["systeme"])
cols = ["cout_objectif_meur", "prix_moyen", "heures_rarete", "defaillance_gwh", "export_twh", "co2_total_mt"]
mean = s.groupby("id")[cols].mean()
mean["depth_max"] = s.groupby("id").profondeur_max.max()
mean["margin_gw"] = s.groupby("id").marge_gw.min()
mean["shed_beyond_dc_gw"] = s.groupby("id").delestage_au_dela_gw.max()
mean.round(2)"""),
C("""rig = s[(s.config == "rigide") & (s.import_part == 1.0)].groupby("gw").cout_objectif_meur.mean()
marg = np.diff(rig.values) * 1e6 / (np.diff(rig.index) * 1000 * 8760)
print("marginal system cost of each 2 GW slice (€/MWh):", np.round(marg, 1))
for i in ["groupes_2", "groupes_6", "groupes_10", "flexible_2", "flexible_6", "flexible_10"]:
    gw = float(i.split("_")[1])
    save = rig[gw] - mean.loc[i, "cout_objectif_meur"]
    print(f"{i:12s}: system saves {save:6.1f} M€/yr, {save * 1e3 / (gw * 1000):5.1f} k€/MW/yr")
w = s[(s.id.str.startswith("rigide_")) & (s.ws == "WS037") & (s.gw > 0) & (s.import_part == 1.0)]
print("margin at the tightest hour (WS037), GW:", w.set_index("gw").marge_gw.round(2).to_dict(), "→ depth = 1 − margin / GW")"""),
M("""**Reading.** Most of the added consumption is served by reducing French exports (the fixed TYNDP fleet has a large
nuclear and renewable surplus), so each GW costs the system roughly the average price. Load shedding appears in one
weather year only (WS037). At its tightest hour the margin the system can still serve the data centres is constant,
3.49 GW, whatever their size: the depth asked is 1 − 3.49/GW, 65 % at 10 GW, and would exceed 90 % only beyond 35 GW.
That margin rests on ≈ 22 GW of import always available at an almost flat price and on three weather years: with a
quarter less import, France already sheds 2 GW without data centres, and from 6 GW it lacks more than their whole
consumption (100 % depth, as in EPRI's US regions). Within the three published years and up to 10 GW, the system
asks for at most a 65 % cut — a statement about France in 2035 with a frozen, exporting fleet, not a refutation of
EPRI."""),
M("""## 6. Limits and leads

* **Out of the model**: frequency, inertia, reserves, the grid itself, sudden load losses and the power swings of AI
  training sites. The flexible connection is a proxy (residual-demand hours), not a network study.
* **Connection**: national peak hours known in advance (perfect foresight); real offers limit many more hours
  (≈ 1,000-1,500 h, calendar-based); time gained is only valued through the capacity charge.
* **Costs**: cost of lost compute is a parameter (IEA: ≈ $700/MWh to overprovision for shifting, not an upper bound;
  hardware annuity alone ≈ €740/MWh); UPS wear is taken from a lithium battery (PNNL 2022, €21-40/MWh, an upper
  bound); generators at the wholesale oil price, without a delivery margin.
* **No investment** in the system level; three weather years; neighbours do not react except through the price slope.

Leads (see `card.yaml`): the Irish rule (dispatchable capacity ≥ import capacity, sold on the market), Texas SB 6,
waste heat, location choice by price and CO₂, depth of curtailment with a fleet that is not fixed or with case F's
multi-node model, a calendar-based limitation of 1,000 h, a temperature-dependent load."""),
]
nb = nbf.v4.new_notebook(cells=cells, metadata={"kernelspec": {"name": "python3", "display_name": "Python 3"}})
nbf.write(nb, Path(__file__).resolve().parent / "notebook.ipynb")
print("notebook.ipynb écrit (à exécuter avec nbconvert)")
