"""Écrit ``notebook.ipynb`` (sans l'exécuter) : le récit du cas C, en anglais.

    python C_thermosensibilite/make_notebook.py
    jupyter nbconvert --to notebook --execute --inplace C_thermosensibilite/notebook.ipynb
"""

from pathlib import Path

import nbformat as nbf

M, C = nbf.v4.new_markdown_cell, nbf.v4.new_code_cell
cells = [
M("""# Case C — Temperature sensitivity: what does the winter peak cost, depending on the weather?

In France, every degree less in winter adds gigawatts of electricity demand, mostly because of electric heating. If
the **gas and oil boilers** that still heat homes and offices are replaced by **heat pumps**, that sensitivity grows —
and a heat pump's efficiency (its COP) *drops* precisely when it is coldest.

**The question:** what does this extra winter peak cost the French power system of 2035, and how much does the answer
depend on the winter we happen to get?

**How.** One hourly dispatch of France in 2035 with the TYNDP 2026 *National Trends +* fleet (fixed: no investment),
replayed over the **30 weather years** (WS) of TYNDP 2026. For each weather year: its wind, solar and temperature
(`data/meteo`), and a demand rebuilt from its temperature.

**Scope, said once.** France alone; neighbours summarised by an hourly price that does *not* follow the French weather
(they are not cold when France is), or France isolated. No grid, no plant dynamics, no reserves, no outages; perfect
foresight over the year. Heating is described by its temperature sensitivity, not building by building. **A textbook
case, not a forecast.**

**Plan.** (1) splitting the demand into a fixed and a temperature-sensitive part; (2) heat pumps: how much electricity,
when; (3) one system, two winters, solved live with `pommes_craft` + HiGHS; (4) the cost of the peak over 30 winters;
(5) checks against the published prices; (6) what the 2025 notebook got wrong.

The full grid (18 solves, ≈ 9 min) is in `grid.py` → `results.json`; this notebook solves four weather years live
(≈ 30 s) and reads the rest. Everything runs offline from a clone of the repository."""),
C("""import logging, sys
from pathlib import Path
logging.disable(logging.WARNING)          # pommes reports every parameter left at its default value
import numpy as np, pandas as pd, matplotlib.pyplot as plt
HERE = Path.cwd() if (Path.cwd() / "model.py").exists() else Path.cwd() / "C_thermosensibilite"
sys.path.insert(0, str(HERE))
import model as M, figures as F
from pommes_cases import systeme_fr as S
from pommes_cases.results import read_results
pd.set_option("display.precision", 1)
plt.rcParams.update({"axes.spines.top": False, "axes.spines.right": False, "figure.dpi": 110})
RES = read_results(HERE / "results.json")
WS = pd.DataFrame(RES["tables"]["ws"])"""),
M("""## 1. Splitting the demand

TYNDP 2026 publishes the hourly French demand for **3 weather years only** (WS032, WS037, WS059). To get the 27
others, we regress the published demand on temperature (`model.decomposition`):

* a **calendar** part: one coefficient per hour of the week, one per month;
* a **heating** part: heating degree-hours below 15 °C of a temperature smoothed over 12 h (building inertia), with a
  different slope for each hour of the day, plus two extra slopes below 5 °C and 0 °C;
* a **cooling** part: degree-hours above 20 °C, by hour of the day.

The fixed part is what remains once the temperature-sensitive part is removed; the demand of another weather year is
that fixed part plus the temperature-sensitive part recomputed on *its* temperature."""),
C("""dec = M.decomposition()
print(f"R² = {dec.r2:.3f}, residual std = {dec.rmse_mw/1e3:.2f} GW, "
      f"heating gradient ≈ {-dec.gradient(M.temperature(M.ANNEE, 'WS037'))/1e3:.2f} GW/°C (WS037)")
pd.DataFrame(RES["tables"]["validation"]).set_index("ws")"""),
C("""t60, t37 = M.temperature(M.ANNEE, "WS060"), M.temperature(M.ANNEE, "WS037")
fig, ax = plt.subplots(figsize=(8, 3))
for w, t in (("WS037", t37), ("WS060", t60)):
    ax.plot(np.arange(8760) / 24, pd.Series(M.demande(dec, t) / 1e3).rolling(24).mean(), lw=1, label=w)
ax.set(xlabel="day of the year", ylabel="GW (24-h mean)", title="Rebuilt demand of two weather years (before heat pumps)")
ax.legend(frameon=False);"""),
M("""## 2. Heat pumps: how much electricity, and when

In 2023, gas, fuel oil and LPG heated French homes with **113.6 TWh** (SDES, Ceren data) and offices with ≈ **56 TWh**.
A condensing boiler turns 1 MWh of gas into 0.93 MWh of heat (TYNDP 2026): ≈ **158 TWh of heat** to supply.

A heat pump delivers that heat with a COP that depends on the outdoor temperature. TYNDP 2026 publishes an hourly COP
for France; it is an exact cubic function of the population-weighted temperature (`data/systeme`):"""),
C("""T = np.linspace(-12, 18, 7)
print(pd.Series(M.cop(T), index=T.round(0)).round(2).to_string())
print(f"heat to supply: {M.chaleur_fossile_twh():.0f} TWh_th")"""),
M("""The heat follows the hourly profile of the heating part of the regression, scaled so that an *average* weather year
gets the full heat; a cold year gets more. Electricity = heat / COP, hour by hour (`model.pac`)."""),
C("""norm = M.normalisation(dec)
for w, t in (("WS037", t37), ("WS060", t60)):
    p = M.pac(dec, norm, t, 1.0)
    print(f"{w}: {p.sum()/1e6:.1f} TWh of electricity, peak {p.max()/1e3:.1f} GW at {t[p.argmax()]:.1f} °C, "
          f"seasonal COP {M.chaleur_fossile_twh() * dec.chauffage(t).clip(0).sum() / norm.chauffage_moyen_mwh / (p.sum()/1e6):.2f}")"""),
M("""## 3. One system, two winters — solved live

`pommes_cases.systeme_fr` builds the French system of 2035 from TYNDP 2026 data: nuclear (63 GW, weekly availability
from TYNDP), solar, wind (capacity factors of the weather year), lakes (weekly energy), pumped hydro, gas and oil plants
(fuel and CO₂ of TYNDP 2035), demand response (6.6 GW at 350 €/MWh), electrolysers that consume when power is cheap,
load shedding at 3,000 €/MWh, and exchanges with the neighbours at their hourly price (with a small slope, calibrated
so that the model's French price follows the TYNDP one — hourly correlation 0.95).

Here the central TYNDP winter (WS037) and the coldest of the 30 (WS060), without heat pumps and with all fossil
heating moved to heat pumps: two solves, two weather years each."""),
C("""live = []
for part in (0.0, 1.0):
    b, info, _ = M.resoudre(["WS037", "WS060"], part, dec=dec, norm=norm)
    live.append(b)
    print(f"heat pumps {part:.0%}: {info['variables']/1e6:.1f} M variables, {info['resolution_s']:.0f} s")
live = pd.concat(live)
live[["ws", "part", "pac_twh", "pointe_demande_gw", "defaillance_gwh", "defaillance_max_gw", "import_max_gw",
      "gaz_fioul_twh", "prix_moyen", "prix_hiver"]]"""),
M("""Without heat pumps, the central winter passes; the coldest one sheds a little. With all fossil heating on heat pumps,
both winters run short of capacity — by tens of gigawatts in WS060."""),
C("""fig = F.figure_hiver(RES, "en")"""),
M("""## 4. The cost of the peak over 30 winters

For each weather year, the **cost of the peak** compared with the same year without heat pumps
(`grid.cout_pointe`): the extra operating cost, plus the **missing capacity** (the largest load shedding) paid at the
annual cost of a gas turbine (54.7 k€/MW/yr, TYNDP 2024), plus the gas it would burn instead of shedding."""),
C("""fig = F.figure_pointe(RES, "en")"""),
C("""s = WS[WS.voisins == "moyens"].groupby("part")[["pac_twh", "pac_pointe_gw", "pointe_manquante_gw", "cout_pointe_meur",
                                                "cout_par_mwh_pac"]].describe(percentiles=[.5]).round(1)
s.loc[:, (slice(None), ["min", "50%", "max"])]"""),
M("""**The verdict changes by a factor of four from one winter to another.** The same electrification costs from about 3
to 13 bn€ a year depending on the winter, i.e. 64 to 168 € per MWh of heat-pump electricity — against an average
power price of ≈ 50 €/MWh. And sizing the backup on the median winter leaves the cold winters tens of gigawatts short.

With **France isolated** (neighbours cold at the same time, the opposite bound), even the system *without* heat pumps
sheds load in most winters:"""),
C("""WS.groupby(["voisins", "part"])[["defaillance_gwh", "defaillance_max_gw", "cout_pointe_meur"]].median().round(0)"""),
M("""## 5. Checks against published prices

POMMES has been run on the TYNDP 2026 assumptions for the same 30 weather years (price set `etage1_tyndp2026`, context
« nuage »). Its average French price per weather year against our model's (without heat pumps):"""),
C("""ref = pd.DataFrame(RES["tables"]["prix_reference"]).set_index("ws").prix_moyen
mod = WS[(WS.voisins == "moyens") & (WS.part == 0)].set_index("ws").prix_moyen
fig, ax = plt.subplots(figsize=(4.5, 4))
ax.scatter(ref, mod.loc[ref.index], s=18)
ax.plot([25, 85], [25, 85], ls="--", c="grey", lw=1)
ax.set(xlabel="published POMMES price (€/MWh)", ylabel="this model (€/MWh)")
print(f"correlation {np.corrcoef(ref, mod.loc[ref.index])[0, 1]:.2f}; model range {mod.min():.0f}-{mod.max():.0f}, "
      f"published {ref.min():.0f}-{ref.max():.0f} €/MWh")"""),
M("""The model ranks the years in the same order but narrows the spread: its neighbours have the same price every year,
so a cold or windless year in France cannot also be one in Germany. Giving the neighbours their own weather is what
the multi-node model of case F does — and a mini-project here.

## 6. What the 2025 notebook got wrong

Its text announced **68 TWh** of heat pumps for the 169 TWh of fossil heating; its code used **56 TWh**. 169 / 3 = 56:
the code was right *for a COP of 3*; 68 = 169 / 2.5. But both divided *fuel* by a COP: the heat is 0.93 × 169 ≈ 158 TWh,
and the COP is not constant — it is 2.3 at −10 °C. This case gives 44 to 81 TWh depending on the winter (54 in the
median one), and, more importantly, a peak of 28 to 63 GW.

## 7. Going further (mini-projects)

* **Retrofit versus heat pumps**: lower the heating gradient (`dec.coef_chauffage`) instead of adding heat pumps.
* **Hybrid heat pumps**: keep a gas boiler for the coldest hours — how much gas, for how much peak avoided?
* **Smart heating**: let part of the heat-pump load move by a few hours (a `FlexibleDemand` in pommes).
* **Neighbours are cold too**: the multi-node model of case F with each year's weather.
* **Sizing**: how much peaking capacity to shed load only one winter in ten?"""),
]

nb = nbf.v4.new_notebook(cells=cells, metadata={"kernelspec": {"name": "python3", "display_name": "Python 3"},
                                                "language_info": {"name": "python"}})
nbf.write(nb, Path(__file__).resolve().parent / "notebook.ipynb")
print("notebook.ipynb écrit")
