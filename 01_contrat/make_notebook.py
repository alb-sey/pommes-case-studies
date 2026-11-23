"""Écrit ``notebook.ipynb`` (sans l'exécuter) : le récit du cas 1, en anglais.

    python 01_contrat/make_notebook.py
    jupyter nbconvert --to notebook --execute --inplace 01_contrat/notebook.ipynb
"""

from pathlib import Path

import nbformat as nbf

M, C = nbf.v4.new_markdown_cell, nbf.v4.new_code_cell
cells = [
M("""# Case 1 — Is the contract that gets solar and wind built worth what it costs?

In France, the solar and wind farms of the State's tenders are paid through a form of **contract for difference**:
a strike price (the price guaranteed to the producer) is fixed in advance; when the market price is below it, the
State pays the gap, when it is above, the producer pays it back. The contract makes financing cheaper (the producer no
longer bears the price risk), but the State takes that risk. **Question: under the price futures published for France,
does the contract cost the State more or less, on average, than what the cheaper financing saves? And what risk is
left to the producer?**

**Scope.** Ground-mounted solar, onshore wind and fixed offshore wind, commissioned in 2030 or 2040. The plant does
not move the price (*price taker*); energy revenues only (no capacity mechanism, guarantees of origin or ancillary
services); national production profiles; rates of return before tax. **A textbook case, not a forecast.**

**No optimisation**: everything is an hour-by-hour sum over the repository's price sets and the production profiles
of the *same weather year*, so every number below is recomputed live in a few seconds. `grid.py` stores the full
grid in `results.json` (and `results.csv`, `tableur.xlsx` for spreadsheet users).

**Plan.** (1) what a MW earns on the market: capture price and value factor; (2) a pitfall: crossing weather years;
(3) the cost in the commissioning year; (4) a revenue path and the rate of return; (5) the contract: strike price,
cost to the State, financing saving — the verdict, and how solid it is; (6) the risk left to the producer, over 30
weather years; (7) contract designs, and how to write your own; (8) a witness: a peaking turbine; (9) for fast
groups."""),
C("""import logging, sys
from pathlib import Path
logging.disable(logging.WARNING)
import numpy as np, pandas as pd, matplotlib.pyplot as plt
HERE = Path.cwd() if (Path.cwd() / "analyse.py").exists() else Path.cwd() / "01_contrat"
sys.path.insert(0, str(HERE))
import analyse as A
from pommes_cases.results import read_results
from pommes_cases.meteo import ws_poids
R = read_results(HERE / "results.json")
T = {k: pd.DataFrame(v) for k, v in R["tables"].items()}
pd.set_option("display.precision", 2)
plt.rcParams.update({"axes.spines.top": False, "axes.spines.right": False, "figure.dpi": 110})
FIL, FUT = A.NOMS["en"], A.NOMS_FUTURS["en"]
# column names of the stored tables, in English, for display
EN = {"annee": "year", "filiere": "technology", "futur": "future", "meteo": "weather", "jeu": "price set",
      "meteo_prix": "price weather", "meteo_profil": "profile weather", "prix_moyen": "mean price",
      "prix_capte": "capture price", "facteur_valeur": "value factor", "revenu_kw": "revenue €/kW/yr",
      "fv_meme_meteo": "value factor, same weather", "fv_meteos_croisees": "value factor, crossed weather",
      "capex": "capex €/kW", "annuite_contrat": "annuity at 4 %", "economie_financement": "financing saving",
      "prix_exercice": "strike €/MWh", "cout_etat": "cost to State, weighted years",
      "cout_etat_production_moyenne": "cost to State, average output", "effet_volume": "volume effect",
      "marge": "margin", "taux_equilibre": "break-even market rate", "camp": "camp", "tri": "IRR",
      "paiement_etat": "State payment", "recette_producteur": "producer receipts", "etat_moyen": "State, mean",
      "etat_min": "State, min", "etat_max": "State, max", "producteur_moyen": "producer, mean",
      "producteur_min": "producer, min", "producteur_max": "producer, max", "producteur_ecart_type": "producer, std",
      "rente_mw": "rent €/MW/yr", "heures_au_dessus": f"hours above {A.V('pointe_variable')} €/MWh",
      "heures_rarete": f"hours ≥ {A.V('seuil_rarete')} €/MWh",
      "annuite_mw": "annuity at 4 % €/MW/yr", "annuite_mw_marche": "annuity at 8 % €/MW/yr",
      "ajout_gw": "added GW", "paiement_kw": "contract payment €/kW/yr"}
def en(d):
    d = d.rename(columns=EN)
    for c, m in (("technology", FIL), ("future", FUT)):
        if c in d:
            d[c] = d[c].map(lambda x: m.get(x, x))
    return d
print("price sets:", {j: m["licence"] for j, m in R["meta"]["jeux_prix"].items()})"""),
M("""## 1. What a MW earns on the market

The **capture price** of a technology is the average of the hourly prices weighted by its production; divided by
the average price, it gives the **value factor**. Prices: TYNDP 2026 National Trends+ (NT+, the central scenario of
the European ten-year network plan, draft of June 2026), for each of its three weather years. Profiles: the PECD 2026
capacity factors of France for the *same* weather year (`data/meteo`), so wind, sun and price belong to the same hour.

The case also uses **stage 1**: the hourly prices that the POMMES model (16 zones) computes on the same TYNDP 2026 NT+
assumptions (price set `etage1_tyndp2026`), in two families (TYNDP assumptions, or the French PPE path) and three gas
prices (15, 30, 65 €/MWh), plus 30 weather years for France at TYNDP gas."""),
C("""rows = []
for year in (2030, 2040):
    for ws, w in ws_poids(year).items():
        p = A.serie("tyndp2026", "NT+", year, ws)
        for f in A.FILIERES:
            v = A.valeur(p, A.profil(f, year, ws))
            rows.append({"year": year, "weather": ws, "weight": w, "technology": FIL[f], "mean price": v["prix_moyen"],
                         "capture price": v["prix_capte"], "value factor": v["facteur_valeur"],
                         "revenue €/kW/yr": v["revenu_kw"]})
live = pd.DataFrame(rows)
live.pivot_table(index=["year", "weather"], columns="technology", values="value factor").round(3)"""),
C("""cap = T["capacites"].set_index("annee")
gw = (cap[["capacite_pv", "capacite_pv_toiture", "capacite_eolien_terrestre", "capacite_eolien_mer", "capacite_nucleaire"]] / 1000).round(1)
gw.columns = ["solar (ground)", "solar (rooftop)", "onshore wind", "offshore wind", "nuclear"]
gw.index.name = "year"
gw["hours below 5 €/MWh"] = [f"{a}–{b}" for a, b in zip(cap.heures_sous_5_min, cap.heures_sous_5_max)]
gw   # TYNDP 2026 NT+, France, GW"""),
M("""The value factor of solar falls from 2030 to 2040 while the solar fleet roughly doubles: this is **cannibalisation**
— but only *in part*: offshore wind, onshore wind and nuclear grow too, and the near-zero-price hours multiply. The
model prices have a floor at 0 €/MWh (no negative prices) and few scarcity hours: a limit to keep in mind."""),
M("""## 2. A pitfall: prices and profiles from different weather years

The TYNDP 2024 and fos-sur-mer price sets have no profile of the same weather in the repository. Crossed with the
profile of TYNDP 2026's main weather year, they give these value factors (`results.json`, table `piege_meteo`):"""),
C("""p = en(T["piege_meteo"])
p.pivot_table(index=["price set", "year"], columns="technology", values="value factor").round(3)"""),
M("""Wind comes out close to the average price, or above it. Is it the price set, or the crossing? Same price set
(stage 1, 30 weather years), every pair of different years:"""),
C("""x = A.meteo_croisee(2030, "eolien_terrestre")
print(f"onshore wind 2030: value factor {x['fv_meme_meteo']:.3f} with the same weather, "
      f"{x['fv_meteos_croisees']:.3f} with crossed weather ({x['n_paires']} pairs)")
en(T["meteo_croisee"])[["year", "technology", "value factor, same weather", "value factor, crossed weather"]].round(3)"""),
M("""Crossing weather years removes the link between windy hours and low prices: wind looks worth as much as the
average price, or more. Solar barely moves (the daily cycle dominates). This is why the verdict below uses only
TYNDP 2026 and stage 1, whose weather years have profiles."""),
M("""## 3. The cost in the commissioning year

RTE (2026) gives costs in 2024 (€ 2025, grid connection excluded) and *first estimates* of their change by 2050: −15 %
on solar hardware, −50 % on onshore wind hardware, −30 % on offshore hardware (a consultation proposal). The case
interpolates in a straight line to the commissioning year. Case D's costs (TYNDP 2024, read in
`D_electrolyseur/hypotheses.yaml`) are a second axis."""),
C("""rows = []
for f in A.FILIERES:
    for src, y in (("rte_2024", 2024), ("rte", 2030), ("rte", 2040), ("cas_d", 2030)):
        if src == "cas_d" and f == "eolien_mer":
            continue
        c = A.couts(f, y, src)
        rows.append({"technology": FIL[f], "costs": {"rte_2024": "RTE 2024", "rte": "RTE", "cas_d": "case D"}[src],
                     "year": y, "capex €/kW": c.capex, "opex €/kW/yr": c.opex, "life (yr)": c.duree,
                     "annuity 4 %": A.annuite(c, .04), "annuity 8 %": A.annuite(c, .08)})
pd.DataFrame(rows).round(1)"""),
M("""Check: with the 2024 costs and RTE's normative load factors (scenario M0 of RTE's 2026 annex: 14.5 %, 28 %, 39 %),
the levelised costs at 4 % and 8 % are:"""),
C("""for f in A.FILIERES:
    c, fc = A.couts(f, 2024, "rte_2024"), A.fc_normatif(f)
    print(f"{FIL[f]:22s} load factor {fc:.1%}   LCOE 4 % {A.lcoe(c, .04, 8.76 * fc):6.1f}   8 % {A.lcoe(c, .08, 8.76 * fc):6.1f} €/MWh")"""),
M("""## 4. A revenue path and the rate of return

A plant lives 25 years: one year of prices is not enough. The case takes the weighted revenue of each target year of
a future (2030, 2035, 2040, and 2050 for TYNDP 2026), joins them in straight lines and keeps the last one afterwards.
The **internal rate of return** (IRR) is the rate at which these revenues, net of operating costs, exactly repay the
investment. Seven futures: TYNDP 2026 NT+, and stage 1 under the TYNDP assumptions or the French PPE path, with gas
at 15, 30 or 65 €/MWh."""),
C("""fig, ax = plt.subplots(figsize=(7.5, 3.6))
for fu in A.FUTURS:
    d = A.annuel(fu, "eolien_terrestre")
    ax.plot(range(2030, 2055), A.trajectoire(d, 2030, 25), label=FUT[fu])
c = A.couts("eolien_terrestre", 2030)
for r, ls in ((.04, "--"), (.08, ":")):
    ax.axhline(A.annuite(c, r), color="k", ls=ls, lw=1, label=f"annuity at {r:.0%}")
ax.set_ylabel("€/kW/yr"); ax.set_title("Onshore wind commissioned in 2030: market revenue path")
ax.legend(fontsize=7, ncol=2); plt.show()"""),
C("""ver = pd.DataFrame([A.verdict(f, 2030, fu) for f in A.FILIERES for fu in A.FUTURS])
irr = en(ver).pivot(index="future", columns="technology", values="IRR")
(irr * 100).round(1)   # IRR without contract, %, RTE costs of 2030 (NaN: below −20 %)"""),
C("""d = pd.DataFrame([A.verdict(f, 2030, "tyndp2026", "cas_d") for f in ("pv", "eolien_terrestre")])
en(d)[["technology", "capex €/kW", "annuity at 4 %", "IRR"]].round(3)   # case D costs, TYNDP 2026 NT+"""),
M("""Without a contract, nothing pays at 8 % with RTE's costs in these price sets; with case D's costs, onshore wind
and solar do in some futures. **The cost source decides as much as the prices** — which is why it is an axis."""),
M("""## 5. The contract: strike price, cost to the State, financing saving

The **strike price** is fixed in advance: the annuity at the contract rate (4 %) divided by the average production
of the 90 French profiles (30 weather years × 2030, 2035, 2040). Each year the State pays Σ (strike − price) ×
production, positive or negative. Over the plant's life, its average cost (levelised at 4 %) is set against the
**financing saving**: the annuity at 8 % (a plant sold on the market) minus the annuity at 4 % (under contract).
Below the saving, the contract acts mostly as an *insurance* that makes financing cheaper; above it, it is first a
*subsidy*."""),
C("""fig, axes = plt.subplots(1, 3, figsize=(11, 3.8), sharey=False)
for ax, f in zip(axes, A.FILIERES):
    v = ver[ver.filiere == f]
    ax.bar(range(len(v)), v.cout_etat, color=["#2a78d6" if c == "assurance" else "#d65a2a" for c in v.camp])
    ax.axhline(v.economie_financement.iloc[0], color="k", lw=1.2, label="financing saving")
    ax.set_xticks(range(len(v)), [FUT[x] for x in v.futur], rotation=70, fontsize=7)
    ax.set_title(f"{FIL[f]} (strike {v.prix_exercice.iloc[0]:.1f} €/MWh)", fontsize=9)
axes[0].set_ylabel("contract cost to the State, €/kW/yr"); axes[0].legend(fontsize=7)
fig.suptitle("Commissioned in 2030, RTE costs: blue = below the saving (insurance), orange = above (subsidy)", fontsize=9)
plt.tight_layout(); plt.show()"""),
M("""The strike price rests on the *average* production, because it is fixed before the plant is built; the cost, on
the production of the three weighted weather years of each future. A second column keeps each future's capture price
but takes the average production: the gap between the two is a **volume effect** (a calm year means fewer MWh on
which the State pays the gap). The table also gives the **margin** (saving minus cost) and the **break-even market
rate**, at which the saving equals the cost: above it, the contract is an insurance."""),
C("""cols = ["technology", "future", "cost to State, weighted years", "cost to State, average output", "financing saving",
        "margin", "break-even market rate", "camp"]
v = en(T["verdicts"].query("couts == 'rte'"))
v.query("annee_service == 2030")[cols].round(3)"""),
C("""# the same in 2040 (lower costs), read from results.json
v.query("annee_service == 2040")[cols].round(3)"""),
C("""rb = R["tables"]["robustesse"][0]
print(f"{rb['n_proches']} of {rb['n_verdicts']} verdicts have a margin smaller than {rb['bande_revenu']:.0%} of the "
      f"levelised revenue (the uncertainty on the euro year of the prices)")
for r in A.V("taux_marche_variantes"):
    print(f"at a market rate of {r:.0%} instead of {A.V('taux_marche'):.0%}: {rb[f'changent_a_{round(100 * r)}']} camps change")"""),
C("""# live and stored values agree
stored = T["verdicts"].query("couts == 'rte' and annee_service == 2030").set_index(["filiere", "futur"]).cout_etat
assert np.allclose(ver.set_index(["filiere", "futur"]).cout_etat.loc[stored.index], stored, atol=1e-3)
print("live verdicts = results.json")"""),
M("""## 6. The risk left to the producer

The contract pays on the plant's *actual* output: in a calm year the producer sells less, whatever the strike price.
Onshore wind commissioned in 2030, the year 2040, the 30 weather years of stage 1 (TYNDP gas):"""),
C("""y = pd.DataFrame(A.annees_meteo("eolien_terrestre"))
fig, ax = plt.subplots(figsize=(7, 3.4))
ax.scatter(y.paiement_etat, y.recette_producteur, s=18)
ax.axhline(y.annuite_contrat.iloc[0], color="k", lw=1, ls="--", label="annuity at 4 %")
ax.set_xlabel("State payment that year, €/kW"); ax.set_ylabel("producer receipts (market + contract), €/kW")
ax.legend(); plt.show()
en(y)[["State payment", "producer receipts"]].describe().loc[["min", "mean", "max"]].round(1)"""),
M("""## 7. Contract designs — and how to write your own

A design is a **rule**: from the price `p`, the actual output `q`, a reference output `q_ref` and the strike `k`, it
returns the State's payment hour by hour. `A.evaluer(rule)` scores it over the 30 weather years: average cost to the
State, spread, producer receipts. Three rules are given; the reference output of the *financial* one is the hourly
average of the 30 years, fixed in advance (it does not depend on the year's weather). From 17 July 2027, direct
price support for new wind, solar, geothermal, run-of-river and nuclear plants must take the form of *two-way
contracts for difference or equivalent schemes* that do not distort operation, dispatch and maintenance decisions
(art. 19d of Regulation (EU) 2019/943, inserted by Regulation (EU) 2024/1747)."""),
C("""f = pd.DataFrame({A.NOMS_REGLES["en"][k]: A.evaluer(r) for k, r in A.REGLES.items()}).T
en(f)[["strike €/MWh", "annuity at 4 %", "State, mean", "State, min", "State, max", "producer, mean", "producer, min",
       "producer, max", "producer, std"]].astype(float).round(1)"""),
M("""At the same strike price, the financial design costs the State far less, because the producer now carries the low
capture price of windy years — and would ask for a higher strike. **Your turn**: write a rule, then look for the strike
price that gives the producer its annuity on average. An example, a *collar* (the State pays only below a floor, the
producer pays back only above a cap):"""),
C("""def collar(p, q, q_ref, k, floor=40.0, cap=70.0):
    return (np.maximum(floor - p, 0) - np.maximum(p - cap, 0)) * q
en(pd.Series(A.evaluer(collar)).to_frame().T)[["State, mean", "State, min", "State, max", "producer, mean",
                                               "producer, min", "producer, max"]].astype(float).round(1)"""),
M("""## 8. A witness: a peaking turbine

Under the same TYNDP 2026 prices of 2030, a peaking turbine (110 €/MWh variable cost, 500 €/kW over 25 years) earns
almost nothing against its annuity, at the contract rate (4 %) as at the market rate (8 %): the published park (NT+)
is set by national policies, not chosen by a market, and its prices have no scarcity hours."""),
C("""en(T["temoin_pointe"])[["weather", "rent €/MW/yr", EN["heures_au_dessus"], EN["heures_rarete"],
                         "annuity at 4 % €/MW/yr", "annuity at 8 % €/MW/yr"]].round(0)"""),
M("""## 9. For fast groups

- **Second stage — what if the plants pushed the price down?** Case F's multi-country model, with 10, 20 then 40 GW
  more solar, onshore or offshore wind in France (`etage2.py`, ten HiGHS solves precomputed in `etage2.json`). Each
  solve takes **5 to 11 GB of memory**: not on an 8 GB laptop; the results are precomputed. Read differences, not
  levels: the starting multi-node price is not the published one. Do not use the France-only block (`systeme_fr`) for
  this: its price copies the neighbours'.
- **Contract design**: your own rule (section 7), and the strike price the producer would ask.
- **Links**: with case 2 (prices of a park chosen by an investment model, where the turbine pays exactly), with case 3
  (does the verdict hold on the price of a simplified model?), with cases A, D and F."""),
C("""p2 = HERE / "etage2.json"
if p2.exists():
    e2 = en(pd.DataFrame(read_results(p2)["tables"]["etage2"]))
    display(e2[["technology", "added GW", "mean price", "capture price", "value factor", "contract payment €/kW/yr"]].round(3))
else:
    print("etage2.json not computed yet (python 01_contrat/etage2.py)")"""),
M("""## Limits

Price taker (the second stage lifts it); model prices with a floor at 0 €/MWh and few scarcity hours; national
profiles, not a site — for offshore wind, the PECD profiles give France a higher load factor than RTE's 39 %, and at
39 % its only "insurance" camp of 2030 becomes a subsidy (`cout_etat_fc_rte` in `results.csv`); RTE's cost changes
are consultation proposals, applied to whole categories; a real contract lasts 20 years, not the 25 of the plant's
life, and the strike price here is in constant euros, without indexation; the financing saving is not a net gain for
society, part of it is a risk moved from the producer to the State; the euro year of the price sets is not always
stated (± 5 % of revenue moves the onshore IRR by about ± 0.6 point); IRR before tax against after-tax reference rates;
energy revenues only. **A textbook case, not a forecast.**"""),
]

nb = nbf.v4.new_notebook(cells=cells, metadata={"kernelspec": {"name": "python3", "display_name": "Python 3"}})
nbf.write(nb, Path(__file__).with_name("notebook.ipynb"))
print("notebook.ipynb écrit")
