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
   published French hourly price series. Its levers: backup generators (€360/MWh, 0.8 t CO₂/MWh, ≤ 500 h/yr), UPS,
   an optional 2 h battery, compute shifting within the day (3 %), compute throttling (30 %, at a cost of lost compute)
   and shutdown. We build the **merit order** of these levers, then ask the **flexible connection** question: if the
   site is only guaranteed C = 60 to 100 % of its requested power during the hours of highest French residual demand,
   who covers the gap, how many hours, at what cost and with how much CO₂?
2. **The system** (with supply-demand balance, as in case L): 2 to 10 GW of data centres added to France in 2035
   (TYNDP 2026 NT+ fleet, three weather years), as a rigid flat block, with generators, or with flexible compute.

Background note (sources, status of each figure, in French): `note_data_centers.md`. The 25 solves of `grid.py` are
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

Generators and throttling only pay when the price exceeds their cost. How many hours does each series have above
€360/MWh (the generators' running cost) and €620/MWh (the default cost of lost compute)?"""),
C("""rows = []
for s in M.SERIES:
    p = s.prix()
    rows.append({"series": s.id, "mean": p.mean(), "max": p.max(), "h > 150": int((p > 150).sum()),
                 "h > 360": int((p > M.V("groupes_cout")).sum()), "h > 620": int((p > M.V("calcul_perdu")).sum())})
pd.DataFrame(rows).set_index("series")"""),
M("""## 2. One live solve: the site under the central series

Each configuration is an independent pommes area in the same LP (`pommes_cases.blocks.site_model`). The hook adds the
import limit (P, or C during limited hours) and the generators' annual hour cap."""),
C("""cs = [M.Config("rigid"), M.Config("generators", ["groupes"]), M.Config("existing", ["groupes", "onduleurs", "deplacable", "bridage", "arret"]),
      M.Config("c60_n177", ["groupes", "onduleurs", "deplacable", "bridage", "arret"], raccordement=0.6, limitation_h=177)]
df, info = M.site(M.CENTRALE, cs)
print(f"{info['variables']:,} variables, solved in {info['resolution_s']:.1f} s")
df.set_index("config")[["gain_eur", "groupes_mwh", "groupes_heures", "groupes_prix_declenchement", "co2_t"]]"""),
M("""## 3. The merit order of the site's flexibilities, under six price series

Gain = cost of the rigid site − cost with the lever (purchases, fuel, lost compute included), €k per year."""),
C("""m = pd.DataFrame(TAB["merite"])
m = m[m.config != "rigide"]
piv = m.pivot(index="config", columns="serie", values="gain_eur") / 1000
piv.round(0)"""),
C("""g = m[m.config == "groupes_500"].set_index("serie")[["groupes_mwh", "groupes_heures", "groupes_prix_declenchement", "co2_t"]]
L = M.P_MW * M.V("facteur_charge")
print(f"Capacity mechanism, generators certified: {L * M.V('capacite_eur_mw') / 1e3:,.0f} k€/yr; "
      f"primary reserve, 25 MW battery: {M.V('batterie_part') * M.P_MW * M.V('fcr_eur_mw') / 1e3:,.0f} k€/yr; "
      f"battery annuity: {DOC['meta']['cout_batterie_eur_an'] / 1e3:,.0f} k€/yr")
g"""),
M("""**Reading.** On energy prices alone, the generators run only a handful of hours a year, except in series with
price-cap hours; storage-like levers (UPS, compute shifting, the battery) earn more because they work on daily spreads.
A capacity mechanism, or primary reserve for the battery, pays an order of magnitude more than energy arbitrage."""),
M("""## 4. The flexible connection

The site requests P = 100 MW and draws 85 MW. It is guaranteed only C during the N hours of highest French residual
demand (N = 85, 177, 366 h: the curtailed hours of Duke 2025 for 0.25, 0.5 and 1 % of annual energy). Extra cost is
measured against the same site connected at 100 %; savings are the annuity of avoided reinforcement (€300k/MW, an
unverified order of magnitude) plus the peak-power part of the transmission tariff (TURPE 7 HTB2, €11.28/kW/yr)."""),
C("""r = pd.DataFrame(TAB["raccordement"])
r["variant"] = r.config.str.rsplit("_c", n=1).str[0]
ref = r[r.raccordement == 1.0].set_index(["serie", "variant"]).cout_total_eur
r["extra_keur"] = (r.cout_total_eur - [ref[(s, v)] for s, v in zip(r.serie, r.variant)]) / 1e3
r["savings_keur"] = r.economie_raccordement_eur.fillna(0) / 1e3
c35 = r[(r.serie == "tyndp2026_NT+_2035") & (r.variant == "base") & (r.raccordement < 1)]
c35.pivot(index="raccordement", columns="limitation_h", values="extra_keur").round(0)"""),
C("""fig, ax = plt.subplots(figsize=(7, 3.6))
for n, d in c35.groupby("limitation_h"):
    d = d.sort_values("raccordement")
    ax.plot(100 * d.raccordement, d.extra_keur, marker="o", label=f"extra cost, N = {n} h")
d = c35.drop_duplicates("raccordement").sort_values("raccordement")
ax.plot(100 * d.raccordement, d.savings_keur, "k--", label="avoided reinforcement + tariff")
ax.set_xlabel("connection C (% of P)"); ax.set_ylabel("k€/yr"); ax.invert_xaxis(); ax.legend(frameon=False)
plt.show()"""),
C("""v = r[(r.serie == "tyndp2026_NT+_2035") & (r.raccordement == 0.6)]
v.set_index(["variant", "limitation_h"])[["extra_keur", "co2_t", "groupes_mwh_limitees", "bridage_mwh_limitees", "arret_mwh"]].round(0)"""),
M("""**Reading.** At C = 90 % the 85 MW site has nothing to cover: requested power exceeds consumed power. Below, the
generators cover almost all of the gap as long as their hour cap allows; with a 50 h cap (US rule) or without
generators, throttling takes over at the cost of lost compute, and the flexible connection stops paying for itself
when the limited hours grow."""),
M("""## 5. The system: 2 to 10 GW of data centres in France in 2035"""),
C("""s = pd.DataFrame(TAB["systeme"])
cols = ["cout_objectif_meur", "prix_moyen", "heures_rarete", "defaillance_gwh", "export_twh", "co2_total_mt"]
mean = s.groupby(["config", "gw", "plafond_h"])[cols].mean()
mean["depth_max"] = s.groupby(["config", "gw", "plafond_h"]).profondeur_max.max()
mean["hours_depth_90"] = s.groupby(["config", "gw", "plafond_h"]).heures_profondeur_90.max()
mean.round(2)"""),
C("""rig = mean.loc["rigide"].reset_index().sort_values("gw")
marg = np.diff(rig.cout_objectif_meur) * 1e6 / (np.diff(rig.gw) * 1000 * 8760)
print("marginal system cost of each 2 GW slice (€/MWh):", np.round(marg, 1))
base = rig.set_index("gw").cout_objectif_meur
for (cfg, gw, cap), row in mean.drop("rigide").iterrows():
    print(f"{cfg:9s} {gw:4.0f} GW (cap {cap:.0f} h): system saves {base[gw] - row.cout_objectif_meur:6.1f} M€/yr, "
          f"{(base[gw] - row.cout_objectif_meur) * 1e3 / (gw * 1000):5.1f} k€/MW/yr")"""),
M("""**Reading.** Most of the added consumption is served by reducing French exports (the fixed TYNDP fleet has a large
nuclear and renewable surplus), so each GW costs the system roughly the average price. Scarcity hours and load
shedding appear in one weather year only; the deepest cut the system asks of the data centres stays well below the
90 % that EPRI finds in several US regions — but the French fleet here is fixed at the TYNDP 2035 level, without any
reinforcement or plant closure."""),
M("""## 6. Limits and leads

* **Out of the model**: frequency, inertia, reserves, the grid itself, sudden load losses and the power swings of AI
  training sites. The flexible connection is a proxy (residual-demand hours), not a network study.
* **Costs**: reinforcement cost without a read source (`mémoire`); cost of lost compute is a parameter (IEA upper bound
  ≈ $700/MWh); generator running cost recomputed from fuel and CO₂ (€300-400/MWh).
* **No investment** in the system level; perfect foresight; neighbours do not react except through the price slope.

Leads (see `card.yaml`): the Irish rule (dispatchable capacity ≥ import capacity, sold on the market), Texas SB 6,
waste heat, location choice by price and CO₂, depth of curtailment with a fleet that is not fixed."""),
]
nb = nbf.v4.new_notebook(cells=cells, metadata={"kernelspec": {"name": "python3", "display_name": "Python 3"}})
nbf.write(nb, Path(__file__).resolve().parent / "notebook.ipynb")
print("notebook.ipynb écrit (à exécuter avec nbconvert)")
