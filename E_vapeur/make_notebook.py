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
(1.25 MW). Electricity at the wholesale hourly price; gas at the wholesale price of the scenario that produced the
electricity prices, plus CO₂ at the ETS2 price (45 €/t: a 1.25 MW boiler is not in the EU ETS but in ETS2, the carbon
market for buildings, transport and small industrial sites). Grid tariffs and taxes come in section 8, as a variant.
Perfect foresight over one typical year. No heat pump, no heat recovery, no solar panels, no biomass — they are
mini-project leads. **A textbook case, not a forecast.** Every number of the model is read from `hypotheses.yaml`
(value, unit, source, status).

**Plan.** (1) the prices the plant sees; (2) one site in `pommes_craft`, solved with HiGHS; (3) when does each boiler
run; (4) the five options under one price series; (5) the verdict under every price set; (6) gas and electricity move
together; (7) which carbon price? (8) grid tariff and taxes; (9) limits.

The heavy computations (23 solves) are done by `grid.py` and stored in `results.json`; this notebook re-solves a few
points live (≈ 1 min) and reads the rest. Everything runs offline from a clone of the repository."""),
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
them): the official outputs of the **TYNDP 2024** and **TYNDP 2026** (ENTSO-E, CC BY 4.0; the TYNDP 2026 set is the
draft of June 2026), the **POMMES model run on
the TYNDP 2026 assumptions** (CC BY 4.0) and the **fos-sur-mer** study (Jodry et al. 2026, *Energy Policy*, doi:10.1016/j.enpol.2026.115258, MIT).

A price series comes out of a scenario that also fixed the **gas and CO₂ prices**. The boiler must pay those, not
an arbitrary gas price: `pommes_cases.combustibles.gaz_et_co2` reads them in `hypotheses.yaml` (TYNDP 2024 commodity
prices for TYNDP 2024 and fos-sur-mer, TYNDP 2026 NT+ for the TYNDP 2026 and POMMES sets).

The gas boiler turns 1 MWh of gas into η_gas MWh of steam, the electric boiler 1 MWh of electricity into η_el (both
printed below, from `hypotheses.yaml`). So **the electric boiler is cheaper in every hour where**
`p_elec / η_el < (p_gas + f × p_CO2) / η_gas`, with f the CO₂ emitted per MWh of gas burnt."""),
C("""print({k: M.V(k) for k in ("gaz_rendement", "elec_rendement", "facteur_co2_gaz", "co2_ets2", "taux")})
rows = {}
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
V = M.V                                                    # every value comes from hypotheses.yaml
model, areas = site_model("demo", {"hybrid": {"electricite": p, "achats": {"methane": gas + co2 * V("facteur_co2_gaz")},
                                              "demande": ("vapeur", demand)}},
                          resources=["electricity", "methane", "vapeur"], year=2030, life_spans=(int(V("gaz_duree")),))
with model.context():
    areas["hybrid"].add_component(ConversionTechnology(
        name="chaudiere_gaz", factor={"vapeur": 1.0, "methane": -1 / V("gaz_rendement")},   # MWh of gas per MWh of steam
        invest_cost=V("gaz_invest"), fixed_cost=V("gaz_fixe"), variable_cost=V("gaz_variable"),
        life_span=int(V("gaz_duree")), finance_rate=V("taux")))
    areas["hybrid"].add_component(ConversionTechnology(
        name="chaudiere_elec", factor={"vapeur": 1.0, "electricity": -1 / V("elec_rendement")},
        invest_cost=V("elec_invest"), fixed_cost=V("elec_fixe"), variable_cost=V("elec_variable"),
        life_span=int(V("elec_duree")), finance_rate=V("taux")))
lp = solve_with_extra_constraints(model)
cap = lp.solution["planning_conversion_power_capacity"].sum(["year_dec", "year_inv"]).squeeze().to_pandas()
print(f"{lp.nvars:,} variables, solved in {model.solve_times['resolution_s']:.1f} s")
print("capacities (MW):", cap.round(2).to_dict())
print(f"annual cost: {lp.objective.value / 1e3:.0f} k€, i.e. {lp.objective.value / demand.sum():.1f} €/MWh of steam")"""),
M("""Both boilers are sized to the full 1.25 MW: each one must be able to carry the load alone in the hours when it is
the cheaper. Their investment is small (Danish Energy Agency catalogue: `gaz_invest`, `elec_invest`): the hybrid pays
two boilers to always burn the cheaper energy.

## 3. When does each boiler run?"""),
C("""pw = lp.solution["operation_conversion_power"].sel(area="hybrid").squeeze()
g, e = pw.sel(conversion_tech="chaudiere_gaz").values, pw.sel(conversion_tech="chaudiere_elec").values
week = slice(24 * 35, 24 * 42)                                   # a February week
switch = (gas + co2 * M.V("facteur_co2_gaz")) / M.V("gaz_rendement") * M.V("elec_rendement")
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

`M.resoudre` builds the five sites in one solve. The storage (ADEME 2023, `sto_invest`; 4 hours of discharge, like
the reference system of that study) is charged by the electric boiler, which must then be oversized."""),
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
and with a cheaper storage (SINTEF 2019, `sto_invest_bas`: the storage alone, a lower bound)."""),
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

Section 2 of the page shows the same duel over all the series of each set (weather years, variants, gas contexts):
electric wins in 2 series out of 22 in 2030, and in 13 out of 28 in 2040. Of the 28 series of 2040, 12 are the POMMES
set at 12 gas prices (the 11 contexts of section 6, 15 to 65 €/MWh, and the TYNDP gas of its central series): a
sensitivity, not futures — they hold 10 of the 13 electric wins."""),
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
2003/87/EC, Annex I, where units under 3 MW are not even counted towards that threshold). From 1 January 2028 (postponed
by one year from 2027, adopted by the Council on 5 March 2026) it falls under **ETS2**, the carbon market for buildings, road transport and small
industrial combustion (Annex III, IPCC category 1A2, added by Directive (EU) 2023/959), whose price-stability mechanism
releases 20 million allowances when the price exceeds 45 € (of 2020) for two consecutive months (art. 30h): a trigger,
not a cap nor a forecast (and 45 € of 2020 are worth more in current euros). The case takes 45 €/t as its default;
the grid also
solves the central series at the scenario's EU ETS price and at zero CO₂:"""),
C("""k = {"central": "ETS2 (45 €/t)", "central_co2_scenario": "EU ETS (scenario)", "central_co2_0": "no CO₂"}
z = d[d.groupe.isin(k)].assign(co2_case=lambda x: x.groupe.map(k)).pivot_table(
    index=["annee", "jeu"], columns=["co2_case", "config"], values="cout_vapeur").rename(index=NAMES)
z.loc[:, [(c, cfg) for c in k.values() for cfg in ("gaz", "electrique_stockage", "hybride")]].round(1)"""),
M("""**What decides the electrification of low-temperature heat is first the CO₂ price the site pays**, then the shape of
the hourly electricity price: without CO₂ or at the ETS2 price, gas beats all-electric in 2030 under every set; at the
EU ETS price of the TYNDP 2026 scenario, all-electric ties with gas in 2030 and costs 40 to 55 % less in 2040. The hybrid is
the cheapest in every case."""),
M("""## 8. Grid tariff and taxes

So far the site pays wholesale prices only. A real 1.25 MW boiler is connected to the medium-voltage grid (HTA) and
pays, on top: the **French grid tariff TURPE 7 HTA** (an energy term per time band — winter peak hours cost
57 €/MWh in short use, summer off-peak 7 — and a capacity term per kW subscribed), the **gas grid**, and the **taxes
excluding VAT** of both energies (Eurostat 2025, for the consumption band of this plant). All of them are lines of
`hypotheses.yaml`; the grid solves the central series under both options of the tariff (short and long use) and keeps
the cheaper one for each configuration."""),
C("""print({k: M.H.value(k) for k in ("taxes_elec", "taxes_gaz", "reseau_gaz", "pcs_pci", "turpe_energie_cu", "turpe_energie_lu",
                                   "turpe_puissance_cu", "turpe_puissance_lu")})
print(f"gas: + {M.reseau_gaz():.1f} €/MWh (LHV); electric boiler capacity: + {M.puissance_turpe('CU') / 1e3:.1f} (short use) "
      f"or {M.puissance_turpe('LU') / 1e3:.1f} k€ per MW of steam and per year (long use)")
r = d[d.famille == "reseau"]
best = r.loc[r.groupby(["annee", "jeu", "config"]).cout_vapeur.idxmin()]   # the cheaper tariff option, configuration by configuration
both = best.merge(c[["annee", "jeu", "config", "cout_vapeur"]], on=["annee", "jeu", "config"], suffixes=("", "_wholesale"))
both.pivot_table(index=["annee", "jeu"], columns="config", values="cout_vapeur").rename(index=NAMES)[F.CONFIGS]"""),
C("""duel = both.pivot_table(index=["annee", "jeu"], columns="config", values=["cout_vapeur", "cout_vapeur_wholesale"])
hyb = best[best.config == "hybride"].set_index(["annee", "jeu"])
pd.DataFrame({
    "electric − gas, wholesale": duel["cout_vapeur_wholesale"][["electrique", "electrique_stockage"]].min(axis=1) - duel["cout_vapeur_wholesale"]["gaz"],
    "electric − gas, grid and taxes": duel["cout_vapeur"][["electrique", "electrique_stockage"]].min(axis=1) - duel["cout_vapeur"]["gaz"],
    "hybrid gain on gas, wholesale": duel["cout_vapeur_wholesale"]["gaz"] - duel["cout_vapeur_wholesale"]["hybride"],
    "hybrid gain on gas, grid and taxes": duel["cout_vapeur"]["gaz"] - duel["cout_vapeur"]["hybride"],
    "hybrid: tariff option": hyb.reseau, "hybrid: electric share (%)": 100 * hyb.part_electrique,
}).rename(index=NAMES).round(2)"""),
C("""# Grid and taxes add the same amount to every series: all-electric without storage and gas-only run the same hours
shift = (duel["cout_vapeur"] - duel["cout_vapeur_wholesale"])[["electrique", "gaz"]]
print("added by grid and taxes (€/MWh of steam):", shift.round(2).drop_duplicates().to_dict("records"))
net = (shift["electrique"] - shift["gaz"]).max()
# 1. The 2030 "tie" was at the scenario's EU ETS price. The gas-only cost is linear in the CO₂ price (fixed capacity,
#    fixed gas burn), so the grid-and-taxes case at that price follows exactly from the ETS2 run.
f = M.V("facteur_co2_gaz") / M.V("gaz_rendement")
s = d[d.groupe == "central_co2_scenario"]
rows = []
for (an, j), g in s.groupby(["annee", "jeu"]):
    co2s = g.co2.iloc[0]
    gas_w, el_w = g[g.config == "gaz"].cout_vapeur.iloc[0], g[g.config.isin(["electrique", "electrique_stockage"])].cout_vapeur.min()
    gas_r = duel.loc[(an, j), ("cout_vapeur", "gaz")] + (co2s - M.V("co2_ets2")) * f
    el_r = duel.loc[(an, j), "cout_vapeur"][["electrique", "electrique_stockage"]].min()
    rows.append({"year": an, "set": NAMES[j], "CO₂ (€/t)": co2s, "electric vs gas, wholesale (%)": 100 * (el_w / gas_w - 1),
                 "electric vs gas, grid and taxes (%)": 100 * (el_r / gas_r - 1)})
display(pd.DataFrame(rows).set_index(["year", "set"]).round(1))
# 2. The electric wins over all series at the ETS2 price: which ones survive the net shift (exact without storage)?
dd = d[(d.famille != "reseau") & ~d.groupe.str.startswith("central_")]
w = dd.pivot_table(index=["annee", "jeu", "scenario", "meteo", "groupe"], columns="config", values="cout_vapeur")
gap = w[["electrique", "electrique_stockage"]].min(axis=1) - w["gaz"]
for an in (2030, 2040):
    g = gap.xs(an, level="annee")
    print(f"{an}: electric wins {(g < 0).sum()} of {len(g)} series at wholesale prices; "
          f"{((w.xs(an, level='annee').electrique - w.xs(an, level='annee').gaz + net) < 0).sum()} still win with grid and taxes "
          f"(net shift {net:.1f} €/MWh of steam)")"""),
M("""**Reading the variant.** Grid and taxes add 34.6 €/MWh of steam to all-electric and 25.0 to gas, whatever the
price series (the same hours are bought): a net 9.5 €/MWh against electricity — the taxes excluding VAT are close
(13.8 €/MWh of electricity against 12.8 of gas, LHV), the difference is the grid: the TURPE costs the electric boiler
more than the gas grid costs the gas boiler, chiefly in winter daytime hours.

* **The 2030 "tie" does not survive.** At the scenario's EU ETS price, all-electric was 0.9 % and 1.7 % cheaper than
  gas under TYNDP 2026 and POMMES; with grid and taxes it is 11 % and 10 % dearer. At the ETS2 price, gas wins
  everywhere, by 20 to 35 €/MWh.
* **The 2040 electric wins survive only where they were large.** At the ETS2 price, 6 of the 13 wins hold (exact for
  the all-electric boiler without storage); the central POMMES series flips (81.1 against 77.4 €/MWh). At the
  scenario's EU ETS price (297.5 €/t), all-electric still wins under TYNDP 2026 and POMMES, by 24 and 38 % instead of
  42 and 56 %.
* **The hybrid keeps an edge, a smaller one**: 0 to 2.4 €/MWh over gas alone in 2030 (0 to 18 k€/yr, against 0 to
  50 at wholesale prices), 0 to 12.6 in 2040 (up to 92 k€/yr); it takes the short-use option of the tariff, makes 0 to
  62 % of its steam with electricity, and under TYNDP 2024 the electric boiler is not even built. All-electric takes
  the long-use option.

The order of the levers is thus: the CO₂ price the site pays, then grid and taxes (≈ 10 €/MWh of steam), then the
price set."""),
M("""## 9. Limits

* **One typical year for a 25-year asset**, with perfect foresight: the boilers are sized on one year of prices.
* **A demand without weekends or seasons** (two shifts, seven days a week): a plant that stops in August or on
  Sundays buys fewer summer or weekend hours.
* **Model prices**: no negative prices (floor at 0 €/MWh), no sub-hourly volatility, and scarcity hours at up to
  3,000 €/MWh. The cell below measures what they weigh in the all-electric bill.
* **What is not modelled**: heat pumps, heat recovery, biomass and biomethane boilers, on-site PV; the connection works
  themselves (section 8 prices the use of the grid, not the connection).
* **Grid and taxes** (section 8): averages of a consumption band (Eurostat) and a tariff grid read from the
  regulator's decision, not a quote; the same subscribed capacity in the five time bands (an upper bound for the
  hybrid).
* **Euros**: each cost is in the euros of its source (`annee_euros` in `hypotheses.yaml`), a few % apart."""),
C("""dem, e_rows = M.demande(), []
for j in SETS:
    for an in (2030, 2040):
        pr = M.central(j, an).prix()
        e = dem / M.V("elec_rendement")                                   # all-electric: electricity bought each hour
        tot = c[(c.jeu == j) & (c.annee == an) & (c.config == "electrique")].cout_keur.iloc[0] * 1e3
        e_rows.append({"set": NAMES[j], "year": an, "all-electric (€/MWh steam)": tot / dem.sum(),
                       "share of the cost from hours ≥ 1,000 €/MWh (%)": 100 * (e[pr >= 1000] @ pr[pr >= 1000]) / tot,
                       "of which at 3,000 €/MWh (%)": 100 * (e[pr >= 2999] @ pr[pr >= 2999]) / tot,
                       "saving if prices were capped at 300 (€/MWh steam)": e @ (pr - np.minimum(pr, 300)) / dem.sum()})
pd.DataFrame(e_rows).set_index(["set", "year"]).round(1)"""),
M("""The scarcity hours make 12 to 14 % of the all-electric cost under TYNDP 2024 in 2040 and under fos-sur-mer (6.5 to
12 % at 3,000 €/MWh exactly). With prices capped at 300 €/MWh, all-electric would save at most ≈ 9 €/MWh of steam:
not enough to flip any central verdict of section 5, where gas leads by more under those series.

## To go further (mini-project leads)
* **A high-temperature heat pump** on a waste-heat source: from what COP does it beat the hybrid? (DEA catalogue, sheet
  2.b, up to 150 °C; 180 °C needs a steam compressor.)
* **Subscribed capacity by time band**: the TURPE lets the hybrid subscribe less in winter (P₁ ≤ … ≤ P₅). Add the
  five capacities as variables (a hook before the solve) and see whether the hybrid moves its electric hours to summer.
* **On-site PV**: the weather profiles of `data/meteo` give the French PV load factor in the same weather year as the
  TYNDP 2026 prices.
* **Robustness**: pick the configuration with the least regret across all price series, rather than the best under one.
* **The size effect**: a 15 MW, 10 kV electric boiler costs 0.10 M€/MW instead of 0.22 (DEA sheet 5.1b)."""),
]
nb = nbf.v4.new_notebook(cells=cells, metadata={"kernelspec": {"name": "python3", "display_name": "Python 3"}})
nbf.write(nb, Path(__file__).resolve().parent / "notebook.ipynb")
print("notebook.ipynb écrit (à exécuter)")
