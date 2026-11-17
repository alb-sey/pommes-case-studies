"""Écrit ``notebook.ipynb`` (sans l'exécuter) : le récit du cas E, en anglais.

    python E_vapeur/make_notebook.py
    jupyter nbconvert --to notebook --execute --inplace E_vapeur/notebook.ipynb
"""

from pathlib import Path

import nbformat as nbf

M, C = nbf.v4.new_markdown_cell, nbf.v4.new_code_cell
cells = [
M("""# Case E — Steam at 180 °C: electrify everything, keep gas, or both?

A plant raises saturated steam at 180 °C (10 bar) with a gas boiler that reaches the end of its life. What should
replace it?

* a new **gas boiler**;
* an **electric boiler** (resistive or electrode, 99 % efficient);
* an electric boiler and a **heat storage**, to buy electricity in the cheap hours;
* **both boilers** side by side (a *hybrid*), each running in the hours when it is cheaper;
* both boilers **and** the storage.

`pommes` sizes each option at least annual cost (annuities + O&M + energy), under the hourly electricity price of
several published price sets. **The point of the case: the verdict depends on the price future, and gas and
electricity prices are not independent.**

**Scope, said once.** An archetype plant (no real site): 7,300 MWh of steam a year, two 8-hour shifts every day
(1.25 MW). Electricity at the wholesale hourly price, *without* grid tariff, taxes or subscribed capacity; gas at the
wholesale price of the scenario that produced the electricity prices, plus CO₂ at the ETS2 price (45 €/t: a 1.25 MW
boiler is not in the EU ETS but in ETS2, the carbon market for buildings, transport and small industrial sites).
Perfect foresight over one year. No
heat pump, no heat recovery, no solar panels — they are mini-project leads. **A textbook case, not a forecast.**

**Plan.** (1) the prices the plant sees; (2) one site in `pommes_craft`, solved with HiGHS; (3) when does each boiler
run; (4) the five options under one price series; (5) the verdict under every price set; (6) gas and electricity move
together; (7) which carbon price?

The heavy computations (346 sites, 19 solves) are done by `grid.py` and stored in `results.json`; this notebook
re-solves a few points live (≈ 15 s) and reads the rest. Everything runs offline from a clone of the repository."""),
C("""import logging, sys
from pathlib import Path
logging.disable(logging.WARNING)          # pommes reports every parameter left at its default value
import numpy as np, pandas as pd, matplotlib.pyplot as plt
HERE = Path.cwd() if (Path.cwd() / "model.py").exists() else Path.cwd() / "E_vapeur"
sys.path.insert(0, str(HERE))
import model as M, figures as F
from pommes_cases.combustibles import gaz_et_co2
from pommes_cases.results import read_results
pd.set_option("display.precision", 1)
plt.rcParams.update({"axes.spines.top": False, "axes.spines.right": False, "figure.dpi": 110})
SETS = F.JEUX
NAMES = F.NOMS["en"]"""),
M("""## 1. The prices the plant sees

Four price sets for France, frozen in `data/prix/` with their source, licence and SHA-256 fingerprint (case 0 compares
them): the official outputs of the **TYNDP 2024** and **TYNDP 2026** (ENTSO-E, CC BY 4.0), the **POMMES model run on
the TYNDP 2026 assumptions** (CC BY 4.0) and the **fos-sur-mer** study (Jodry et al. 2026, *Energy Policy*, doi:10.1016/j.enpol.2026.115258, MIT).

A price series comes out of a scenario that also fixed the **gas and CO₂ prices**. The boiler must pay those, not
an arbitrary gas price: `pommes_cases.combustibles.gaz_et_co2` reads them in `hypotheses.yaml` (TYNDP 2024 commodity
prices for TYNDP 2024 and fos-sur-mer, TYNDP 2026 NT+ for the TYNDP 2026 and POMMES sets).

The gas boiler turns 1 MWh of gas into 0.94 MWh of steam, the electric boiler 1 MWh of electricity into 0.99. So
**the electric boiler is cheaper in every hour where** `p_elec / 0.99 < (p_gas + 0.202 × p_CO2) / 0.94`."""),
C("""rows = {}
for j in SETS:
    s = M.central(j, 2030)
    p = s.prix()
    gas, co2_scen = gaz_et_co2(M.H, s.jeu, s.scenario, s.annee)
    co2 = M.V("co2_ets2")                                            # the site pays the ETS2 price
    gas_eff = gas + co2 * M.V("facteur_co2_gaz")                     # €/MWh of gas, CO₂ included
    threshold = gas_eff / M.V("gaz_rendement") * M.V("elec_rendement")  # electricity price below which electric wins
    rows[NAMES[j]] = {"series": f"{s.scenario} / {s.meteo}", "mean elec. price": p.mean(), "gas": gas, "CO₂ in the power scenario (€/t)": co2_scen,
                      "gas + ETS2 CO₂": gas_eff, "switch price (€/MWh el.)": threshold,
                      "hours below it": int((p < threshold).sum())}
pd.DataFrame(rows).T"""),
M("""## 2. One site in `pommes_craft`

`pommes_cases.blocks.site_model` builds a `pommes` model where **each configuration is an independent site** (an
`Area`): one solve gives all five options. Each site has a steam demand, buys electricity at the hourly price and
gas at a fixed price, and cannot shed load or spill energy (without an explicit `LoadShedding`, pommes (0.11.0) would
allow *free* load shedding). We then add the components of each option — here, by hand, the hybrid one:"""),
C("""from pommes_cases.blocks import site_model
from pommes_cases.solve import solve_with_extra_constraints
from pommes_craft import ConversionTechnology

serie = M.central("tyndp2026", 2030)
p = serie.prix()
gas, _ = gaz_et_co2(M.H, serie.jeu, serie.scenario, 2030)
co2 = M.V("co2_ets2")                                      # 45 €/t, ETS2
demand = M.demande()                                       # MW of steam, hour by hour
model, areas = site_model("demo", {"hybrid": {"electricite": p, "achats": {"methane": gas + co2 * 0.202},
                                              "demande": ("vapeur", demand)}},
                          resources=["electricity", "methane", "vapeur"], year=2030, life_spans=(25,))
with model.context():
    areas["hybrid"].add_component(ConversionTechnology(
        name="chaudiere_gaz", factor={"vapeur": 1.0, "methane": -1 / 0.94},        # 1/0.94 MWh of gas per MWh of steam
        invest_cost=90_000, fixed_cost=2000, variable_cost=1.23, life_span=25, finance_rate=0.08))
    areas["hybrid"].add_component(ConversionTechnology(
        name="chaudiere_elec", factor={"vapeur": 1.0, "electricity": -1 / 0.99},
        invest_cost=220_000, fixed_cost=1375, variable_cost=0.642, life_span=25, finance_rate=0.08))
lp = solve_with_extra_constraints(model)
cap = lp.solution["planning_conversion_power_capacity"].sum(["year_dec", "year_inv"]).squeeze().to_pandas()
print(f"{lp.nvars:,} variables, solved in {model.solve_times['resolution_s']:.1f} s")
print("capacities (MW):", cap.round(2).to_dict())
print(f"annual cost: {lp.objective.value / 1e3:.0f} k€, i.e. {lp.objective.value / demand.sum():.1f} €/MWh of steam")"""),
M("""Both boilers are sized to the full 1.25 MW: each one must be able to carry the load alone in the hours when it is
the cheaper. Their investment is small (90 and 220 k€/MW, Danish Energy Agency catalogue): the hybrid pays two
boilers to always burn the cheaper energy.

## 3. When does each boiler run?"""),
C("""pw = lp.solution["operation_conversion_power"].sel(area="hybrid").squeeze()
g, e = pw.sel(conversion_tech="chaudiere_gaz").values, pw.sel(conversion_tech="chaudiere_elec").values
week = slice(24 * 35, 24 * 42)                                   # a February week
switch = (gas + co2 * 0.202) / 0.94 * 0.99
fig, (a1, a2) = plt.subplots(2, 1, figsize=(10, 5), sharex=True)
a1.step(range(168), p[week], where="post", color="#1f1e1b", lw=1.2, label="electricity price")
a1.axhline(switch, color=F.COULEURS["gaz"], ls="--", label=f"switch price {switch:.0f} €/MWh")
a1.set_ylabel("€/MWh"); a1.legend(frameon=False, fontsize=8); a1.set_ylim(0, min(250, p[week].max() * 1.1))
a2.stackplot(range(168), e[week], g[week], colors=[F.COULEURS["electrique"], F.COULEURS["gaz"]], labels=["electric boiler", "gas boiler"], step="post")
a2.set_ylabel("steam (MW)"); a2.legend(frameon=False, fontsize=8, loc="upper right"); a2.set_xticks(range(0, 169, 24))
a2.set_xlabel("hour of the week"); fig.suptitle("TYNDP 2026 NT+, 2030: the hybrid burns the cheaper energy, hour by hour", x=0.01, ha="left"); plt.show()
print(f"electric share of the steam: {e.sum() / (e + g).sum():.0%}")"""),
M("""The rule is that simple: below the switch price the electric boiler runs, above it the gas boiler. pommes finds it
by itself, without being told.

## 4. The five options under one price series

`M.resoudre` builds the five sites in one solve. The storage (61 €/kWh, ADEME 2023) is charged by the electric boiler,
which must then be oversized."""),
C("""df, t = M.resoudre(M.sites_configs(serie, co2=M.V("co2_ets2")))
print(f"one solve, {t['variables']:,} variables, {t['resolution_s']:.0f} s")
df.set_index("config")[["cout_vapeur", "gaz_mw", "elec_mw", "stockage_mwh", "part_electrique", "emissions_t"]].rename(columns={
    "cout_vapeur": "€/MWh steam", "gaz_mw": "gas boiler (MW)", "elec_mw": "electric boiler (MW)", "stockage_mwh": "storage (MWh)",
    "part_electrique": "electric share", "emissions_t": "tCO₂/yr"})"""),
M("""Three lessons in one table:

* **at the ETS2 CO₂ price, gas beats all-electric** under this series (48 against 59 €/MWh of steam): the electric
  boiler is cheap to build, but it buys electricity in the expensive hours too;
* **storage helps the all-electric option only a little**: the electric boiler is oversized and shifts its purchases
  to cheaper hours, but a 61 €/kWh storage costs almost as much as it saves;
* **the hybrid wins by far**, and adding storage to it adds nothing: the gas boiler covers the expensive hours at a
  lower cost than stored heat.

## 5. The verdict under every price set

`grid.py` repeats this for the central series of each set, in 2030 and 2040, at the ETS2 CO₂ price (the default), at
the scenario's CO₂ price (as if the site were in the EU ETS), at zero CO₂,
and with a cheaper storage (24 €/kWh, SINTEF 2019)."""),
C("""res = read_results(HERE / "results.json")
d = pd.DataFrame(res["tables"]["sites"])
print(f"{res['meta']['n_resolutions']} solves, {len(d)} sites, {res['meta']['temps_total_s'] / 60:.0f} min (commit {res['meta']['commit']})")
c = d[d.groupe == "central"]
c.pivot_table(index=["annee", "jeu"], columns="config", values="cout_vapeur").rename(index=NAMES)[F.CONFIGS]"""),
C("""fig = F.figure_verdict(d, "en"); plt.show()"""),
M("""* **The hybrid is the cheapest everywhere** — by construction: it holds both boilers at the same costs, with no extra
  connection cost, so it cannot lose; the question is by how much it beats gas alone (0 to 141 k€/yr, i.e. 9 to 113 €/kW/yr
  of electric boiler) — with 0 to 67 % of the steam from electricity (under the TYNDP 2024
  in 2030 it is not worth building the electric boiler at all).
* **At the ETS2 price, gas beats all-electric in 2030 under every set**; in 2040 electric wins under the POMMES set
  and gas under the three others.
* **Which carbon price the site pays changes the verdict** (section 7): at the EU ETS price of the scenario
  (97.5 to 297.5 €/t), all-electric already ties with gas in 2030 under the TYNDP 2026 and POMMES sets, and wins by
  far in 2040.

Section 2 of the page shows the same duel over all the series of each set (weather years, variants): electric wins in
2 series out of 22 in 2030, and in 13 out of 28 in 2040."""),
M("""## 6. Gas and electricity move together

In the POMMES set, 11 contexts differ only by the gas price (15 to 65 €/MWh). The gas boiler pays that gas, and the
electricity is the one this same gas produced: when gas sets the electricity price, a dearer gas makes the electric
boiler dearer too."""),
C("""fig = F.figure_gaz(d, "en"); plt.show()
g = d[(d.famille == "gaz") & (d.annee == 2030)].pivot_table(index="gaz", columns="config", values="cout_vapeur")
slope = lambda c: np.polyfit(g.index, g[c], 1)[0]
print(f"2030 — steam cost per €/MWh of gas: gas boiler {slope('gaz'):.2f}, electric boiler {slope('electrique'):.2f}, hybrid {slope('hybride'):.2f}")"""),
M("""The gas boiler gains 1.06 € per MWh of steam for each €/MWh of gas (1/0.94); the electric boiler 0.8 in 2030 and
0.4 in 2040: the French electricity price follows gas in most hours in 2030, less in 2040. **Electrification is a much
weaker hedge against a gas-price shock than a comparison at fixed electricity price suggests**: in 2030 the
all-electric boiler only catches up with gas at about 60 €/MWh of gas.

## 7. Which carbon price?

A 1.25 MW boiler is not in the EU ETS, which covers combustion installations above 20 MW of thermal input (Directive
2003/87/EC, Annex I). From 2027 it falls under **ETS2**, the carbon market for buildings, road transport and small
industrial combustion (Annex III, IPCC category 1A2, added by Directive (EU) 2023/959), whose price-stability mechanism
releases 20 million allowances when the price exceeds 45 € (of 2020) for two consecutive months (art. 30h): a trigger,
not a cap nor a forecast. The case takes 45 €/t as its default; the grid also
solves the central series at the scenario's EU ETS price and at zero CO₂:"""),
C("""k = {"central": "ETS2 (45 €/t)", "central_co2_scenario": "EU ETS (scenario)", "central_co2_0": "no CO₂"}
z = d[d.groupe.isin(k)].assign(co2_case=lambda x: x.groupe.map(k)).pivot_table(
    index=["annee", "jeu"], columns=["co2_case", "config"], values="cout_vapeur").rename(index=NAMES)
z.loc[:, [(c, cfg) for c in k.values() for cfg in ("gaz", "electrique_stockage", "hybride")]].round(1)"""),
M("""**What decides the electrification of low-temperature heat is first the CO₂ price the site pays**, then the shape of
the hourly electricity price: without CO₂ or at the ETS2 price, gas beats all-electric in 2030 under every set; at the
EU ETS price of the TYNDP 2026 scenario, all-electric ties with gas in 2030 and costs 40 to 55 % less in 2040. The hybrid is
the cheapest in every case.

## To go further (mini-project leads)
* **A high-temperature heat pump** on a waste-heat source: from what COP does it beat the hybrid? (DEA catalogue, sheet
  2.b, up to 150 °C; 180 °C needs a steam compressor.)
* **The grid tariff and the subscribed capacity**: an oversized electric boiler pays a capacity charge (TURPE HTA).
  Does the hybrid survive it? Add a cost per MW of electric boiler, or a monthly peak charge.
* **On-site PV**: the weather profiles of `data/meteo` give the French PV load factor in the same weather year as the
  TYNDP 2026 prices.
* **Robustness**: pick the configuration with the least regret across all price series, rather than the best under one.
* **The size effect**: a 15 MW, 10 kV electric boiler costs 0.10 M€/MW instead of 0.22 (DEA sheet 5.1b)."""),
]
nb = nbf.v4.new_notebook(cells=cells, metadata={"kernelspec": {"name": "python3", "display_name": "Python 3"}})
nbf.write(nb, Path(__file__).resolve().parent / "notebook.ipynb")
print("notebook.ipynb écrit (à exécuter)")
