"""Écrit ``notebook.ipynb`` (sans l'exécuter) : le récit du cas K, en anglais.

    python K_acierie_dri/make_notebook.py
    jupyter nbconvert --to notebook --execute --inplace K_acierie_dri/notebook.ipynb
"""

from pathlib import Path

import nbformat as nbf

M, C = nbf.v4.new_markdown_cell, nbf.v4.new_code_cell
cells = [
M("""# Case K — A DRI steelworks choosing its gas hour by hour: what is its flexibility worth, what does a ramp take away?

A direct-reduction + electric-arc-furnace steelworks (DRI-EAF) produces **2 Mt of steel a year, flat** (an order of
magnitude of the public projects: thyssenkrupp's 2.5 Mt/yr direct reduction plant in Duisburg, ArcelorMittal's 2 Mt/yr
electric furnace in Dunkirk; no real site). Its reduction shaft has three modes, per tonne of steel:

| mode | hydrogen | gas | electricity | CO₂ emitted | CO₂ captured |
|---|---|---|---|---|---|
| `four_h2` (hydrogen) | 80 kg = 2.67 MWh | — | 1.231 MWh | 0 | — |
| `four_gaz` (natural gas) | — | 2.975 MWh | 1.231 MWh | 0.60 t | — |
| `four_captage` (gas + capture) | — | 3.003 MWh | 1.271 MWh | 0.25 t | 0.40 t |

Values taken over (status *repris*) from Benavides et al. 2024 (hydrogen when it also heats the reducing gas),
Zang et al. 2023 (same electricity for both routes) and Duarte et al. 2010 (ENERGIRON with capture, a vendor
document). The hydrogen comes from an **on-site electrolyser** (fixed size, or sized by `pommes`) and, optionally, a
**buffer tank**.

**The question.** If the shaft switches its mix with the electricity price, how much does it save per tonne? And
what is left if it may only switch over in **six hours, a day or a week**? The ramp is **a choice of the case**:
no published source gives how fast a shaft can change its reducing gas, so we sweep it.

**Scope, said once.** Electricity at the wholesale hourly price of a published price set, *without* grid tariff,
taxes or subsidy; gas from the scenario behind those prices; CO₂ from that scenario, or 0, or 150 €/t. Capture has no
investment cost (none is published): the capture mode is favoured by construction. No stock of direct reduced iron,
no scrap. Perfect foresight over one year. **A textbook case, not a forecast** — and a starting point: the groups
build the rest during the week.

**Plan.** (1) the switch price; (2) one site in `pommes_craft`, with the ramp added before the solve; (3) the value of
flexibility under every price set; (4) the tank; (5) the hours when the plant follows the price; (6) letting pommes
size the electrolyser; (7) leads.

The heavy computations are done by `grid.py` and stored in `results.json`; this notebook re-solves one point live
(≈ 15 s) and reads the rest. Everything runs offline from a clone of the repository."""),
C("""import logging, sys
from pathlib import Path
logging.disable(logging.WARNING)          # pommes reports every parameter left at its default value
import numpy as np, pandas as pd, matplotlib.pyplot as plt
HERE = Path.cwd() if (Path.cwd() / "model.py").exists() else Path.cwd() / "K_acierie_dri"
sys.path.insert(0, str(HERE))
import model as M
from pommes_cases.combustibles import gaz_et_co2
from pommes_cases.results import read_results
pd.set_option("display.precision", 2)
pd.set_option("display.float_format", lambda x: f"{x:.2f}")
plt.rcParams.update({"axes.spines.top": False, "axes.spines.right": False, "figure.dpi": 110})
SETS = ["tyndp2024", "tyndp2026", "etage1_tyndp2026", "fos_sur_mer"]
NAMES = {"tyndp2024": "TYNDP 2024", "tyndp2026": "TYNDP 2026 NT+", "etage1_tyndp2026": "POMMES on TYNDP 2026",
         "fos_sur_mer": "fos-sur-mer"}
RAMP = {"fige": "frozen", "168": "1 week", "24": "1 day", "6": "6 h", "libre": "free"}
RES = pd.DataFrame(read_results(HERE / "results.json")["tables"]["sites"])"""),
M("""## 1. The switch price

Once the electrolyser exists, its only running cost is electricity: a tonne made with hydrogen costs
`2.667 × 1.73 = 4.6 MWh` of electricity for electrolysis (in 2030), against 2.975 MWh of gas plus 0.60 t of CO₂ for the
gas mode, or 3.003 MWh of gas, 0.25 t of CO₂ and 0.40 t of CO₂ to transport and store for the capture mode.
`M.seuil_hydrogene` gives the electricity price below which hydrogen beats the best gas mode. The furnace's own
electricity (1.23 MWh/t) is the same in every mode, but 0.04 MWh/t."""),
C("""rows = {}
for y in (2030, 2040):
    for j in SETS:
        s = M.central(j, y)
        p = s.prix()
        gas, co2 = gaz_et_co2(M.H, s.jeu, s.scenario, y)
        for c in (co2, 0, 150):
            k = M.seuil_hydrogene(gas, c, y)
            best = min(("gas", "capture"), key=lambda m: M.couts_modes(gas, c, p.mean(), y)["four_gaz" if m == "gas" else "four_captage"])
            rows[(y, NAMES[j], c)] = {"mean price": p.mean(), "gas": gas, "switch price": k,
                                      "hours below": int((p < k).sum()), "best gas mode": best}
pd.DataFrame(rows).T.rename_axis(["year", "price set", "CO₂ (€/t)"])"""),
M("""Two things to read. **Capture beats plain gas as soon as CO₂ costs more than ≈ 30 €/t** (it has no investment cost
here). And the switch price is low in 2030 (≈ 20-30 €/MWh): the shaft only runs on hydrogen in the cheapest hours,
which is exactly where its flexibility comes from.

## 2. One site in `pommes_craft`, and a ramp `pommes` cannot write

Each mode is a `ConversionTechnology` producing *steel*; the steel demand is flat, so the three modes share it hour
by hour. `pommes` has ramps for a technology, not for a **mix**: `M.crochet_rampe` adds, before the solve,
`|P_m(t) − P_m(t−1)| ≤ r × D` for each mode `m` (D: hourly output; the year loops). `r = 0` freezes the mix for the
whole year: this is the reference of the value of flexibility. One solve holds several independent sites
(`pommes_cases.blocks.site_model`): here the frozen, one-day and free shafts under the central TYNDP 2026 NT+ 2030
series, plus the one-day shaft with a tank."""),
C("""serie = M.central("tyndp2026", 2030)
sites = M.sites_rampes(serie, "live|", ("fige", 24, "libre")) + M.sites_rampes(serie, "live|", (24,), reservoir=(True,))
live, t = M.resoudre(sites)
live["value_of_flexibility"] = M.valeur_flexibilite(live)
print(f"{t['variables']:,} variables, solved in {t['resolution_s']:.0f} s")
live[["config", "cout_t", "value_of_flexibility", "part_h2", "part_captage", "part_gaz", "reservoir_h",
      "facteur_charge", "prix_paye_h2", "bascules", "emissions_t"]]"""),
C("""print("the hook, as written in model.py:")
import inspect; print(inspect.getsource(M.crochet_rampe))"""),
M("""The total cost (≈ 300 €/t) holds a large constant: the annuity of a fixed electrolyser sized for 100 % hydrogen
(≈ 609 MW of hydrogen, ≈ 1 GW electric), which runs only a fifth of the time. The **value of flexibility** is the
difference with the frozen shaft, at the same electrolyser: the constant cancels out.

## 3. The value of flexibility under every price set

From `results.json`: central series of each set, fixed electrolyser, the scenario's CO₂, no tank."""),
C("""fixed = RES[(RES.famille == "rampe") & ~RES.reservoir.astype(bool)]
tab = fixed.pivot_table(index=["annee", "jeu"], columns="rampe", values="valeur_flex")[["fige", "168", "24", "6", "libre"]]
tab = tab.rename(columns=RAMP).rename(index=NAMES, level=1)
tab["kept by 1 day"] = tab["1 day"] / tab["free"]
tab["kept by 1 week"] = tab["1 week"] / tab["free"]
tab"""),
C("""fig, axes = plt.subplots(1, 2, figsize=(10, 3.6), sharey=True)
colors = {"168": "#86b6ef", "24": "#3987e5", "6": "#1c5cab", "libre": "#0d366b"}
for ax, y in zip(axes, (2030, 2040)):
    d = fixed[fixed.annee == y]
    for k, r in enumerate(["168", "24", "6", "libre"]):
        v = [d[(d.jeu == j) & (d.rampe == r)].valeur_flex.iloc[0] for j in SETS]
        ax.barh(np.arange(4) + k * 0.2 - 0.3, v, height=0.18, color=colors[r], label=RAMP[r])
    ax.set_yticks(range(4), [NAMES[j] for j in SETS]); ax.set_title(str(y)); ax.set_xlabel("€ saved per tonne of steel")
axes[0].legend(frameon=False, fontsize=8); axes[0].invert_yaxis(); plt.tight_layout()"""),
M("""And the CO₂ price: with 0 €/t the gas mode is cheap and hydrogen only wins in the near-free hours; with 150 €/t
the gas modes get dearer, the switch price rises, and so does the value of switching."""),
C("""co2 = RES[(RES.famille.isin(["rampe", "co2"])) & ~RES.reservoir.astype(bool) & RES.rampe.isin(["24", "libre"])]
co2.pivot_table(index=["annee", "jeu"], columns=["rampe", "co2"], values="valeur_flex").rename(index=NAMES, level=1).round(1)"""),
M("""## 4. When does the tank stand in for the shaft's flexibility?

Same series, each ramp without and with a pressurised tank that pommes sizes (10.7 k€/MWh, TYNDP 2024). The tank
size is given in hours of the all-hydrogen shaft's consumption."""),
C("""f4 = RES[RES.famille == "rampe"]
t4 = pd.DataFrame({
    "value, no tank": f4[~f4.reservoir.astype(bool)].set_index(["annee", "jeu", "rampe"]).valeur_flex,
    "value, with tank": f4[f4.reservoir.astype(bool)].set_index(["annee", "jeu", "rampe"]).valeur_flex,
    "tank (h)": f4[f4.reservoir.astype(bool)].set_index(["annee", "jeu", "rampe"]).reservoir_h})
t4 = t4.rename(index=NAMES, level=1).rename(index=RAMP, level=2)
t4.round(1).unstack("annee").swaplevel(axis=1).sort_index(axis=1)"""),
M("""The tank closes most of the gap of the **slow ramps** (a week to switch): a few hours of hydrogen let the
electrolyser follow the price while the shaft drifts slowly. It does **not** rescue a frozen shaft: holding a constant
hydrogen share all year would mean storing hydrogen for weeks, and a pressurised tank is far too dear for that
(a salt cavern would change this: a mini-project lead).

## 5. The hours when the plant follows the price"""),
C("""row = RES[(RES.famille == "rampe") & (RES.jeu == "tyndp2026") & (RES.annee == 2030) & (RES.config == "fixe|libre|sans")].iloc[0]
row_w = RES[(RES.famille == "rampe") & (RES.jeu == "tyndp2026") & (RES.annee == 2030) & (RES.config == "fixe|168|sans")].iloc[0]
fig, (a1, a2, a3) = plt.subplots(3, 1, figsize=(10, 6.5), sharex=True)
h = np.arange(len(row.fenetre_prix))
a1.step(h, row.fenetre_prix, where="post", color="#1f1e1b", lw=1.2)
a1.axhline(row.seuil_h2, color="#eb6834", ls="--", label=f"switch price {row.seuil_h2:.0f} €/MWh")
a1.set_ylabel("€/MWh"); a1.legend(frameon=False, fontsize=8)
for ax, r, title in ((a2, row, "free shaft"), (a3, row_w, "one-week ramp")):
    ax.fill_between(h, 0, r.fenetre_h2, step="post", color="#2a78d6", label="hydrogen")
    ax.fill_between(h, r.fenetre_h2, np.add(r.fenetre_h2, r.fenetre_captage), step="post", color="#eda100", label="gas + capture")
    ax.set_ylabel(title); ax.set_ylim(0, 1)
a2.legend(frameon=False, fontsize=8, ncol=2); a3.set_xlabel("hour of the 14 days when the price varies most")
plt.tight_layout()"""),
C("""dec = pd.DataFrame({RAMP[r]: RES[(RES.famille == "rampe") & (RES.jeu == "tyndp2026") & (RES.annee == 2030) &
                                  (RES.config == f"fixe|{r}|sans")].iloc[0].h2_par_decile for r in ("168", "24", "libre")},
                   index=[f"D{k}" for k in range(1, 11)])
print("hydrogen share by price decile (D1: cheapest 10 % of hours), TYNDP 2026 NT+ 2030")
dec.T.round(2)"""),
M("""The free shaft is **bang-bang**: all hydrogen below the switch price, none above, no mixed hour. A ramp blurs this
step: with a one-week ramp, the shaft can only follow the slow (weather) swings of the price, not the daily ones.

## 6. What if `pommes` sized the electrolyser?

The case so far *gives* the shaft a large electrolyser. Letting `pommes` choose (TYNDP 2024 investment, 8 %):"""),
C("""opt = RES[(RES.famille == "optimise") & (RES.rampe == "libre")]
opt[["annee", "jeu", "co2", "reservoir", "electrolyseur_mw_e", "reservoir_h", "part_h2", "valeur_flex", "cout_t"]].replace(NAMES)"""),
M("""## 7. What this starting point does not do — mini-project leads

* **Oversize the electrolyser** (`elec_taille_fixe` in `hypotheses.yaml`) or give it a salt cavern: when does the
  tank start to replace the shaft's flexibility?
* **The CO₂ price that tips the plant**: sweep it (0 → 300 €/t) and find where hydrogen, capture and gas trade
  places; add a capture investment (none is published: bracket it).
* **Paid demand response**: the shaft's electricity is ≈ 1 GW that can move; what is it worth on a capacity or
  balancing market?
* **Scrap and the electric furnace**: a scrap-based EAF, or a stock of hot-briquetted iron between the shaft and the
  furnace, adds a second flexibility.
* **The electric reheater** (≈ 55 kg of hydrogen per tonne of DRI + 0.7 MWh, the design of the plants under
  construction) instead of 80 kg/t.
* **Price feedback**: a 1 GW flexible load moves the price it follows — the H ↔ L loop of cases H and L."""),
]
nb = nbf.v4.new_notebook(cells=cells, metadata={"kernelspec": {"name": "python3", "display_name": "Python 3"},
                                                 "nbsphinx": {"execute": "never"}})
nbf.write(nb, Path(__file__).resolve().parent / "notebook.ipynb")
print("notebook.ipynb écrit (à exécuter)")
