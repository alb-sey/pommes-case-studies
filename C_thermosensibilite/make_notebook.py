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
(5) checks against the published prices; (6) what the 2025 notebook got wrong; (7) limitations.

The full grid (18 solves, ≈ 12 min) is in `grid.py` → `results.json`; this notebook solves four weather years live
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
ALL = pd.DataFrame(RES["tables"]["ws"])
WS, WSS = ALL[ALL.s_cible.isna()], ALL[ALL.s_cible.notna()]  # levier PAC (part), levier S (thermosensibilité)"""),
M("""## 1. Splitting the demand

TYNDP 2026 publishes the hourly French demand for **3 weather years only** (WS032, WS037, WS059). To get the 27
others, we regress the published demand on temperature (`model.decomposition`):

* a **calendar** part: one coefficient per hour of the week, one per month;
* a **heating** part: heating degree-hours below 15 °C of a temperature smoothed over 12 h (building inertia), with a
  different slope for each hour of the day, plus two extra slopes below 5 °C and 0 °C (electricity demand grows faster
  in cold spells: the heat pumps already in the TYNDP demand lose COP, resistive backup switches on);
* a **cooling** part: degree-hours above 20 °C, by hour of the day.

The fixed part is what remains once the temperature-sensitive part is removed; the demand of another weather year is
that fixed part plus the temperature-sensitive part recomputed on *its* temperature."""),
C("""dec = M.decomposition()
print(f"R² = {dec.r2:.3f}, residual std = {dec.rmse_mw/1e3:.2f} GW, "
      f"heating gradient ≈ {-dec.gradient(M.temperature(M.ANNEE, 'WS037'))/1e3:.2f} GW/°C (WS037)")
pd.DataFrame(RES["tables"]["validation"]).set_index("ws")"""),
M("""**Cross-validation.** Refit on two of the three published years, predict the third (`model.validation_croisee`).
The last column is the coldest smoothed temperature of the year left out: the calibration years never go below about
−4 °C, while the coldest of the 30 winters reach −8 °C. In cold spells the regression *extrapolates* its slopes."""),
C("""pd.DataFrame(RES["tables"]["validation_croisee"]).set_index("ws").round(3)"""),
C("""WS[(WS.voisins == "moyens") & (WS.part == 0)].nsmallest(4, "t_lissee_min")[["ws", "t_min", "t_lissee_min", "t_hiver"]]"""),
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
M("""The heat follows the hourly profile of the **degree-hours** of the regression (`Decomposition.chauffage_base`),
scaled so that an *average* weather year gets the full heat; a cold year gets more. Electricity = heat / COP, hour by
hour (`model.pac`).

Why the degree-hours only? The two extra slopes below 5 °C and 0 °C describe *electricity*: they already contain the
COP drop of the heat pumps in the TYNDP demand (and resistive backup). Keeping them in the heat profile and then
dividing by COP(t) would count the COP drop twice — that is what the first version of this case did, with a heat-pump
peak ≈ 20 % too high:"""),
C("""norm, t = M.normalisation(dec), t60
old = dec.chauffage(t).clip(0) / np.mean([dec.chauffage(M.temperature(M.ANNEE, w)).clip(0).sum() for w in M.tous_les_ws()])
new = dec.chauffage_base(t).clip(0) / norm.chauffage_moyen_mwh
q = M.chaleur_fossile_twh() * 1e6 / M.cop(t)
print(f"WS060 heat-pump peak: {(old * q).max()/1e3:.1f} GW with the cold slopes, {(new * q).max()/1e3:.1f} GW with degree-hours only")"""),
C("""for w, t in (("WS037", t37), ("WS060", t60)):
    p = M.pac(dec, norm, t, 1.0)
    print(f"{w}: {p.sum()/1e6:.1f} TWh of electricity, peak {p.max()/1e3:.1f} GW at {t[p.argmax()]:.1f} °C, "
          f"seasonal COP {M.chaleur_fossile_twh() * dec.chauffage(t).clip(0).sum() / norm.chauffage_moyen_mwh / (p.sum()/1e6):.2f}")"""),
M("""## 3. One system, two winters — solved live

`pommes_cases.systeme_fr` builds the French system of 2035 from TYNDP 2026 data: nuclear (63 GW, weekly availability
from TYNDP), solar, wind (capacity factors of the weather year), lakes (weekly energy), pumped hydro, gas and oil plants
(fuel and CO₂ of TYNDP 2035), demand response (6.6 GW at 350 €/MWh), electrolysers that consume when power is cheap,
load shedding at 3,000 €/MWh, and exchanges with the neighbours at their hourly price (with a small slope, calibrated
so that the model's French price follows the TYNDP one — hourly correlation 0.95).

One more term: the program pays for *energy* shed, not for the largest hour shed. Lakes and pumped hydro can move
load shedding from one hour to another at equal cost, so that maximum is not defined — it moved by several GW from
one solve to the next. `systeme_fr.peak_hook` adds a variable z ≥ shedding(h) for each weather year, with a tiny
penalty (0.01 €/MW): among the cheapest dispatches, the solver takes the one that sheds least deeply. z is then the
**firm capacity missing** to shed nothing, and it is unique (cost and energy shed do not move).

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
M("""## 4. The extra cost for the power system over 30 winters

For each weather year, compared with the same year without heat pumps (`grid.surcout`), in two parts:

* **energy**: the extra operating cost (fuel, CO₂, imports, demand response), plus the fuel of a gas turbine
  (170 €/MWh at TYNDP 2035 gas and CO₂) for the energy that would otherwise be shed;
* **capacity**: the extra firm capacity missing (unique, see above) paid at the annual cost of a new gas turbine
  (54.7 k€/MW/yr, TYNDP 2024).

Against it: the **fuel the boilers no longer burn** — 169.6 TWh of gas and oil for all fossil heating, at the TYNDP
2035 gas and CO₂ prices (70.8 €/MWh; oil valued as gas, a lower bound). Neither the heat pumps nor the avoided boilers
are paid for here: this is the power system's side of the ledger, not a full cost-benefit."""),
C("""fig = F.figure_pointe(RES, "en")"""),
C("""cols = ["pac_twh", "pac_pointe_gw", "pointe_manquante_gw", "surcout_energie_meur", "surcout_puissance_meur",
        "surcout_systeme_meur", "systeme_par_mwh_pac", "combustible_evite_meur"]
s = WS[(WS.voisins == "moyens") & (WS.part > 0)].groupby("part")[cols].describe(percentiles=[.5]).round(0)
s.loc[:, (slice(None), ["min", "50%", "max"])].T"""),
C("""a = WS[(WS.voisins == "moyens") & (WS.part == 1)]
print(f"energy share of the extra cost: {a.surcout_energie_meur.sum() / a.surcout_systeme_meur.sum():.0%} on average, "
      f"{(a.surcout_energie_meur / a.surcout_systeme_meur).min():.0%} to {(a.surcout_energie_meur / a.surcout_systeme_meur).max():.0%} by winter")
print("share of the variance between winters:",
      {c: round(float(np.cov(a[c], a.surcout_systeme_meur)[0, 1] / a.surcout_systeme_meur.var()), 2)
       for c in ("surcout_energie_meur", "surcout_puissance_meur")})
print(f"correlation with the mean winter temperature: {np.corrcoef(a.t_hiver, a.surcout_systeme_meur)[0, 1]:.2f}, "
      f"with the coldest hour: {np.corrcoef(a.t_min, a.surcout_systeme_meur)[0, 1]:.2f}")"""),
M("""**The verdict changes by a factor of three and a half from one winter to another.** Moving all fossil heating to heat
pumps costs the power system from 3.0 bn€ a year (WS045, a mild winter) to 10.6 bn€ (WS042, the coldest hour of the 30),
5.8 bn€ in the median winter — 64 to 145 € per MWh of heat-pump electricity. **It is mostly energy**: about three
quarters of the extra cost is extra operation (fuel, CO₂, imports, demand response, and the turbine fuel for the
energy that would be shed); the missing firm capacity weighs more in the spread between winters than in the level.
Sizing the backup on the median winter (25 GW missing) leaves the coldest one 49 GW short.

**Against it**, the boilers no longer burn 169.6 TWh of gas and oil: 12.0 bn€ a year at the TYNDP 2035 gas and CO₂
prices, more than the extra cost of the power system in all 30 winters. This is not a cost-benefit analysis — the heat
pumps themselves are not paid for — but it is the right order of magnitude to compare with, rather than an average
power price.

With **France isolated** (neighbours cold at the same time, the opposite bound), even the system *without* heat pumps
sheds load in all 30 winters:"""),
C("""g = WS.groupby(["voisins", "part"])
pd.concat([g[["defaillance_gwh", "defaillance_max_gw", "surcout_systeme_meur"]].median().round(0),
           g.apply(lambda x: int((x.defaillance_gwh > 0.01).sum())).rename("winters with shedding")], axis=1)"""),
M("""### Sensitivities

Four assumptions that the review asked to test, all fossil heating on heat pumps, neighbours at the average price, the
30 weather years rerun for each (`grid.SENSIBILITES`, block `sensibilites` of `hypotheses.yaml`): a COP of 1.9 instead
of 2.5 at −10 °C (existing air-to-water heat pumps in cold spells; the COP is lowered linearly below 7 °C); boilers at
0.85 instead of 0.93 (less heat to supply for the same fuel); office heating at 64 TWh instead of 56 (the 2020 SDES
series, gas in GCV: an upper bound); and the OCGT annual cost ± 30 % (no new solve: only the capacity part changes).
Min / median / max over the 30 winters:"""),
C("""sens = pd.DataFrame(RES["tables"]["sensibilites"]).set_index("variante")
cols = [f"{c}_{q}" for c in ("pac_pointe_gw", "pointe_manquante_gw", "surcout_systeme_meur", "systeme_par_mwh_pac")
        for q in ("min", "med", "max")]
sens[cols].round(0)"""),
M("""### National temperature sensitivity: the link with the building-stock tool

The course's “building stock and temperature sensitivity” tool (the building block of the Net Zero Game) describes the
stock — retrofit, sufficiency, heat pumps instead of electric radiators, hybrid heat pumps — and gives one number:
the **national winter temperature sensitivity S**, the extra GW France demands for each degree colder. Measured as RTE
does (`model.thermosensibilite`: slope of daily demand on daily temperature, days below 15 °C, no calendar), TYNDP
2035 demand has S ≈ 2.2 GW/°C (RTE: 2.4 in 2020). Beware the definition: the case's own regression gradient (1.74,
above) is lower because its monthly effects absorb part of the slope.

The S lever (`M.resoudre(..., s_cible=S)`) scales the heating part of native demand so that S, in the median of the 30
weather years, takes the value given by the tool (`model.facteur_chauffage`), without added heat pumps:"""),
C("""for s in (1.5, 3.85, 5.0):
    print(f"S = {s} GW/°C: heating part × {M.facteur_chauffage(dec, s):.2f}")
print("S of the heat-pump shares (median of 30 years):",
      WS[WS.voisins == "moyens"].groupby("part").thermosensibilite.median().round(2).to_dict())"""),
C("""fig = F.figure_pente(RES, "en")"""),
C("""syn = [r for r in RES["tables"]["synthese_s"] if r["s_cible"] is None]
pd.DataFrame([{"neighbours": r["voisins"], "S from": x["de"], "S to": x["a"],
               "bn€/yr per GW/°C (median)": x["pente_surcout_systeme_meur_med"] / 1000,
               "bn€/yr per GW/°C (worst)": x["pente_surcout_systeme_meur_max"] / 1000,
               "GW missing per GW/°C (median)": x["pente_pointe_manquante_gw_med"]}
              for r in syn for x in r["segments"]]).round(2)"""),
M("""**The extra cost is convex in S.** With neighbours at the average price, each extra GW/°C costs the power system
about 2 bn€ a year in the median winter around today's slope (1.5 to 2.6 GW/°C), and about 5 bn€ between 3.85 and
5 GW/°C (8 in the worst winter). Below 2.2 GW/°C — a retrofitted stock — the extra cost becomes a gain: 1.5 bn€ a year
in the median winter at S = 1.5. Once the system sheds load, each extra GW/°C requires about **22 GW** of firm
capacity in the median winter — the slope times the 20-odd degrees between 15 °C and the coldest days. France isolated,
the same slopes are 1.5 times steeper (3 to 6 bn€ per GW/°C).

**Same slope, same cost — here.** At S = 3.85 GW/°C, all fossil heating moved to heat pumps costs 5.8 bn€ in the median
winter (10.6 at worst), the scaled TYNDP demand 6.0 (11.4): the slope carries most of the answer. What S cannot see is
the shape of each technology in a cold spell — the COP sensitivity (1.9 instead of 2.5 at −10 °C) raises the heat-pump
peak by 27 %, and a hybrid heat pump would do the opposite. The building-stock tool gives S; this case gives its cost."""),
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
the code was right *for a COP of 3*; 68 = 169 / 2.5. Both divided *fuel* by a COP: the heat is 0.93 × 169.6 = 157.7 TWh,
and the COP is not constant — it is 2.5 at −10 °C. Yet on average the two omissions cancel out: over the 30 weather
years this case finds **55.7 TWh** (54.4 in the median winter), the 2025 code's 56. What one year and a constant COP
could not show is the **spread** (45 to 75 TWh depending on the winter) and above all the **peak** (26 to 49 GW)."""),
C("""p = WS[(WS.voisins == "moyens") & (WS.part == 1)]
print(f"heat-pump electricity: mean {p.pac_twh.mean():.1f}, median {p.pac_twh.median():.1f}, "
      f"{p.pac_twh.min():.0f} to {p.pac_twh.max():.0f} TWh; peak {p.pac_pointe_gw.min():.0f} to {p.pac_pointe_gw.max():.0f} GW")"""),
M("""## 7. Limitations

* **Scope**: France alone, neighbours at a price that ignores the French weather (optimistic) or none (isolated,
  pessimistic); no grid, no plant dynamics, no reserves, no outages; perfect foresight (lakes and pumped hydro know
  when the cold comes). Prices are bounded between 0 €/MWh (free curtailment) and 3,000 €/MWh (value of lost load).
* **Missing capacity** is the firm capacity needed to shed nothing, at the price of a new gas turbine — not the optimal
  peaking fleet, which would leave the rarest hours shed (`M.resoudre(..., pointe="tac")` is the starting point).
* **Heat**: 2023 fossil heating is at actual climate, and 2023 was mild; no resistive backup for the added heat
  pumps (retrofit goes through the S lever, which only gives the slope, not the shape of the peak); the 0.93
  boiler efficiency applied to the existing stock is a choice of the case. Below −4 °C (smoothed), the regression
  extrapolates.
* **Same for all 30 years**: hydro, nuclear availability (its best weekly envelope in TYNDP) and EV charging.
* **Outside the cost**: the premium of the exchange steps (0.2-0.3 bn€/yr, in `results.json`), the heat pumps and
  boilers themselves; avoided oil is valued at the gas price (lower bound).

## 8. Going further (mini-projects)

* **Retrofit versus heat pumps**: take S from the building-stock tool for a retrofit scenario and for a heat-pump
  scenario (`M.resoudre(..., s_cible=S)`); then ask what S cannot see — rebuild the hourly shape of each technology.
* **Hybrid heat pumps**: keep a gas boiler for the coldest hours — how much gas, for how much peak avoided?
* **Smart heating**: let part of the heat-pump load move by a few hours (a `FlexibleDemand` in pommes).
* **Neighbours are cold too**: the multi-node model of case F with each year's weather.
* **Sizing**: how much peaking capacity to shed load only one winter in ten?"""),
]

nb = nbf.v4.new_notebook(cells=cells, metadata={"kernelspec": {"name": "python3", "display_name": "Python 3"},
                                                "language_info": {"name": "python"}})
nbf.write(nb, Path(__file__).resolve().parent / "notebook.ipynb")
print("notebook.ipynb écrit")
