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
(5) the n-th GW: a market of finite depth, whose slope is calibrated on a model of France and its neighbours.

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
the **fos-sur-mer** study (Jodry et al. 2026, *Energy Policy*, doi:10.1016/j.enpol.2026.115258, MIT). Each set has a *central* series per year; the others are its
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
never go below **0 €/MWh** (curtailment) and jump to a **scarcity cap** (3,000 €/MWh in TYNDP 2024, POMMES and fos-sur-mer; 1,000 to 2,864 €/MWh in the draft TYNDP 2026) when demand is not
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

Three variants, each scaled onto the power/energy split of the TYNDP (same lifetime, rate and fixed O&M):

- an **open source**: NREL's *Cost Projections for Utility-Scale Battery Storage: 2025 Update* (Cole, Ramasamy and
  Turan, June 2025, table 2, [nrel.gov/docs/fy25osti/93281.pdf](https://www.nrel.gov/docs/fy25osti/93281.pdf)) gives
  279 $₂₀₂₄/kWh for a complete 4-hour system in 2030 (mid projection; 334 $/kWh in 2024), i.e. 1,031 €/kW at the 2024
  exchange rate — 1.18 times the TYNDP cost. These are US costs, higher than European ones; and NREL itself would
  annualise them over 15 years with a fixed O&M of 4 %/yr of the investment (≈ 70 to 80 €/kW/yr for 2 h), not with the
  TYNDP finance used here;
- **observed 2025 prices**, which have fallen faster: BloombergNEF's 2025 survey gives 177 $/kWh for a turnkey 4-hour
  system in Europe and 73 $/kWh in China (factor 0.72 and 0.30). The survey itself is paywalled: these numbers are
  quoted by Energy-Storage.News (status *repris* in `hypotheses.yaml`); whether “turnkey” includes grid connection and
  EPC is not said in the article.

The scaling factors are computed by `M.facteur_cout` from the lines of `hypotheses.yaml` (price, exchange rate): change
one and the cost follows.

**Checked against the TYNDP 2024 document.** The central figures come from pommes-tyndp, a conversion of the TYNDP 2024
scenario data to the pommes format. The TYNDP 2024 document itself (*Final Supply Inputs for TYNDP 2024 Scenarios*,
sheet 2.1, [2024.entsos-tyndp-scenarios.eu/download](https://2024.entsos-tyndp-scenarios.eu/download/)) gives a single
investment for a 4-hour battery in 2030, 716 €/kW, a 30-year life and a fixed O&M of 17,912 €/MW/yr — not the 650 of
pommes-tyndp. The split differs (more investment and almost no O&M in pommes-tyndp), the annual cost barely: see the
last column.

**4 % is a planner's rate.** An investor's cost of capital is higher, and with ≈ 350 cycles a year the battery may not
last 25 years: two sensitivities, 7 % over 25 years and 4 % over 15 years."""),
C("""variantes = {"tyndp2024": "TYNDP 2024, 2030 vintage", "nrel_2030": "NREL 2030 investment, TYNDP finance",
             "bnef_europe": "Europe 2025 (BNEF)", "bnef_chine": "China 2025 (BNEF)", "tyndp2024_doc": "TYNDP 2024 document"}
cost = pd.DataFrame({lab: {f"{d} h": M.cout_annuel(d, v) for d in (1, 2, 4)} for v, lab in variantes.items()})
cost["TYNDP, 7 % over 25 years"] = [M.cout_annuel(d, taux=float(M.H.value("taux_sensibilite"))) for d in (1, 2, 4)]
cost["TYNDP, 4 % over 15 years"] = [M.cout_annuel(d, duree_vie=float(M.H.value("duree_sensibilite"))) for d in (1, 2, 4)]
print("scaling factors:", {v: round(M.facteur_cout(v), 3) for v in ("nrel_2030", "bnef_europe", "bnef_chine", "tyndp2024_doc")})
cost.style.format("{:.1f} €/kW/yr")"""),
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
                "max": s.revenu.max(), "series ≥ TYNDP cost": f"{(s.revenu >= M.cout_annuel(duree)).mean():.0%}",
                "series ≥ Europe 2025 cost": f"{(s.revenu >= M.cout_annuel(duree, 'bnef_europe')).mean():.0%}"}
    return pd.DataFrame(rows).T
print(f"2-hour battery, revenue in €/kW/yr; annual cost {M.cout_annuel(2):.1f} (TYNDP) or {M.cout_annuel(2, 'bnef_europe'):.1f} (Europe 2025)")
summary(2030)"""),
M("""The last two columns count **series of the set**, not probabilities: the series of a set are an experimental design
(scenarios × weather years, with the gas and demand contexts of the POMMES set), not a random draw. A share of 25 %
means “a quarter of the series computed”, not “a one-in-four chance”."""),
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
M("""### How deep is the French market? Calibrating $s$

$s$ is calibrated on richer models, before the case (`calibration.py` → `calibration.json`, ≈ 1 h): $x$ GW of
2-hour batteries are added to the France of the TYNDP 2026 NT+ (2030, 2035, 2040, the three published weather years
of each), and the French price is read with and without them, in two models:

- **France and its six neighbours modelled** (`pommes_cases.europe`, case F): the neighbours' prices move too, and
  their own batteries (≈ 90 GW in Germany, Great Britain, Spain and Belgium in 2035) react;
- **France alone** (`pommes_cases.systeme_fr`, cases B and C): the neighbours buy and sell at their TYNDP price, with
  a calibrated slope of 0.25 €/MWh per GW exchanged — they absorb most of the fleet. A lower bound.

Which $s$? The case uses $s$ for one thing only, the revenue per kW. So the retained estimator, `s_rev`, is the slope
that, in this case's model (the fleet facing the no-battery price $p^0$ of the system, market of slope $s$), gives
the revenue the fleet actually earns in the system. The table also shows what one reads hour by hour: the average
price drop in the discharge hours (`baisse_decharge`) and the least-squares slope of $\\Delta p_t = s\\,x_t$
(`s_reg`)."""),
C("""cal = F.calibration()
c2 = cal[cal.duree_h == 2]
(c2[c2.modele.isin(["multi", "france"])].groupby(["modele", "annee", "x_gw"])
   [["revenu_preneur_p0", "revenu_systeme", "baisse_decharge", "hausse_charge", "s_reg", "s_rev"]].median()
   .rename(columns={"revenu_preneur_p0": "price-taker revenue (€/kW/yr)", "revenu_systeme": "revenue in the system",
                    "baisse_decharge": "price drop at discharge (€/MWh)", "hausse_charge": "price rise at charge",
                    "s_reg": "s, hourly fit", "s_rev": "s, revenue-equivalent"}))"""),
C("""F.figure_calibration("en", cal); plt.show()
m = c2[c2.modele == "multi"].s_rev
print(f"multi-node: median s_rev = {m.median():.2f} €/MWh per GW over {len(m)} points (range {m.min():.2f}-{m.max():.2f}); "
      f"retained: s = {M.PENTE:g}")
print(f"France alone, 30 weather years of 2035: median {cal[cal.modele == 'france_30ws'].s_rev.median():.2f} "
      f"(up to {cal[cal.modele == 'france_30ws'].s_rev.max():.1f} in winters with scarcity hours)")"""),
M("""What the calibration says:

- **$s$ ≈ 1.8 €/MWh per GW** with the neighbours modelled (1.3 to 2.7 depending on the year, the weather and the
  size), **0.3 to 0.6** in median (up to 1.2) if the neighbours keep their price: the depth of the French market is mostly the depth of its
  neighbours. The France-alone model of cases B and C, calibrated on price levels, is far too deep for this question.
- **Not quite linear.** $s$ falls as the fleet grows (2.5 at 2 GW, 1.4 at 20 GW in 2035): the first GW cost the most
  per GW. A single $s$ is a fair summary between 5 and 20 GW (± 20 %).
- **Why the revenue slope is larger than the hourly one** (`s_rev` ≈ 2 × `s_reg`): the system's price does not move
  along a straight line but by steps — in a third to two thirds of the discharge hours (depending on the size) it
  does not move at all, in a tenth it falls by 4 to 7 €/MWh per GW or more, when the fleet pushes the price below a
  plateau. The fleet loses more revenue to such
  steps than to a straight line of the same average slope.

`grid.py` computed the revenue for σ = 5, 15, 30 and 60 €/MWh on the **central 2030 series** of each set only; the
curve in fleet size follows for any slope. With the calibrated $s = 1.8$ €/MWh per GW, 10 GW discharging lower the
price by 18 €/MWh.

**The capped hours resist the fleet.** An hour at 3,000 €/MWh drops by only σ: with 10 GW, to 2,982 €/MWh. It still
pays the whole fleet almost at the cap, while $s$ was calibrated on years without scarcity hours (all 33 multi-node
points have none). So `grid.py` also solves, in the same runs, the version of each central series **without its capped
hours** (brought down to the highest non-capped price, as in section 4); two of the four sets have such hours
(TYNDP 2024: 2 h in 2030; fos-sur-mer: 15 h)."""),
C("""F.figure_nieme(T, "en", s=M.PENTE); plt.show()"""),
C("""def n_star(j, s, cost, sans_plafond=False):
    sig, r = F.courbe(T, j, sans_plafond=sans_plafond)
    if r[0] < cost: return 0.0
    if s == 0: return np.inf
    if r[-1] >= cost: return np.nan            # beyond the computed grid
    k = np.argmax(r < cost)                    # first grid point below the cost; linear interpolation in σ
    return np.interp(cost, [r[k], r[k - 1]], [sig[k], sig[k - 1]]) / s
rows = {}
for cost in M.COUTS:
    for s in (1.3, M.PENTE, 2.7):
        for sp in (False, True):
            rows[(cost, s, "without" if sp else "with")] = {NAMES[j]: n_star(j, s, M.cout_annuel(2, cost), sp) for j in SETS}
SIZES = pd.DataFrame(rows).T.rename_axis(["cost", "s (€/MWh per GW)", "scarcity hours"])
print("Fleet size (GW) up to which a 2-hour battery covers its annual cost, central 2030 series; "
      "0 = not even the first GW, NaN = beyond the grid")
SIZES"""),
M("""**Cross-check: let pommes size the fleet.** With an investment cost in the objective and a market of fixed
slope (steps of 0.25 GW), pommes chooses the fleet itself; it should stop where the revenue of the last kW equals
its cost — the size read on the curve above (the step widths differ, hence a small gap)."""),
C("""j, s, cost = "tyndp2024", M.PENTE, "bnef_europe"
opt = M.optimal_fleet(P[j], s_par_gw=s, duree_h=2, cout=cost, max_gw=30)
print(f"{NAMES[j]}, s = {s} €/MWh per GW, cost {opt['cout']:.1f} €/kW/yr: pommes builds {opt['puissance_gw']:.1f} GW "
      f"(revenue {opt['revenu']:.1f} €/kW/yr, solved in {opt['resolution_s']:.0f} s); the curve gives {n_star(j, s, M.cout_annuel(2, cost)):.1f} GW")
opt2 = M.optimal_fleet(M.sans_plafond(P[j]), s_par_gw=s, duree_h=2, cout=cost, max_gw=30)
print(f"without its capped hours: pommes builds {opt2['puissance_gw']:.1f} GW; the curve gives "
      f"{n_star(j, s, M.cout_annuel(2, cost), True):.1f} GW")"""),
M("""## 6. What we learn, and what is left out

- **The verdict depends on the price set more than on anything else.** The same 2-hour battery, at the same cost,
  is profitable under one set and loses money under another; within a set, the gas price and the weather year move
  it again. The tables above give the counts — read them before quoting a single number.
- **Scarcity hours weigh heavily** where they exist: a few hours capped at 3,000 €/MWh can pay a large part of the
  revenue. A model's scarcity price is a modelling convention (the value of lost load), not a forecast.
- **The n-th GW earns less than the first.** A price-taker calculation says nothing about how many GW the market
  can absorb; with a finite depth, the profitable fleet size is finite and inversely proportional to the slope $s$.
  Calibrated on France and its neighbours, $s$ ≈ 1.8 €/MWh per GW. On the central 2030 series, the table gives
  anything from 0 GW (the POMMES set at every cost but China's) to beyond the 33 GW of the grid (fos-sur-mer, with its
  scarcity hours, at the TYNDP or European cost). **Most of the large fleets rest on the scarcity hours**: without
  them, the TYNDP 2024 at the 2025 European cost supports 3 GW instead of 8, fos-sur-mer at the NREL cost nothing
  instead of 24 GW. Only Chinese 2025 prices let the TYNDP 2026 and POMMES sets support 13 to 24 GW.
- **Cost matters as much**: with 2025 European system prices instead of the TYNDP 2030 vintage, the annual cost
  of a 2-hour battery drops from ≈ 35 to ≈ 25 €/kW/yr; NREL's open 2030 projection (US) puts it at ≈ 41; an
  investor's 7 % or a 15-year life at ≈ 47-49.

**Left out on purpose**: ancillary services (FCR, aFRR), the capacity mechanism, grid tariffs, degradation (the
battery runs ≈ 360 to 460 full cycles a year), imperfect foresight. One year of prices is held for the 25 years of the
battery, and 2040 is compared with a 2030 battery. Each is a mini-project:

1. redo the calibration of $s$ another way: with neighbours under each year's weather, in 2040 once the multi-node
   model reproduces the scarcity hours of the TYNDP, or against the observed 2019-2025 prices — not in the repository:
   each student downloads them with their own ENTSO-E token (`data/telecharger_historique.py`);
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
