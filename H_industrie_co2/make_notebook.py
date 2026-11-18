"""Écrit ``notebook.ipynb`` (sans l'exécuter) : le récit du cas H, en anglais.

    python H_industrie_co2/make_notebook.py
    jupyter nbconvert --to notebook --execute --inplace H_industrie_co2/notebook.ipynb
"""

from pathlib import Path

import nbformat as nbf

M, C = nbf.v4.new_markdown_cell, nbf.v4.new_code_cell
cells = [
M("""# Case H — At what CO₂ price does French industry switch processes, and what gets locked in?

Steel, cement, glass, ammonia, methanol, olefins: each product can be made by several processes, emitting more or
less. This case runs **pommes-industry** (public model, code MIT, data CC BY 4.0), **reduced to France**, at an
**annual step from 2015 to 2050**, with **perfect foresight**: a fixed product demand is met at least total cost by
≈ 110 processes that buy energy and materials at given prices.

**The question.** From what CO₂ price does the French fleet move to capture, hydrogen or electricity, product by
product and year by year? What does it then ask of the power system? And what does a plant built in 2030 for too low
a CO₂ price impose until 2050? (Section 8 sends that electricity demand into case L and brings the price back.)

**The way in (N0-N2): the Economie_routes tool** (https://www.robingirard.eu/IndustryDecarbonisation.html). It costs
one plant per route and gives the *switch price*: the CO₂ price at which the route matches the fossil reference.
Play with it first. This case then asks why the *fleet* does not switch at the same price.

**Scope, said once.** Industry is a *price taker*: its electricity demand does not change the price it pays (that is
case L's job). One year = one "hour": no hourly profile; the only flexibility is three tariffs (baseload, cheapest
50 % and 25 % of the hours) for electrolysis and electrified steam reforming. France alone: no product trade, no
hydrogen imports, no carbon border adjustment. Aviation fuels (ReFuelEU) removed, except in a variant. Parts of the
pommes-industry dataset are unsourced (listed in its `data/SOURCES.md`). **A textbook case, not a forecast** — and a
starting point: the groups build the rest during the week.

**Plan.** (1) the data and the prices; (2) one solve live, two CO₂ prices stacked; (3) what switches, under four
price sets; (4) emissions and abatement cost; (5) what industry asks of the power system; (6) lock-in; (7) plant
versus fleet: Economie_routes against the model; (8) the H ↔ L loop, a first round trip; (9) what the dataset gets
wrong, and leads.

The heavy computations are done by `grid.py` (12 solves, 83 variants, ≈ 5 min on 4 cores) and stored in
`results.json`; this notebook re-solves one point live (≈ 15 s) and reads the rest."""),
C("""import json, logging, os, sys
from pathlib import Path
os.environ["TQDM_DISABLE"] = "1"         # linopy's progress bars
logging.disable(logging.WARNING)
import numpy as np, pandas as pd, matplotlib.pyplot as plt
HERE = Path.cwd() if (Path.cwd() / "model.py").exists() else Path.cwd() / "H_industrie_co2"
sys.path.insert(0, str(HERE))
import model as M
from pommes_cases.results import read_results
pd.set_option("display.precision", 1)
plt.rcParams.update({"axes.spines.top": False, "axes.spines.right": False, "figure.dpi": 110})
SETS = list(M.JEUX)
NAMES = {"tyndp2024": "TYNDP 2024", "tyndp2026": "TYNDP 2026 NT+", "etage1_tyndp2026": "POMMES on TYNDP 2026",
         "fos_sur_mer": "fos-sur-mer"}
COL = {"fossile": "#8a8984", "captage": "#eda100", "biomasse": "#7b5bc4", "hydrogène": "#2a78d6",
       "électrique": "#1baa7a", "recyclage": "#c2557a"}
RES = read_results(HERE / "results.json")
V = {v["etiquette"]: v for v in RES["tables"]["variantes"]}
YEARS = RES["meta"]["annees"]
print(f"{RES['meta']['n_resolutions']} solves, {len(V)} variants, commit {RES['meta']['commit']}, {RES['meta']['date']}")"""),
M("""## 1. The data and the prices

The model is not built in `pommes_craft`: it is a **pommes input dataset** (`config.yaml` + CSV files), the way
large pommes studies are written. `data/industrie/` holds the France extract of pommes-industry, with the SHA-256 of
every file and the source commit. One change of value only: the hydrogen import caps of the original dataset come
from an unpublished study campaign, so the case sets them to zero."""),
C("""pkg = json.loads((M.DONNEES / "datapackage.json").read_text())
print(pkg["source"]["commit"][:10], pkg["licence"])
pd.DataFrame(pkg["resources"])[["path", "rows"]].T"""),
M("""Electricity is bought under **three annual tariffs**, computed from the hourly prices of each published set (central
series, all its weather years): the mean of the 8 760 hours, of the cheapest 50 % and of the cheapest 25 %, plus a
6 €/MWh grid tariff (TURPE 7 HTB). Gas comes from the scenario behind those prices. From 2025 to 2029 the case
interpolates between the extract's 2024 value and the set's 2030 value; after the set's last year, the value is held."""),
C("""tar = pd.concat({NAMES[j]: M.tarifs_jeu(j)[list(M.TARIFS)] for j in SETS}, names=["set", "year"])
tar.columns = ["baseload", "cheapest 50 %", "cheapest 25 %"]
tar.round(1)"""),
M("""## 2. One solve, live: two CO₂ prices stacked

Each variant is a **zone**: a copy of France with its own prices. pommes accepts a CO₂ price per zone, and without
links the zones are independent, so several variants solve in one LP. Here: TYNDP 2026 NT+, CO₂ at 0 and 150 €/t
from 2026."""),
C("""live, t = M.resoudre([M.Variante("co2_0", co2=0), M.Variante("co2_150", co2=150)])
print({k: t[k] for k in ("variables", "construction_s", "resolution_s")})
s = live["series"]
em = s[s.grandeur == "emissions_t"].pivot(index="annee", columns="zone", values="valeur") / 1e6
em.columns = ["CO₂ 0", "CO₂ 150"]
em.loc[[2025, 2030, 2035, 2040, 2050]].round(1)"""),
C("""r = live["routes"]
steel = r[(r.produit == "steel_primary") & r.annee.isin([2030, 2040])]
steel.assign(route=steel.techno + ":" + steel["mode"], Mt=steel.valeur / 1e6).pivot_table(
    index=["route", "famille"], columns=["zone", "annee"], values="Mt", aggfunc="sum").fillna(0).round(2)"""),
M("""## 3. What switches, under four price sets

The grid sweeps a CO₂ price constant from 2026 to 2050 (0 to 300 €/t, plus the scenario's own CO₂) under the four
price sets. The figure shows, for 2040, the output of each product by process family."""),
C("""def sweep(jeu):
    b = [v for v in V.values() if v["famille"] == "balayage" and v["jeu"] == jeu and v["co2_num"] is not None]
    return sorted(b, key=lambda v: v["co2_num"])

def families(v, produit, year):
    i, out = YEARS.index(year), {}
    for k, x in v["routes"].get(produit, {}).items():
        out[x["f"]] = out.get(x["f"], 0) + x["v"][i] / 1e6
    return out

prods = ["steel_primary", "clinker", "hydrogen", "methanol"]
fig, axs = plt.subplots(1, 4, figsize=(13, 3.2))
for ax, p in zip(axs, prods):
    b = sweep("tyndp2026")
    df = pd.DataFrame([families(v, p, 2040) for v in b], index=[v["co2_num"] for v in b]).fillna(0)
    df = df[[f for f in COL if f in df]]
    df.plot.bar(stacked=True, ax=ax, color=[COL[f] for f in df], width=0.85, legend=(p == "methanol"))
    ax.set_title(M.PRODUITS[p][1]); ax.set_xlabel("CO₂ (€/t)"); ax.set_ylabel("Mt/yr")
    ax.set_xticks(range(0, len(df), 2)); ax.set_xticklabels(df.index[::2].astype(int), rotation=0)
axs[-1].legend(frameon=False, fontsize=7, bbox_to_anchor=(1, 1))
plt.suptitle("TYNDP 2026 NT+, 2040"); plt.tight_layout()"""),
C("""def first_price(jeu, produit, year, share=0.5):
    for v in sweep(jeu):
        f = families(v, produit, year)
        tot = sum(f.values())
        if tot > 0 and 1 - f.get("fossile", 0) / tot >= share:
            return v["co2_num"]
    return None

pd.DataFrame({(NAMES[j], y): {M.PRODUITS[p][1]: first_price(j, p, y) for p in prods}
              for j in SETS for y in (2030, 2040)}).T"""),
M("""**Reading.** The table gives the first swept CO₂ price at which more than half of the product is made outside the
fossil family. Steel moves first to capture on the blast furnace, then to hydrogen direct reduction; clinker moves to
oxyfuel with capture. Most switches happen **between 50 and 150 €/t**, earlier in 2040 than in 2030 (cheaper
electricity in the cheapest hours, plants at the end of their life, and a yearly cap on new kilns with capture that
keeps clinker fossil until after 2030 even at 300 €/t). Methanol stays « fossil » here: its electrified steam reformer
(eSMR) still burns natural gas as feedstock. The price set matters most for hydrogen.

## 4. Emissions and abatement cost"""),
C("""fig, ax = plt.subplots(figsize=(6.5, 3.4))
for j in SETS:
    b = sweep(j)
    ax.plot([v["co2_num"] for v in b], [v["series"]["emissions_t"][YEARS.index(2040)] / 1e6 for v in b], "o-",
            label=NAMES[j], ms=3)
ax.set_xlabel("CO₂ price (€/t, constant from 2026)"); ax.set_ylabel("MtCO₂ in 2040"); ax.legend(frameon=False)
i0 = YEARS.index(2026)
def cum(v, k): return sum(v["series"].get(k, [0] * len(YEARS))[i0:])
rows = []
for j in SETS:
    b = sweep(j); z = b[0]
    for v in b[1:]:
        dE = cum(z, "emissions_t") - cum(v, "emissions_t")
        dC = (cum(v, "totex_eur") - cum(v, "cout_co2_eur")) - (cum(z, "totex_eur") - cum(z, "cout_co2_eur"))
        rows.append({"set": NAMES[j], "CO₂": v["co2_num"], "avoided 2026-2050 (Mt)": dE / 1e6,
                     "average cost (€/t)": dC / dE if dE > 1e3 else np.nan})
pd.DataFrame(rows).pivot(index="CO₂", columns="set", values="average cost (€/t)").round(0)"""),
M("""Even at **0 €/t**, emissions fall by about a quarter by 2050: the demand written in the dataset falls (less clinker
per tonne of cement, more scrap steel) and cheap off-peak electricity makes electrolysis competitive. The average cost
of abatement (extra cost *excluding* the carbon tax, divided by the tonnes avoided) stays well below the CO₂ price
that triggers it: the last tonnes are the dear ones.

## 5. What industry asks of the power system"""),
C("""def demand(v, prefix):
    return pd.DataFrame({M.SECTEURS[s][1]: v["series"].get(prefix + s, [0] * len(YEARS)) for s in M.SECTEURS},
                        index=YEARS) / 1e6
fig, axs = plt.subplots(1, 3, figsize=(13, 3.2), sharey=True)
for ax, c in zip(axs, (0, 100, 200)):
    d = demand(V[f"tyndp2026|co2_{c}"], "elec_")
    d = d.loc[:, d.sum() > 0.05]
    d.plot.area(ax=ax, lw=0, legend=(c == 200)); ax.set_title(f"CO₂ {c} €/t"); ax.set_ylabel("TWh/yr")
axs[-1].legend(frameon=False, fontsize=7, bbox_to_anchor=(1, 1)); plt.tight_layout()
pd.DataFrame({f"{c} €/t": demand(V[f"tyndp2026|co2_{c}"], "elec_").sum(axis=1).loc[[2030, 2040, 2050]] for c in (0, 100, 200, 300)}).round(0)"""),
C("""print("with aviation (ReFuelEU kerosenes), TWh/yr:")
pd.DataFrame({f"{c} €/t": demand(V[f"tyndp2026|aviation_co2_{c}"], "elec_").sum(axis=1).loc[[2030, 2040, 2050]]
              for c in (0, 100, 200, 300)}).round(0)"""),
M("""These TWh are what case L puts into the French power system: in this case they are bought at a price that does
not move. The H ↔ L loop (a mini-project lead) closes it.

## 6. Lock-in: a plant built for too low a price

CO₂ is at the announced price from 2026 to 2034, then jumps to 200 €/t in 2035. *Planned*: industry knows it from the
start. *Surprise*: the investments of 2015-2034 are those of the sweep at the announced price (imposed through the
investment bounds of `combined.csv` and `conversion_investment.csv`, see `model.investissements`), then the fleet
adapts."""),
C("""i0 = YEARS.index(2026)
rows = []
for jeu in ("tyndp2026", "tyndp2024"):
    for a in (0, 50, 100):
        s, p = V[f"{jeu}|surprise_{a}"], V[f"{jeu}|prevu_{a}"]
        c = lambda v, k: sum(v["series"][k][i0:])
        rows.append({"set": NAMES[jeu], "announced": a,
                     "extra CO₂ 2026-2050 (Mt)": (c(s, "emissions_t") - c(p, "emissions_t")) / 1e6,
                     "extra cost 2026-2050 (bn€)": (c(s, "totex_eur") - c(p, "totex_eur")) / 1e9})
pd.DataFrame(rows).round(1)"""),
C("""fig, ax = plt.subplots(figsize=(6.5, 3.2))
for k, st in (("prevu", "-"), ("surprise", "--")):
    ax.plot(YEARS, np.array(V[f"tyndp2026|{k}_50"]["series"]["emissions_t"]) / 1e6, st, label=k)
ax.plot(YEARS, np.array(V["tyndp2026|co2_200"]["series"]["emissions_t"]) / 1e6, ":", label="200 €/t from 2026")
ax.axvline(2035, color="grey", lw=0.8); ax.set_ylabel("MtCO₂"); ax.legend(frameon=False)
ax.set_title("TYNDP 2026 NT+, 50 €/t announced, 200 €/t from 2035")"""),
M("""Where does the lock come from in this model? Steel switches at once in 2035 in both runs: nothing caps the
construction of direct reduction shafts in the dataset, and an idle blast furnace only costs its annuity. The extra
emissions come from **build-rate caps** (at most 3.2 Mt/yr of new clinker kilns with capture each year: the planned
run starts building them before 2035, the surprise run only after, and the old kilns emit meanwhile). The extra cost
is almost all **carbon tax** paid on those tonnes: excluding the tax, the surprise costs the fleet less than 1 bn€ more
over 2026-2050. With 100 €/t announced, the fleet had already moved and much less is locked in. A model without build-rate caps understates lock-in; a model that cannot
retire a plant early overstates it.

## 7. Plant versus fleet: Economie_routes against the model

`economie_routes.py` re-runs the Economie_routes engine with the case's electricity and gas prices (the rest at the
tool's defaults: 8 % WACC, 20 €/t CO₂ transport and storage)."""),
C("""ER = json.loads((HERE / "economie_routes.json").read_text())["routes"]
er = pd.DataFrame(ER)
er = er[(er.jeu == "tyndp2026")].pivot_table(index=["produit", "route"], columns=["annee", "tarif"], values="bascule")
def fleet(jeu, year, technos, share):
    i = YEARS.index(year)
    for v in sweep(jeu):
        rt = v["routes"]
        prod = {p: sum(x["v"][i] for x in r.values()) for p, r in rt.items()}
        for p, r in rt.items():
            got = sum(x["v"][i] for k, x in r.items() if k in technos or k.split(":")[0] in technos)
            if prod[p] > 0 and got / prod[p] >= share:
                return v["co2_num"]
    return None
for x in ER:
    if x["jeu"] == "tyndp2026" and x["tarif"] == "electricity":
        er.loc[(x["produit"], x["route"]), (x["annee"], "fleet 50 %")] = fleet("tyndp2026", x["annee"], x["technos"], 0.5)
er.sort_index(axis=1).round(0)"""),
M("""For hydrogen direct reduction of iron the tool says 205 €/t in 2030 at the continuous tariff and 141 at the tariff of
the cheapest 50 % of hours (210 and 112 in 2040); the fleet makes half of its primary steel that way from 125 €/t in
2030 and 75 €/t in 2040 (the switch lies between two grid points, 25 €/t apart). Both count the same 51 kg of hydrogen
per tonne of steel: the tool (v2.1) takes its data from pommes-industry. Gaps to explain (a good first exercise):
(1) the **tariff**: the tool puts one price on the whole plant, the model keeps the cheapest 50 % and 25 % of hours for
electrolysis; (2) above all the **hydrogen**: the tool makes it by electrolysis, the model draws it in 2030 at 88 %
from biomass gasification with capture (12 % from naphtha cracking, no electrolysis at 125 €/t), still 60-70 % in
2040: a hydrogen at 0.71 t of CO₂ per tonne that co-produces methane (`conversion_factor.csv`,
`conversion_operation.csv`) — check it in the `hydrogen` routes of `results.json`; (3) the **frame**: the tool costs one new plant over its whole life, the model the whole fleet with
perfect foresight, a CO₂ price known from 2026 to 2050 and annuities counted only up to 2050.

## 8. The H ↔ L loop: a first round trip

**The limit this section attacks**: the electricity prices of this case are model outputs and do not move with the
swept CO₂ price. The loop closes that: the industry electricity demand read above (`elec_<sector>` series, 2035) goes
into case L's France of 2035 — in average GW (TWh ÷ 8.76), flat or flexible — which redoes the supply-demand balance.
On L's hourly price curve, the equivalents of this case's three tariffs are computed (mean of all hours, of the
cheapest 50 % and 25 %, as `tarifs_jeu` does), and each tariff here receives the shift the added demand causes on its
own equivalent (`delta_elec` as a dict, one offset per tariff; the grid fee stays; zero at zero CO₂ by construction);
the process choice is redone. `boucle_HL/boucle.py` runs it (three iterations, CO₂ 0/100/200 €/t); conventions (what
is *not* counted twice: the TYNDP native demand and its 8 GW of electrolysers are already in L's base, only the
increment beyond H's zero-CO₂ demand is added, only the price shift comes back) are in `boucle_HL/hypotheses.yaml`."""),
C("""B = read_results(HERE.parent / "boucle_HL" / "results.json")
A = pd.DataFrame(B["tables"]["aller"])
R = pd.DataFrame(B["tables"]["retour"])
CV = pd.DataFrame(B["tables"]["convergence"])
R["steel_families"] = R.familles_steel.map(lambda d: ", ".join(f"{k} {v:.0%}" for k, v in sorted(d.items())))
print("Outward H → L (average of the three weather years):")
print(A.round(2).to_string(index=False))
print("\\nReturn L → H (iteration 0 = this case's grid, no return):")
print(R.drop(columns=["familles_steel", "familles_clinker"]).round(2).to_string(index=False))
print("\\nConvergence (what still moves from one iteration to the next):")
print(CV.round(2).to_string(index=False))"""),
M("""Read off the three tables: does the round trip move the processes, the electricity demand and the emissions, and
does the next iteration move anything more? (The answer at the time of writing is in `boucle_HL/README.md` and on the
page; groups extend: a return on the flat block's price curve, other price sets, a realistic mix of electrolysis,
boilers and rigid processes, the "level" convention — H's tariffs = L's equivalents + grid fee.)

## 9. What the dataset gets wrong, and leads

Reading a model's data critically is part of the job. Visible in the results:

* **Municipal waste has no cap** (`conversion_operation.csv`, `municipal_wastes`: ≈ 1.8 €/t, a *negative* emission
  factor): clinker kiln heat comes from waste at any CO₂ price.
* **Methanol and olefins**: olefins move to methanol-to-olefins on natural gas even at 0 €/t once the naphtha
  crackers retire, which multiplies methanol output; to check against IND-OPT.
* **Hydrogen from biomass gasification with capture** is the cheapest low-carbon hydrogen at moderate CO₂ prices; it
  hangs on the biomass resource (ENSPRESO) and on a capture cost.
* **51 or 80 kg of H₂ per tonne of steel**: pommes-industry and the Economie_routes tool count 51 (reduction only,
  electric heating, Vogl et al. 2018), case K counts 80 (the reducing gas reheated with hydrogen).
* The **end effect** of 2050 (annuities paid only up to 2050) and the **CO₂ cost floored at zero** per zone and year.

Leads (also on the page): the H ↔ L loop; the electricity price that tips steel from capture to hydrogen; capture
versus hydrogen with a bracketed transport-storage cost; a rising CO₂ price, a horizon beyond 2050, a positive
discount rate; a hydrogen import corridor, the carbon border adjustment."""),
]
nb = nbf.v4.new_notebook(cells=cells, metadata={"kernelspec": {"name": "python3", "display_name": "Python 3"},
                                                 "nbsphinx": {"execute": "never"}})
nbf.write(nb, Path(__file__).resolve().parent / "notebook.ipynb")
print("notebook.ipynb écrit (à exécuter)")
