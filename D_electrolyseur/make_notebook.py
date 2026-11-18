"""Écrit ``notebook.ipynb`` (sans l'exécuter) : le récit du cas D, en anglais.

    python D_electrolyseur/make_notebook.py
    jupyter nbconvert --to notebook --execute --inplace D_electrolyseur/notebook.ipynb
"""

from pathlib import Path

import nbformat as nbf

M, C = nbf.v4.new_markdown_cell, nbf.v4.new_code_cell
cells = [
M("""# Case D — Electrolyser: hybridisation, storage, and what does the 2030 hourly matching rule cost?

An industrial site (a refinery, an ammonia or methanol plant) consumes **100 MW of hydrogen around the clock**, today
produced by a gas steam reformer. Two questions:

1. **Hybridisation and storage.** Build an electrolyser alone, an electrolyser with hydrogen storage (pressurised
   tanks, or a salt cavern where geology allows), or keep the reformer as a backup for the expensive hours?
2. **The renewable hydrogen rule.** To count as *renewable fuel of non-biological origin* (RFNBO), the hydrogen must
   be made with renewable electricity bought under a power purchase agreement (PPA) **in the same calendar month**
   until 2029, **in the same hour** from 2030. What does the switch to hourly matching cost?

**Scope, said once.** An archetype site (no real plant). Electricity at the wholesale hourly price of a price set,
*without* grid tariff, taxes or subsidy; gas and CO₂ from the scenario behind those prices. TYNDP 2024 cost
assumptions. The RFNBO rule is simplified (no additionality, see `hypotheses.yaml`). Perfect foresight over one
year. Model prices: floor at 0 €/MWh, scarcity cap up to 3,000 €/MWh. **A textbook case, not a forecast.** The case
takes over the repository's first Fos-sur-Mer case (since removed), now on the published price sets.

**Plan.** (1) the prices and the reformer's cost; (2) the site in `pommes_craft`; (3) hybridisation and storage under
every price set; (4) the regulation, read in the official text; (5) writing it as constraints; (6) its cost in 2030;
(7) 2040; (8) what the numbers depend on (the PPA cap, the scarcity hours); (9) limits.

The heavy computations (30 solves) are done by `grid.py` and stored in `results.json`; this notebook re-solves a few
points live (≈ 1.5 min) and reads the rest. Everything runs offline from a clone of the repository."""),
C("""import logging, sys, inspect
from pathlib import Path
logging.disable(logging.WARNING)          # pommes reports every parameter left at its default value
import numpy as np, pandas as pd, matplotlib.pyplot as plt
HERE = Path.cwd() if (Path.cwd() / "model.py").exists() else Path.cwd() / "D_electrolyseur"
sys.path.insert(0, str(HERE))
import model as M, figures as F
from pommes_cases.combustibles import gaz_et_co2
from pommes_cases.results import read_results
pd.set_option("display.precision", 2)
plt.rcParams.update({"axes.spines.top": False, "axes.spines.right": False, "figure.dpi": 110})
SETS = F.JEUX
NAMES = F.NOMS["en"]
KG = M.V("kg_par_mwh")                     # 30 kg of H₂ per MWh (LHV)"""),
M("""## 1. Two ways to make a kilogram of hydrogen

The **reformer** burns 1.31 MWh of gas per MWh of hydrogen and emits 0.265 t of CO₂: its cost is set by gas and CO₂.
The **electrolyser** needs 1.73 MWh of electricity per MWh of hydrogen (58 % efficiency, TYNDP 2024 for 2030) and
costs 3.4 M€ per MW of hydrogen, i.e. 1,960 €/kW of electricity: its cost is set by the electricity it buys **and**
by how many hours it runs to pay back its investment."""),
C("""rows = {}
for j in SETS:
    s = M.central(j, 2030)
    p = s.prix()
    gas, co2 = gaz_et_co2(M.H, s.jeu, s.scenario, 2030)
    smr = M.V("smr_gaz") * (gas + co2 * M.V("facteur_co2_gaz")) + M.V("smr_fixe") / 8760   # €/MWh H₂, existing reformer
    capex = M.annuite(M.V("taux"), M.V("elec_duree")) * M.V("elec_invest_2030") + M.V("elec_fixe")  # €/MW_H₂/yr
    elec_flat = M.conso(2030) * p.mean() + capex / 8760                                    # running 8,760 h
    rows[NAMES[j]] = {"mean elec. price": p.mean(), "gas": gas, "CO₂ (€/t)": co2, "reformer (€/kg)": smr / KG,
                      "electrolyser flat (€/kg)": elec_flat / KG, "low-price threshold (€/MWh)": M.seuil_prix_bas(co2)}
pd.DataFrame(rows).T"""),
M("""Without any rule, the existing reformer is the cheapest under every set in 2030: an electrolyser running flat
buys electricity at the average price and still pays its investment. The question is whether storage or a reformer
in backup lets it run only in the cheaper hours.

## 2. The site in `pommes_craft`

`pommes_cases.blocks.site_model` builds one independent `Area` per configuration; `model._composants` adds the
electrolyser, the reformer (existing: no investment, a fixed cost for the capacity kept, a 15 % minimum load and 29 %
ramps), the tanks or the cavern, and the PPA. One solve, three configurations:"""),
C("""serie = M.central("tyndp2026", 2030)
df, t = M.resoudre(M.sites_configs(serie, configs=("reformeur", "electrolyseur", "electrolyseur_cavite", "hybride")))
print(f"one solve, {t['variables']:,} variables, {t['resolution_s']:.0f} s")
df.set_index("config")[["cout_kg", "electrolyseur_mw_e", "reformeur_mw", "cavite_mwh", "part_electrolytique", "facteur_charge", "prix_moyen_paye", "emissions_kt"]]"""),
M("""* **Electrolyser alone**: to serve a flat demand without storage it must run flat, 8,760 h a year, at the average
  price.
* **With a salt cavern**: storage at 80 €/MWh lets pommes oversize the electrolyser (195 to 280 MWe for 100 MW of H₂)
  and skip the dearest hours; the cavern holds weeks of demand: it shifts production between seasons, not only
  between hours.
* **Hybrid**: the reformer covers the hours when electricity is dear; in 2030 pommes does not even build the
  electrolyser — the existing reformer is cheaper in every hour that matters.

## 3. Hybridisation and storage under every price set"""),
C("""res = read_results(HERE / "results.json")
d = pd.DataFrame(res["tables"]["sites"])
m = res["meta"]
print(f"{m['n_resolutions']} solves, {len(d)} sites, {m['temps_total_s'] / 60:.0f} min of solver time summed over the solves "
      f"(≈ 22 min on 6 cores); commit {m['commit']}; pommes {m['versions']['pommes']}, pommes_craft {m['versions']['pommes_craft']}")
c = d[d.groupe == "central"]
c[c.config.isin(F.SANS)].pivot_table(index=["annee", "jeu"], columns="config", values="cout_kg").rename(index=NAMES)[F.SANS]"""),
C("""fig = F.figure_hybridation(d, "en"); plt.show()"""),
M("""What the salt cavern is worth depends on the electrolyser's cost: the cheaper the electrolyser, the more it pays
to oversize it and store. `grid.py` re-solves 2030 with the TYNDP's 2050 cost (≈ 890 €/kW instead of 1,960):"""),
C("""cap = d[(d.annee == 2030) & d.config.isin(["electrolyseur", "electrolyseur_reservoir", "electrolyseur_cavite"])
      & d.groupe.isin(["central", "capex_bas"])]
v = cap.pivot_table(index=["jeu", "capex"], columns="config", values="cout_kg")
v["value of the cavern (€/kg)"] = v["electrolyseur"] - v["electrolyseur_cavite"]
v.rename(index=NAMES)"""),
M("""## 4. The rule, read in the official text

Commission Delegated Regulation (EU) 2023/1184 of 10 February 2023 (OJ L 157, 20.6.2023, p. 11), read in the
official text (Publications Office, Cellar):

* **Article 4(2)** — in a bidding zone whose electricity emits less than 18 gCO₂e/MJ (presumably France), grid
  electricity counts as fully renewable if the producer has *"concluded … one or more renewables power purchase
  agreements … for an amount that is at least equivalent to the amount of electricity that is claimed as fully
  renewable"* and the temporal and geographic correlation conditions (articles 6 and 7) are met.
* **Article 6 (temporal correlation)** — *"Until 31 December 2029 … the same calendar month"*; *"From 1 January
  2030 … the same one-hour period"* (a Member State may apply the hourly rule from 1 July 2027). And: the condition
  *"shall always be considered complied with"* in an hour when the day-ahead price *"is lower or equal to EUR 20 per
  MWh or lower than 0,36 times the price of an allowance to emit 1 tonne of carbon dioxide equivalent"*.
* **Article 7 (geographic correlation)** — the PPA plant is in the same bidding zone (here: France).

And the share the site must reach in the “RED III share” configurations: Directive (EU) 2023/2413 (RED III), new
**Article 22a**, read in the official text: Member States *"shall ensure that the contribution of renewable fuels of
non-biological origin … shall be at least 42 % of the hydrogen used for final energy and non-energy purposes in
industry by 2030, and 60 % by 2035"*, excluding from the denominator hydrogen used as an intermediate product for
conventional transport fuels (refineries), hydrogen from industrial residual gas and by-product hydrogen. A **national**
target: the case applies it to the site, 42 % in 2030 and 60 % in 2040 (the last target the directive sets). The
excluded hydrogen makes the archetype an ammonia or methanol plant rather than a refinery.

At a CO₂ price of 97.5 €/t (TYNDP 2026, 2030) the low-price threshold is 35 €/MWh; at 297.5 €/t (2040), 107 €/MWh —
a large share of the hours."""),
M("""## 5. Writing the rule as constraints

pommes does not know this rule: `solve_with_extra_constraints` calls a *hook* on the linopy model before solving.
For each site, `crochet_regle` adds the renewable-counted electricity `q_t` and these constraints:"""),
C("""print(inspect.getsource(M.crochet_regle))"""),
M("""The PPA plants (ground PV and onshore wind, PECD load factors of France in the prices' weather year) are paid at
the **higher of their full cost and the market value of their output** in the price series, and the site resells at
the hourly price what it does not use: without this, pommes would build PV or wind beyond need whenever their market
value exceeds their cost, and the hydrogen cost would include a power producer's profit. The PPA volume is also capped
at twice the electrolyser's consumption.

**The site buys the PPA's whole output.** In pommes, an `availability` profile is an upper bound: left alone, the
model would throw away PV and wind in the hours where they are worth nothing, and the cap would bear on the energy
injected only. `must_run=1.0` turns the bound into an equality (`operation_conversion_must_run_constraint_equality`
in pommes: output = capacity × availability, every hour), so the cap bears on the **available** energy of the
contract. A fee of 10 €/MW/yr (`ppa_epsilon`) picks the smallest PPA when several sizes cost the same (monthly rule).

Live: the hourly rule under TYNDP 2026 NT+, 2030 (≈ 1 min):"""),
C("""dr, t = M.resoudre(M.sites_configs(serie, configs=("rfnbo_horaire",)))
print(f"{t['variables']:,} variables, {t['resolution_s']:.0f} s")
print("PPA output = available energy:", np.isclose(dr.ppa_mwh, dr.ppa_dispo_mwh).all(), "; PPA / consumption:", dr.ppa_sur_conso.round(3).tolist())
dr[["cout_kg", "electrolyseur_mw_e", "reservoir_mwh", "pv_mw", "eolien_mw", "facteur_charge", "part_rfnbo", "heures_prix_bas", "seuil_prix_bas"]]"""),
M("""## 6. What hourly matching costs in 2030"""),
C("""r = c[c.annee == 2030].pivot_table(index="jeu", columns="config", values="cout_kg").rename(index=NAMES)
out = pd.DataFrame({"grid, no rule": r["electrolyseur"], "monthly": r["rfnbo_mensuelle"], "hourly": r["rfnbo_horaire"],
                    "grid, cavern": r["electrolyseur_cavite"], "hourly, cavern": r["rfnbo_horaire_cavite"],
                    "hourly, no low-price clause": r["rfnbo_horaire_sans_clause"]})
out["hourly − monthly (€/kg)"] = out["hourly"] - out["monthly"]
out["hourly − monthly (%)"] = 100 * out["hourly − monthly (€/kg)"] / out["monthly"]
out["hourly − grid, with cavern (€/kg)"] = out["hourly, cavern"] - out["grid, cavern"]
out"""),
C("""fig = F.figure_regle(d, "en"); plt.show()"""),
C("""w = d[d.famille == "meteo"].pivot_table(index="meteo", columns="config", values="cout_kg")
w["hourly − monthly"] = w["rfnbo_horaire"] - w["rfnbo_mensuelle"]
print("TYNDP 2026 NT+, 2030, the other two weather years:"); w"""),
C("""ppa = c[(c.annee == 2030) & c.config.str.startswith("rfnbo")][["jeu", "config", "pv_mw", "eolien_mw", "pv_valeur_marche", "pv_cout_complet",
                                                                    "eolien_valeur_marche", "eolien_cout_complet", "ppa_sur_conso"]]
ppa.assign(jeu=ppa.jeu.map(NAMES)).set_index(["jeu", "config"]).round(2)"""),
M("""How to read it:

* **Monthly matching costs nothing here**: in 2030 onshore wind is worth more on the market than it costs under all
  four sets (PV only under TYNDP 2024 and POMMES), so the PPA is paid its market value and buying it, then reselling the
  surplus, is a wash; over a month a wind PPA of ≈ 1 GW covers the electrolyser, which still runs as on the grid.
* **Hourly matching costs 0.24 to 0.31 €/kg (5.0 to 6.8 %) in 2030**: the electrolyser must follow PV and wind — larger
  (214 to 231 MWe instead of 173 to 183), running fewer hours, with 2.6 to 2.9 GWh of tanks to serve the flat demand. The two
  series whose weather is that of the PV and wind profiles (TYNDP 2026, POMMES) give 0.26-0.31 €/kg; TYNDP 2024 and
  fos-sur-mer, whose price weather is not that of the profiles, 0.24-0.25. With a **salt cavern**, hourly matching
  costs 0.07 to 0.17 €/kg more than the electrolyser with a cavern on the grid: the cavern cuts the extra cost by 35 to
  71 %. The **low-price clause** is worth 0.00 to 0.13 €/kg in 2030.
* **The weather year matters as much as the price set**: under TYNDP 2026 NT+ 2030 the hourly rule costs 0.26 €/kg
  in the main weather year (WS003), 0.54 €/kg in WS021 and 0.28 €/kg in WS029.
* **The RED III share** (42 % renewable in 2030) lets the reformer carry the rest: the hourly rule then adds only 0.03
  to 0.08 €/kg — but the site's hydrogen costs 3.2 to 3.4 €/kg instead of 2.1 to 2.5 with the reformer alone.
* The PPA volume reaches its cap (twice the electrolyser's consumption) under the hourly rule: **the cost of hourly
  matching depends on this choice of the case** (section 8), as on the PPA's price.

## 7. 2040: the cheapest electrolyser is on the grid

Without a rule, under the TYNDP 2026 CO₂ price (297.5 €/t), the cheapest option in 2040 is the electrolyser with a salt
cavern — **on the grid: its hydrogen is not RFNBO**. Under the hourly rule:"""),
C("""r40 = c[c.annee == 2040].pivot_table(index="jeu", columns="config", values="cout_kg").rename(index=NAMES)
pd.DataFrame({"reformer": r40["reformeur"], "grid, cavern (not RFNBO)": r40["electrolyseur_cavite"],
              "hourly, tanks": r40["rfnbo_horaire"], "hourly, cavern": r40["rfnbo_horaire_cavite"],
              "RED III 60 %, hourly": r40["rfnbo_red3_horaire"], "hybrid, no rule": r40["hybride"]})"""),
M("""* With a cavern, the hourly rule costs nothing (TYNDP 2024, TYNDP 2026, fos-sur-mer) to 0.55 €/kg (POMMES) more than
  the grid electrolyser with a cavern: in 2040 the low-price clause covers 4,100 to 7,900 hours (its threshold is
  0.36 × the CO₂ price: 53 or 107 €/MWh), and the cavern bridges the rest. At the TYNDP 2026 CO₂ price, **RFNBO
  hydrogen from an electrolyser with a cavern (2.6 to 2.9 €/kg) beats the reformer (4.4 €/kg)**; at the TYNDP 2024
  CO₂ price (147 €/t) the reformer stays ahead (2.3 €/kg), by only 0.07 €/kg under fos-sur-mer.
* With tanks only, hourly RFNBO hydrogen costs 3.5 to 4.1 €/kg.
* **The RED III share of 60 %** costs 2.7 to 3.4 €/kg; under TYNDP 2026 the rule costs nothing more than the hybrid.

## 8. What the numbers depend on

**The PPA cap.** `grid.py` re-solves the hourly rule of 2030 with the PPA capped at 1.5 and 3 times the
electrolyser's consumption (2 by default):"""),
C("""v = F.surcout_plafond(d).rename(index=NAMES)
v.columns = [f"hourly − monthly, PPA ≤ {x:g} × (€/kg)" for x in v.columns]
v"""),
M("""The cost of hourly matching halves when the cap goes from 1.5 to 2 times consumption, and halves again at 3 times:
a larger contract covers more hours, and its surplus is resold at the hourly price. The 2 × of the case is a choice,
not a fact: the answer to "what does hourly matching cost" depends on it as much as on the price set.

**The scarcity hours.** Model prices have a scarcity cap (3,000 €/MWh in TYNDP 2024 and fos-sur-mer; 2,778 in the
2040 TYNDP 2026 central series). A storage that avoids those hours draws part of its value from them. `grid.py`
re-solves the same sites with every price above 300 €/MWh brought down to 300:"""),
C("""g = d[d.groupe.isin(["central", "plafonne"]) & d.config.isin(["electrolyseur", "electrolyseur_reservoir", "electrolyseur_cavite"])]
t = g.pivot_table(index=["annee", "jeu"], columns=["groupe", "config"], values="cout_kg")
hours = d[d.groupe == "plafonne"].groupby(["annee", "jeu"]).heures_plafonnees.first()
pd.DataFrame({"hours > 300 €/MWh": hours,
              "cavern, published": t["central", "electrolyseur"] - t["central", "electrolyseur_cavite"],
              "cavern, capped": t["plafonne", "electrolyseur"] - t["plafonne", "electrolyseur_cavite"],
              "tanks, published": t["central", "electrolyseur"] - t["central", "electrolyseur_reservoir"],
              "tanks, capped": t["plafonne", "electrolyseur"] - t["plafonne", "electrolyseur_reservoir"]}).rename(index=NAMES, level=1)"""),
C("""fig = F.figure_sensibilites(d, "en"); plt.show()"""),
M("""Capping prices hardly changes the cost of the options with a cavern, which already avoided those hours: it is the
electrolyser *without* storage that gets cheaper. In 2030 the cavern loses all its value under fos-sur-mer (0.25 →
0 €/kg) and half under TYNDP 2024; in 2040 it keeps 0.84 to 1.41 €/kg (from 0.88 to 1.80), and the tanks keep
almost nothing (0 to 0.15 €/kg, from up to 0.75). What storage loses was owed to the scarcity hours of the price
model, which nothing guarantees in reality. Under fos-sur-mer 2030, the monthly RFNBO site (with tanks) beat the grid
electrolyser without storage (4.70 against 4.91 €/kg) only thanks to those hours: 4.65 for both with capped prices.

## 9. Limits

* **Simplified RFNBO rule**: art. 4(2) of Regulation 2023/1184 (zone presumed below 18 gCO₂e/MJ: a PPA and the
  temporal and geographic correlations suffice, **without additionality**); stored hydrogen counted as produced.
* **The RED III share is a national target**, applied here to the site.
* **The PPA cap** (2 × consumption) and its price (the higher of full cost and market value) are choices of the case;
  the cost of hourly matching depends on the cap (section 8).
* **Model prices**: floor at 0 €/MWh, scarcity cap up to 3,000 €/MWh (section 8); **perfect foresight** of the year.
* **Fixed cost of the kept reformer** (42.5 k€/MW/yr = 5 %/yr of the 850 k€/MW_H2 TYNDP CAPEX): IEA ratio, read in the
  assumptions annexes of the Global Hydrogen Review 2023, 2024 and 2026 (sourced range 37.4–42.5 k€/MW/yr, from IEAGHG
  2017-02 to IEA); the TYNDP 2024 PLEXOS inputs give 144 k€/MW/yr (16.9 %/yr, outside the literature, not retained),
  i.e. 0.40 €/kg more for the reformer — enough to flip the 2040 verdict under fos-sur-mer (0.07 €/kg).
* No grid tariff, taxes or subsidy; no pipeline to the cavern; TYNDP 2024 and fos-sur-mer prices do not have the
  weather of the PV and wind profiles."""),
M("""## To go further (mini-project leads)

* **The grid tariff** (TURPE HTB) and the **low-carbon hydrogen support** scheme: does the verdict change?
* **The PPA**: a negotiated price instead of max(full cost, market value); the contracted volume; a baseload PPA.
* **A salt cavern far from the site**: add the cost of the pipeline per kW and per km: from what distance is it useless?
* **CO₂ capture on the reformer**: when does the decarbonised reformer beat electrolysis?
* **Low-carbon hydrogen**: does grid electricity in France (nuclear) count, and under which rule?"""),
]
nb = nbf.v4.new_notebook(cells=cells, metadata={"kernelspec": {"name": "python3", "display_name": "Python 3"}})
nbf.write(nb, Path(__file__).resolve().parent / "notebook.ipynb")
print("notebook.ipynb écrit (à exécuter)")
