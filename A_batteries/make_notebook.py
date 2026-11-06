"""Écrit ``notebook.ipynb`` (sans l'exécuter) : le récit du cas A, en anglais.

    python A_batteries/make_notebook.py
    jupyter nbconvert --to notebook --execute --inplace A_batteries/notebook.ipynb
"""

from pathlib import Path

import nbformat as nbf

M, C = nbf.v4.new_markdown_cell, nbf.v4.new_code_cell
cells = [
M("""# Case A — Batteries: what does arbitrage earn for the n-th GW?

A battery buys electricity when it is cheap and sells it back when it is expensive. How much does it earn per kW
and per year in France — and what is left for the 10th or the 20th GW, once all batteries chase the same price
spread?

**Scope, said once and for all.** *Energy only*: the battery arbitrages the hourly price of a price set. No
ancillary services (FCR, aFRR), no capacity mechanism, no grid tariff, no cell degradation, perfect foresight over
the year. Ancillary services and capacity payments are real revenues for batteries today; leaving them out is a
choice of this case (they are a mini-project lead at the end). **A textbook case, not a forecast.**

**Plan.** (1) the prices a battery sees under four price sets; (2) a battery in `pommes_craft`, solved with
HiGHS; (3) what a battery costs per year; (4) the verdict under every French price series of the four sets;
(5) the n-th GW: a market of finite depth.

The heavy computations (≈ 350 price series, 30 solves) are done by `grid.py` and stored in `results.json`; this
notebook re-solves a few points live and reads the rest. Everything runs offline from a clone of the repository."""),
C("""import logging, sys
from pathlib import Path
logging.disable(logging.WARNING)          # pommes reports every parameter left at its default value
import numpy as np, pandas as pd, matplotlib.pyplot as plt
HERE = Path.cwd() if (Path.cwd() / "model.py").exists() else Path.cwd() / "A_batteries"
sys.path.insert(0, str(HERE))
import model as M, figures as F
from pommes_cases import prices
from pommes_cases.price_stats import SCARCITY
from pommes_cases.results import read_results
pd.set_option("display.precision", 1)
plt.rcParams.update({"axes.spines.top": False, "axes.spines.right": False, "figure.dpi": 110})
SETS = F.JEUX
NAMES = F.NOMS["en"]"""),
M("""## 1. The prices a battery sees

Four price sets for France, frozen in `data/prix/` with their source, licence and SHA-256 fingerprint (case 0
compares them in detail): the official outputs of the **TYNDP 2024** and **TYNDP 2026** (ENTSO-E, CC BY 4.0), the
**POMMES model run on the TYNDP 2026 assumptions** (17 gas × demand contexts, many weather years, CC BY 4.0) and
the **fos-sur-mer** study (Jodry et al. 2026, MIT). Each set has a *central* series per year; the others are its
scenarios and weather years.

What pays a battery is not the average price but the **daily spread**: the gap between the cheap and the
expensive hours of the same day."""),
C("""from grid import central as central_series
central = {j: central_series(j, 2030) for j in SETS}
P = {j: s.prix() for j, s in central.items()}
def daily_spread(p, h=2):
    d = np.sort(p.reshape(365, 24), axis=1)
    return (d[:, -h:].mean(1) - d[:, :h].mean(1)).mean()   # mean of the 2 dearest hours minus the 2 cheapest
pd.DataFrame({NAMES[j]: {"series": f"{s.scenario} / {s.meteo}", "mean (€/MWh)": P[j].mean(), "std (€/MWh)": P[j].std(),
              "mean daily spread, 2 h (€/MWh)": daily_spread(P[j]), f"hours ≥ {SCARCITY:g} €/MWh": int((P[j] >= SCARCITY).sum())}
              for j, s in central.items()}).T"""),
C("""fig, ax = plt.subplots(figsize=(10, 3.6))
week = slice(24 * 35, 24 * 42)                  # a February week
for j in SETS:
    ax.step(np.arange(168), P[j][week], where="post", color=F.COLORS[j], lw=1.6, label=NAMES[j])
ax.set_ylim(0, 300); ax.set_xticks(range(0, 169, 24)); ax.set_xlabel("hour of the week"); ax.set_ylabel("€/MWh (cut at 300)")
ax.set_title("Central 2030 series, one February week", loc="left"); ax.legend(frameon=False, fontsize=8, ncol=2); plt.show()"""),
M("""Model prices are not market prices: they move in **steps** (the variable cost of the marginal technology),
never go below **0 €/MWh** (curtailment) and jump to a **scarcity cap** (here 3,000 €/MWh) when demand is not
served. A handful of capped hours can pay a large share of a battery's revenue — we will count it.

## 2. A battery in `pommes_craft`

The model has one node, `zone`, where electricity is bought and sold at the hourly price through a `NetImport`.
`price_zone_model` builds it (it also sets load shedding and spillage explicitly to zero: without a
`LoadShedding` component pommes would offer free, unlimited load shedding, and a model that sells at the market
price would be unbounded). We add a 1 GW, 2-hour battery with a round-trip efficiency of 0.91 (TYNDP 2024) and
solve with HiGHS. Its capacity is imposed, so its investment cost does not enter the objective: the solver
maximises the arbitrage revenue."""),
C("""from pommes_cases.blocks import ZONE, price_zone_model
from pommes_cases.solve import solve_with_extra_constraints
from pommes_craft import StorageTechnology

p = P["tyndp2026"]
model, area = price_zone_model("battery_demo", {2030: p})
with model.context():
    area.add_component(StorageTechnology(
        name="battery", factor_in={"electricity": -1.0}, factor_out={"electricity": M.ETA_OUT},
        factor_keep={"electricity": 0.0}, energy_to_power_ratio=2.0,          # 2 hours: 2 MWh per MW
        invest_cost_power=0.0, invest_cost_energy=0.0, life_span=1000.0,      # imposed capacity, no cost
        power_capacity_investment_min=1000.0, power_capacity_investment_max=1000.0))   # 1 GW
lp = solve_with_extra_constraints(model)          # pommes builds the LP, HiGHS solves it
x = lp.solution["operation_storage_net_generation"].sel(area=ZONE, resource="electricity").squeeze().values  # MW, > 0 = injection
print(f"{lp.nvars:,} variables, built in {model.solve_times['construction_s']:.1f} s, solved in {model.solve_times['resolution_s']:.1f} s")
print(f"revenue: {(p * x).sum() / 1e6:.1f} M€/yr for 1 GW, i.e. {(p * x).sum() / 1e6:.1f} €/kW/yr; "
      f"{x.clip(0).sum() / (1000 * 2 * M.ETA_OUT):.0f} full cycles")"""),
C("""fig, ax = plt.subplots(figsize=(10, 3.6)); ax2 = ax.twinx()
ax.bar(np.arange(168), x[week] / 1000, color=np.where(x[week] > 0, "#1baf7a", "#d6542a"), width=1.0)
ax2.step(np.arange(168), p[week], where="post", color="#1f1e1b", lw=1.2)
ax.set_ylabel("battery: + discharge / − charge (GW)"); ax2.set_ylabel("price (€/MWh)"); ax.set_xticks(range(0, 169, 24))
ax.set_title("TYNDP 2026 NT+, 2030: the battery charges in the cheap hours and discharges in the dear ones", loc="left"); plt.show()"""),
M("""`M.arbitrage` wraps the same construction. It can stack several price series in one solve — each becomes an
independent operation year of pommes — and several batteries: a 1-, 2- and 4-hour battery do not interact as
long as they are price takers. One solve gives the four central series × three durations:"""),
C("""rev, t = M.arbitrage({j: P[j] for j in SETS}, durees=(1, 2, 4))
print(f"one solve: {t['variables']:,} variables, {t['resolution_s']:.0f} s")
rev.pivot(index="serie", columns="duree_h", values="revenu").rename(index=NAMES).rename(columns=lambda d: f"{d:g} h (€/kW/yr)")"""),
M("""## 3. What a battery costs per year

The central cost is the **TYNDP 2024** assumption for a battery commissioned in **2030**: 192 €/kW for the power
part, 171 €/kWh for the energy part, 25 years, 4 %, fixed O&M 650 €/MW/yr. Annualised:

$$c(h) = a(4\\%, 25) \\times (192 + 171\\,h) + 0.65 \\quad \\text{€/kW/yr}, \\qquad a(r, n) = \\frac{r}{1-(1+r)^{-n}} = 0.064$$

Prices have fallen faster than that: BloombergNEF's 2025 survey gives 177 $/kWh for a turnkey 4-hour system in
Europe and 73 $/kWh in China. The two variants scale the TYNDP cost to these points (factor 0.72 and 0.30, see
`hypotheses.yaml`)."""),
C("""pd.DataFrame({v: {f"{d} h": M.cout_annuel(d, v) for d in (1, 2, 4)} for v in ("tyndp2024", "bnef_europe", "bnef_chine")}).rename(
    columns={"tyndp2024": "TYNDP 2024, 2030 vintage", "bnef_europe": "Europe 2025 (BNEF)", "bnef_chine": "China 2025 (BNEF)"}).style.format("{:.1f} €/kW/yr")"""),
M("""## 4. The verdict under every price series

`grid.py` solved the arbitrage for **every** French series of 2030 and 2040 in the four sets (scenarios × weather
years), and, for each series with scarcity hours, the same series *without* them (capped hours brought down to
the highest non-capped price of the year), by packs of ≈ 25 series per solve."""),
C("""res = read_results(HERE / "results.json")
T = {k: pd.DataFrame(v) for k, v in res["tables"].items()}
print(f"{res['meta']['n_resolutions']} solves, {res['meta']['temps_total_s'] / 60:.0f} min in total ({res['meta']['date']}, commit {res['meta']['commit']})")
v = T["verdict"]
def summary(annee, duree=2):
    rows = {}
    for sp in (False, True):
        d = F.valeurs(v, annee, duree, sp)
        for j in SETS:
            s = d[d.jeu == j]
            rows[(NAMES[j], "without scarcity h" if sp else "with scarcity h")] = {
                "series": len(s), "central": s[s.central].revenu.iloc[0], "min": s.revenu.min(), "median": s.revenu.median(),
                "max": s.revenu.max(), "≥ TYNDP cost": f"{(s.revenu >= M.cout_annuel(duree)).mean():.0%}",
                "≥ Europe 2025 cost": f"{(s.revenu >= M.cout_annuel(duree, 'bnef_europe')).mean():.0%}"}
    return pd.DataFrame(rows).T
print(f"2-hour battery, revenue in €/kW/yr; annual cost {M.cout_annuel(2):.1f} (TYNDP) or {M.cout_annuel(2, 'bnef_europe'):.1f} (Europe 2025)")
summary(2030)"""),
C("""summary(2040)"""),
C("""F.figure_verdict(T, "en"); plt.show()"""),
M("""**How much of the revenue comes from scarcity hours?** For the central series, the share earned in the hours
at or above 1,000 €/MWh:"""),
C("""c = v[v.central & ~v.sans_plafond & (v.duree_h == 2)].copy()
c["share in scarcity hours"] = (c.revenu_heures_plafond / c.revenu).map("{:.0%}".format)
c.assign(set=c.jeu.map(NAMES))[["set", "annee", "h_plafond", "revenu", "revenu_heures_plafond", "share in scarcity hours"]].rename(
    columns={"annee": "year", "h_plafond": "scarcity hours", "revenu": "revenue (€/kW/yr)", "revenu_heures_plafond": "of which in scarcity hours"})"""),
M("""## 5. The n-th GW

So far the battery is a **price taker**: it buys and sells at the price of the set whatever its size. The 20th GW
then earns exactly as much per kW as the first, and if a battery is profitable, an infinite fleet is. That is
wrong: every battery buys in the same cheap hours and sells in the same dear ones, so a large fleet raises the
cheap prices and lowers the dear ones — it **erodes the spread that pays it** (cannibalisation).

To see it without leaving the exogenous price, the hook of `solve_with_extra_constraints` replaces the infinitely
deep market by a linear residual supply: when the fleet injects $x$ GW, the price becomes $p_t - s\\,x$ (and
$p_t + s\\,|x|$ when it withdraws), cut into 10 steps (`pommes_cases.blocks.price_depth_hook`). The LP stays
linear; it maximises the surplus, which is how a competitive fleet of many small owners behaves, each paid the
equilibrium price $p_t - s\\,x_t$. Every kW of the fleet earns the same, so this revenue is also what the last GW
added brings.

Scaling shows that the revenue per kW depends only on $\\sigma = s \\times N$, the price drop when the whole fleet
discharges at full power: 10 GW at $s = 1$ €/MWh per GW and 2 GW at $s = 5$ earn the same. Check:"""),
C("""s26 = central["tyndp2026"]
for gw, sig in ((10, 10.0), (2, 10.0), (10, 40.0)):
    r, t = M.arbitrage({s26.label: P["tyndp2026"]}, durees=(2,), puissance_gw=gw, sigma=sig)
    print(f"{gw:>2} GW, σ = {sig:>4.0f} €/MWh (s = {sig / gw:.1f} €/MWh per GW): {r.revenu.iloc[0]:.2f} €/kW/yr at the equilibrium price, "
          f"{r.revenu_prix_jeu.iloc[0]:.2f} if the price did not move ({t['resolution_s']:.1f} s)")"""),
M("""`grid.py` computed the revenue for σ = 4, 10, 20 and 40 €/MWh on the central 2030 series of each set; the curve
in fleet size follows for any slope $s$. The slope of the French market is **not calibrated** here — it is the
first mini-project lead. With $s = 1$ €/MWh per GW, 10 GW discharging lower the price by 10 €/MWh."""),
C("""F.figure_nieme(T, "en", s=1.0); plt.show()"""),
C("""def n_star(j, s, cost):
    sig, r = F.courbe(T, j)
    if r[0] < cost: return 0.0
    if s == 0: return np.inf
    if r[-1] >= cost: return np.nan            # beyond the computed grid
    k = np.argmax(r < cost)                    # first grid point below the cost; linear interpolation in σ
    return np.interp(cost, [r[k], r[k - 1]], [sig[k], sig[k - 1]]) / s
rows = {}
for cost in ("tyndp2024", "bnef_europe", "bnef_chine"):
    for s in (0.5, 1.0, 2.0):
        rows[(cost, s)] = {NAMES[j]: n_star(j, s, M.cout_annuel(2, cost)) for j in SETS}
print("Fleet size (GW) up to which a 2-hour battery covers its annual cost; 0 = not even the first GW, NaN = beyond the grid")
pd.DataFrame(rows).T.rename_axis(["cost", "s (€/MWh per GW)"])"""),
M("""**Cross-check: let pommes size the fleet.** With an investment cost in the objective and a market of fixed
slope (steps of 0.25 GW), pommes chooses the fleet itself; it should stop where the revenue of the last kW equals
its cost — the size read on the curve above (the step widths differ, hence a small gap)."""),
C("""j, s, cost = "tyndp2024", 1.0, "bnef_europe"
opt = M.optimal_fleet(P[j], s_par_gw=s, duree_h=2, cout=cost, max_gw=30)
print(f"{NAMES[j]}, s = {s} €/MWh per GW, cost {opt['cout']:.1f} €/kW/yr: pommes builds {opt['puissance_gw']:.1f} GW "
      f"(revenue {opt['revenu']:.1f} €/kW/yr, solved in {opt['resolution_s']:.0f} s); the curve gives {n_star(j, s, M.cout_annuel(2, cost)):.1f} GW")"""),
M("""## 6. What we learn, and what is left out

- **The verdict depends on the price set more than on anything else.** The same 2-hour battery, at the same cost,
  is profitable under one set and loses money under another; within a set, the gas price and the weather year move
  it again. The tables above give the counts — read them before quoting a single number.
- **Scarcity hours weigh heavily** where they exist: a few hours capped at 3,000 €/MWh can pay a large part of the
  revenue. A model's scarcity price is a modelling convention (the value of lost load), not a forecast.
- **The n-th GW earns less than the first.** A price-taker calculation says nothing about how many GW the market
  can absorb; with a finite depth, the profitable fleet size is finite and very sensitive to the slope $s$, which
  nobody measured here.
- **Cost matters as much**: with 2025 European system prices instead of the TYNDP 2030 vintage, the annual cost
  of a 2-hour battery drops from ≈ 35 to ≈ 25 €/kW/yr.

**Left out on purpose**: ancillary services (FCR, aFRR), the capacity mechanism, grid tariffs, degradation,
imperfect foresight. Each is a mini-project:

1. calibrate the depth of the French market (observed prices, or a multi-node model where the neighbours absorb
   part of the fleet's injections);
2. add ancillary services and the capacity mechanism;
3. a cost per cycle or a cap on cycles, and the lifetime that follows;
4. dispatch on the day-ahead forecast rather than on actual prices;
5. a battery co-located with a solar farm behind one grid connection."""),
]
nb = nbf.v4.new_notebook(cells=cells, metadata={"kernelspec": {"name": "python3", "display_name": "Python 3", "language": "python"},
                                                "language_info": {"name": "python"}})
out = Path(__file__).resolve().parent / "notebook.ipynb"
nbf.write(nb, out)
print(out)
