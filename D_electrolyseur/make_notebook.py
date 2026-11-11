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
year. **A textbook case, not a forecast.** The case takes over the repository's earlier Fos-sur-Mer case, now on the
published price sets.

**Plan.** (1) the prices and the reformer's cost; (2) the site in `pommes_craft`; (3) hybridisation and storage under
every price set; (4) the regulation, read in the official text; (5) writing it as constraints; (6) its cost.

The heavy computations (14 solves) are done by `grid.py` and stored in `results.json`; this notebook re-solves a few
points live (≈ 2 min) and reads the rest. Everything runs offline from a clone of the repository."""),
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
* **With a salt cavern**: storage at 80 €/MWh lets pommes oversize the electrolyser (200 to 280 MWe for 100 MW of H₂)
  and skip the dearest hours; the cavern holds weeks of demand: it shifts production between seasons, not only
  between hours.
* **Hybrid**: the reformer covers the hours when electricity is dear; in 2030 pommes does not even build the
  electrolyser — the existing reformer is cheaper in every hour that matters.

## 3. Hybridisation and storage under every price set"""),
C("""res = read_results(HERE / "results.json")
d = pd.DataFrame(res["tables"]["sites"])
print(f"{res['meta']['n_resolutions']} solves, {len(d)} sites, {res['meta']['temps_total_s'] / 60:.0f} min (commit {res['meta']['commit']})")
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

Live: the hourly rule under TYNDP 2026 NT+, 2030 (≈ 1 min):"""),
C("""dr, t = M.resoudre(M.sites_configs(serie, configs=("rfnbo_horaire",)))
print(f"{t['variables']:,} variables, {t['resolution_s']:.0f} s")
dr[["cout_kg", "electrolyseur_mw_e", "reservoir_mwh", "pv_mw", "eolien_mw", "facteur_charge", "part_rfnbo", "heures_prix_bas", "seuil_prix_bas"]]"""),
M("""## 6. What hourly matching costs"""),
C("""r = c[c.annee == 2030].pivot_table(index="jeu", columns="config", values="cout_kg").rename(index=NAMES)
out = pd.DataFrame({"grid, no rule": r["electrolyseur"], "monthly": r["rfnbo_mensuelle"], "hourly": r["rfnbo_horaire"],
                    "hourly, cavern": r["rfnbo_horaire_cavite"], "hourly, no low-price clause": r["rfnbo_horaire_sans_clause"]})
out["hourly − monthly (€/kg)"] = out["hourly"] - out["monthly"]
out["hourly − monthly (%)"] = 100 * out["hourly − monthly (€/kg)"] / out["monthly"]
out"""),
C("""fig = F.figure_regle(d, "en"); plt.show()"""),
C("""w = d[d.famille == "meteo"].pivot_table(index="meteo", columns="config", values="cout_kg")
w["hourly − monthly"] = w["rfnbo_horaire"] - w["rfnbo_mensuelle"]
print("TYNDP 2026 NT+, 2030, the other two weather years:"); w"""),
M("""How to read it:

* **Monthly matching costs nothing here**: the PPA is paid its market value (wind and PV are worth more on the
  market than they cost under these price sets), so buying it and reselling the surplus is a wash; over a month the
  PPA easily covers the electrolyser, which still runs as it would on the grid.
* **Hourly matching costs 0.16 to 0.30 €/kg (3 to 6.5 %) in 2030**: the electrolyser must follow PV and wind — larger
  (≈ 215 MWe), running fewer hours, with 2 to 3 GWh of tanks to serve the flat demand. A salt cavern halves the
  extra cost or more. The **low-price clause** is worth 0.01 to 0.14 €/kg in 2030; in 2040, with CO₂ at 297.5 €/t,
  its threshold (107 €/MWh) covers most hours.
* **The weather year matters as much as the price set**: under TYNDP 2026 NT+ 2030 the hourly rule costs 0.23 €/kg
  in the main weather year and 0.51 €/kg in WS021.
* **42 % renewable** (the 2030 industry target of RED III, applied to the site) lets the reformer carry the rest:
  the hourly rule then adds only 0.02 to 0.07 €/kg — but the site's hydrogen costs 3.2 to 3.4 €/kg instead of 2.1 to
  2.5 with the reformer alone.
* The PPA volume reaches its cap (twice the electrolyser's consumption) under the hourly rule: **the cost of hourly
  matching depends on this choice of the case**, as on the PPA's price. Both are in `hypotheses.yaml`, and are the
  first mini-project leads.

## To go further (mini-project leads)

* **The grid tariff** (TURPE HTB) and the **low-carbon hydrogen support** scheme: does the verdict change?
* **The PPA**: a negotiated price instead of max(full cost, market value); the contracted volume; a baseload PPA.
* **A salt cavern far from the site**: add the cost of the pipeline per kW and per km: from what distance is it useless?
* **CO₂ capture on the reformer**: when does the decarbonised reformer beat electrolysis?
* **Low-carbon hydrogen**: does grid electricity in France (nuclear) count, and under which rule?"""),
]
nb = nbf.v4.new_notebook(cells=cells, metadata={"kernelspec": {"name": "python3", "display_name": "Python 3"}})
nbf.write(nb, Path(__file__).resolve().parent / "notebook.ipynb")
print("notebook.ipynb écrit (à exécuter)")
