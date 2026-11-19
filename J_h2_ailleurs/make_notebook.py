"""Écrit ``notebook.ipynb`` (sans l'exécuter) : le récit du cas J, en anglais.

    python J_h2_ailleurs/make_notebook.py
    jupyter nbconvert --to notebook --execute --inplace J_h2_ailleurs/notebook.ipynb
"""

from pathlib import Path

import nbformat as nbf

M, C = nbf.v4.new_markdown_cell, nbf.v4.new_code_cell
cells = [
M("""# Case J — Produce hydrogen or reduced iron elsewhere in the world?

An **isolated plant, with no grid**, must deliver **100 MW of hydrogen, flat** (≈ 26,000 t a year, LHV). It owns its
solar panels and wind turbines, batteries, an electrolyser and pressurised hydrogen tanks; `pommes` sizes them all at
least annual cost, against the hourly capacity factors of one weather year at the site. Four sites, the same as in
the 2025 notebook (`legacy_tp2025/notebooks/H2_production_location.ipynb`):

| site | ERA5 point | mean PV capacity factor | mean raw wind capacity factor |
|---|---|---|---|
| France (Aude coast) | 43.00 N, 3.00 E | 0.18 | 0.42 |
| Morocco (near Tan-Tan) | 28.50 N, 10.00 W | 0.24 | 0.38 |
| Chile (Atacama) | 23.75 S, 67.50 W | 0.30 | 0.25 |
| Australia (South Australia) | 26.00 S, 137.25 E | 0.23 | 0.34 |

The profiles come from ERA5 (Copernicus, CC BY 4.0), 2015-2024, converted once and frozen in the repository
(`data/meteo/sites_era5.parquet`): **no token and no download at run time** (renewables.ninja is gone). The raw wind
factors are reduced by 18.9 % of farm losses (NREL 2022 Cost of Wind Energy Review).

**What changed since 2025.** The 2025 notebook had one fixed weather year, generic costs and a 10-year electrolyser,
and nothing left the site. Here: the same equipment costs as cases A and D (TYNDP 2024,
commissioned in 2030), ten weather years, batteries, the cost of capital as a parameter, a shaft furnace making
**direct reduced iron** (DRI), and the **delivered cost in Rotterdam** by pipeline, ammonia, liquid hydrogen or iron.

**Scope, said once.** Same equipment costs everywhere: only the cost of capital and the weather tell the countries
apart. No land, water, grid connection, taxes or subsidy; no outages; perfect foresight over the year. Transport is
computed afterwards from published unit costs (IRENA 2022, Devlin et al. 2023), not optimised. **A textbook case,
not a forecast** — and a starting point: the groups build the rest during the week.

**Plan.** (1) the weather of the four sites; (2) one site in `pommes_craft`, solved live; (3) ten weather years;
(4) sun, wind, batteries; (5) the cost of capital; (6) delivered to Rotterdam; (7) iron; (8) a backup grid; (9) leads.

The heavy computations are done by `grid.py` and stored in `results.json`; this notebook re-solves one site live
(≈ 1 min) and reads the rest. Everything runs offline from a clone of the repository."""),
C("""import logging, sys
from pathlib import Path
logging.disable(logging.WARNING)          # pommes reports every parameter left at its default value
import numpy as np, pandas as pd, matplotlib.pyplot as plt
HERE = Path.cwd() if (Path.cwd() / "model.py").exists() else Path.cwd() / "J_h2_ailleurs"
sys.path.insert(0, str(HERE))
import model as M
from pommes_cases.results import read_results
pd.set_option("display.precision", 2)
pd.set_option("display.float_format", lambda x: f"{x:.2f}")
plt.rcParams.update({"axes.spines.top": False, "axes.spines.right": False, "figure.dpi": 110})
DOC = read_results(HERE / "results.json")
RES = pd.DataFrame(DOC["tables"]["sites"])
LIV = pd.DataFrame(DOC["tables"]["livraison"])
FER = pd.DataFrame(DOC["tables"]["fer_livre"])
REF = M.ANNEE_REF
COLORS = {"france": "#2a78d6", "maroc": "#eb6834", "chili": "#1baf7a", "australie": "#eda100"}
def cost_breakdown(df):
    out = pd.DataFrame({p: df.get(f"invest_{p}_u", 0).fillna(0) + df.get(f"exploit_{p}_u", 0).fillna(0)
                        for p in ("electrolyseur", "pv", "eolien", "batterie", "reservoir")})
    out.index = df.site
    return out"""),
M("""## 1. The weather of the four sites

Mean capacity factors by year (wind net of farm losses, as the model sees it):"""),
C("""cf = pd.DataFrame({(s, y): {k: v.mean() for k, v in M.profils(s, y).items()} for s in M.SITES for y in M.ANNEES_METEO}).T
cf.index.names = ["site", "year"]
cf.unstack("site").round(3)"""),
M("""Chile has the best sun (0.30) and the weakest wind; France the best wind and the weakest sun. What matters for a
flat delivery is not only the mean but **how the two fill each other's gaps**: daily means for the reference year:"""),
C("""fig, axs = plt.subplots(2, 2, figsize=(10, 5), sharey=True)
for ax, s in zip(axs.flat, M.SITES):
    p = M.profils(s, REF)
    for k, c in (("pv", "#eb6834"), ("eolien", "#1baf7a")):
        ax.plot(p[k].reshape(365, 24).mean(axis=1), color=c, lw=0.9, label={"pv": "PV", "eolien": "wind (net)"}[k])
    ax.set_title(s); ax.set_ylim(0, 1)
axs[0, 0].legend(frameon=False); fig.supylabel("daily mean capacity factor"); fig.tight_layout()"""),
M("""## 2. One site in `pommes_craft`, solved live

`M.Site` describes a configuration; `M.resoudre` builds one `pommes` area per configuration (all in one solve),
with PV and wind as `ConversionTechnology` whose availability is the hourly capacity factor, a battery and a tank as
`StorageTechnology`, the electrolyser converting 1.73 MWh of electricity into 1 MWh of hydrogen, and a flat hydrogen
`Demand`. Two traps of `pommes` handled in `model.py`: without a `LoadShedding` component the model may shed for
free (set to zero here), and as soon as one area of a solve has a `NetImport`, the others get a free one (every area
gets an explicit zero `NetImport`)."""),
C("""live, times = M.resoudre([M.Site("chili", "chili")])
print({k: round(v, 1) if isinstance(v, float) else v for k, v in times.items()})
live[["site", "cout", "pv_mw", "eolien_mw", "batterie_mw", "batterie_mwh", "electrolyseur_mw_e", "reservoir_h",
      "facteur_charge_electrolyseur", "ecretement", "cout_elec"]].round(2)"""),
M("""In Chile `pommes` builds almost only PV, **oversized** (≈ 4 MW of panels per MW of electrolyser input), and
**batteries that run the electrolyser at night**: at 1,961 €/kWe, the electrolyser must run as many hours as
possible (load factor ≈ 0.97), and curtailing a sixth of the solar output is cheaper than leaving it idle. The
cost decomposes by equipment:"""),
C("""cost_breakdown(live).assign(total=live.cout.values)"""),
M("""## 3. Ten weather years

Each year is sized on its own (`grid.py`, family `meteo`, 8 % everywhere):"""),
C("""met = RES[RES.famille == "meteo"].pivot(index="meteo", columns="site", values="cout")[list(M.SITES)]
ax = met.plot(marker="o", color=[COLORS[s] for s in met.columns], figsize=(7, 3.2))
ax.set_ylabel("€/kg at the site"); ax.set_xlabel("weather year"); ax.legend(frameon=False, ncols=4)
met.describe().loc[["mean", "min", "max"]]"""),
M("""Chile is the cheapest every year, but the three others swap places (France is second in 2017, Australia in
2018), and the spread **within** a site from one year to another (2.25 €/kg in France) is as large as the gaps
**between** sites in a given year. A plant is sized once and lives 20 to 40 years: sizing on one year and
facing another one is a mini-project lead (§ 9).

What the site builds in the reference year, and what sizes the tank:"""),
C("""ref = RES[(RES.famille == "meteo") & (RES.meteo == REF)].set_index("site")
ref[["pv_mw", "eolien_mw", "batterie_mwh", "electrolyseur_mw_e", "facteur_charge_electrolyseur", "reservoir_h",
     "ecretement", "cout_elec", "cout"]]"""),
C("""fig, ax = plt.subplots(figsize=(9, 3))
for s in M.SITES:
    ax.plot(ref.loc[s, "j_reservoir"], color=COLORS[s], lw=1, label=s)
ax.set_ylabel("tank level (h of delivery)"); ax.set_xlabel("day of the reference year"); ax.legend(frameon=False, ncols=4)"""),
M("""Batteries carry day into night; the **tank carries the days without wind or sun**. Its size is set by the worst
run of days of the year, which is why France (good wind, poor winter sun) needs the biggest one.

## 4. Sun, wind, or both?

The same sites, reference year, when the site loses one option (`techs` family):"""),
C("""tv = RES[RES.famille == "techs"].pivot(index="site", columns="techs", values="cout")
tv.insert(0, "pv+eolien+batterie", ref.cout)
tv.loc[list(M.SITES)]"""),
C("""RES[RES.famille == "techs"].pivot(index="site", columns="techs", values="reservoir_h").loc[list(M.SITES)].assign(
    reference=ref.reservoir_h)"""),
M("""Wind is worth more than its mean capacity factor suggests: it blows at night, when PV cannot, so it saves
batteries and tank hours. Without batteries the electrolyser follows the sun and must be bigger, at 1,961 €/kWe.

## 5. The cost of capital weighs more than the sun

Everything here is investment: no fuel. The `wacc` family re-sizes each site at 4, 6, 10 and 12 % (8 % is the
reference); `wacc_pays` uses the cost of capital observed in each country for utility-scale PV in 2019-2021 (IRENA
2023, *The cost of financing for renewable power*, read on its map: France 3.4 %, Australia 4.6 %, Chile 5.7 %,
Morocco 9.1 %, nominal after tax)."""),
C("""w = pd.concat([RES[RES.famille == "wacc"], ref.reset_index()]).pivot(index="wacc", columns="site", values="cout")[list(M.SITES)]
pays = RES[RES.famille == "wacc_pays"].set_index("site")
ax = w.plot(marker="o", color=[COLORS[s] for s in w.columns], figsize=(6.5, 3.5))
for s in M.SITES:
    ax.scatter(pays.loc[s, "wacc"], pays.loc[s, "cout"], s=80, facecolors="none", edgecolors=COLORS[s], linewidths=2)
ax.set_xlabel("cost of capital"); ax.set_ylabel("€/kg at the site"); ax.legend(frameon=False, ncols=4)
pd.concat([w.T, pays[["wacc", "cout"]].rename(columns={"wacc": "country WACC", "cout": "€/kg at country WACC"})], axis=1)"""),
M("""Going from 4 to 12 % raises the cost by 83 to 84 %: about 2.9 €/kg, three times the gap between the best and the
worst site at equal cost of capital. With each country's own observed rate, the ranking turns over: France
(3.4 %) and Australia (4.6 %) come first, Chile (5.7 %) next, Morocco (9.1 %) last. These are PV rates from before the 2022 rise in interest rates, without a
hydrogen-specific risk premium: an export project would pay more.

## 6. Delivered to Rotterdam: what travels best?

`M.livraison` adds, after the solve, the chains of IRENA (2022), *Global hydrogen trade — Part II* (2030 parameters,
optimistic and pessimistic): ammonia synthesis at the export port (paid with the site's own electricity), the ship
(slope of IRENA's figure 6.4), cracking back to hydrogen in Rotterdam — whose heat burns part of the ammonia, so
**more hydrogen must be produced than is delivered** —, liquefaction, liquid-hydrogen ship with boil-off, and a new
pipeline for Morocco only. Sea distances from NGA Pub. 151. France consumes on site."""),
C("""liv = LIV[(LIV.famille == "meteo") & (LIV.meteo == REF)]
liv.pivot_table(index=["site", "chaine"], columns="niveau", values="total").loc[list(M.SITES)]"""),
C("""liv[liv.niveau == "bas"].set_index(["site", "chaine"])[["m", "production", "conversion", "transport", "reconversion", "total", "ref_france"]]"""),
M("""Three things to read. **The ship is cheap**; converting is not. **Cracking ammonia back to hydrogen** costs
about 1.4 to 1.6 kg produced per kg delivered, plus the cracker: it can more than wipe out the advantage of a
sunnier site. **Ammonia used as ammonia** (fertiliser, chemistry, maybe ship fuel) travels well: compare `total`
with `ref_france`, the same ammonia made in France.

## 7. Iron: ship the molecule, or the metal?

The `fer` family replaces the hydrogen delivery by **1 Mt/yr of DRI**: a shaft furnace (Verpoort et al. 2024:
1.9 MWh of hydrogen = 57 kg and 1.06 MWh of electricity per tonne, 321 €/(t/yr)), flat (`ruban`), or flexible
between half and full load with an **iron stock** (`stock`). Cost at the site, ore pellets excluded:"""),
C("""fer = RES[RES.famille == "fer"].set_index(["site", "four"])
fer[["cout", "electrolyseur_mw_e", "reservoir_h", "stock_fer_j", "facteur_charge_electrolyseur"]].loc[list(M.SITES)]"""),
M("""Delivered in Europe, three routes per origin country, with the same pellets (100 €/t, 1.4 t per tonne of iron)
from that country (`M.fer_livre`): make the iron at the site and ship 1 t of it (bulk freight, Devlin et al. 2023);
ship the hydrogen by its cheapest chain and make the iron in Europe (and ship 1.4 t of pellets); or make the iron at
the French off-grid site."""),
C("""FER[(FER.niveau == "bas")].pivot_table(index=["origine", "four"], columns="route", values="total")"""),
M("""A tonne of DRI only holds 57 kg of hydrogen and travels in bulk like ore: **iron travels much better than
hydrogen**. This is the *renewables pull* argument (Verpoort et al. 2024; Devlin et al. 2023): the energy-intensive
first step of steelmaking may move to where hydrogen is cheap, rather than the hydrogen moving to the steelworks.

## 8. A backup grid

The `reseau` family lets the site buy from a local grid at a flat 30, 60 or 90 €/MWh, with no power limit and no
connection cost — an upper bound on what the grid is worth:"""),
C("""g = RES[RES.famille == "reseau"]
pd.concat([g.pivot(index="site", columns="reseau", values="cout"), g.pivot(index="site", columns="reseau", values="part_reseau").add_prefix("grid share @ ")], axis=1).loc[list(M.SITES)].assign(off_grid=ref.cout)"""),
M("""The grid first replaces the tank and the oversized panels that serve a few days a year. The hydrogen made with it
is no longer renewable in the EU sense (Delegated Regulation 2023/1184) unless under a contract or on a very
renewable grid — which is what the lead below asks to model.

## 9. What this starting point does not do — mini-project leads

* **A local grid, properly**: a connection cost and the renewable hydrogen rule (hourly matching, additionality).
* **Cost of capital**: a hydrogen- and country-specific risk premium; does the ranking hold?
* **The full export chain**: terminals, port storage, a sized ship, ammonia as ship fuel.
* **Ten weather years at once**: size the plant on all of them (stack them as operation years) and see what
  holding the worst one costs.
* **Cheaper storage and electrolysers**: a salt cavern instead of tanks, the 2040 vintage of the electrolyser.
* **Better capacity factors**: air density at 4,000 m in Chile, wake losses, other sites (`data/construire_meteo.py
  sites --telecharger`, a free Copernicus account; never at run time)."""),
]
nb = nbf.v4.new_notebook(cells=cells, metadata={"kernelspec": {"name": "python3", "display_name": "Python 3"},
                                                 "nbsphinx": {"execute": "never"}})
nbf.write(nb, Path(__file__).resolve().parent / "notebook.ipynb")
print("notebook.ipynb écrit (à exécuter)")
