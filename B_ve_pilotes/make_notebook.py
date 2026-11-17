"""Écrit ``notebook.ipynb`` (sans l'exécuter) : le récit du cas B, en anglais.

    python B_ve_pilotes/make_notebook.py
    jupyter nbconvert --to notebook --execute --inplace B_ve_pilotes/notebook.ipynb
"""

from pathlib import Path

import nbformat as nbf

M, C = nbf.v4.new_markdown_cell, nbf.v4.new_code_cell
cells = [
M("""# Case B — Smart-charged EVs: what becomes of the low-price hours?

An electric car can charge when electricity is cheap. **What does smart charging earn, per car and per year? And when
millions of cars aim at the same hours, do those hours stay cheap?**

**How.** A fleet of electric cars described with the TYNDP 2026 data (driving and connection profiles, chargers,
energy per car), with two charging modes and the *same energy*:

* **natural** charging: the TYNDP 2026 non-flexible charging profile (it peaks at 1 pm and puts 42 % of its energy between 10 am and 4 pm: tariff off-peak hours rather than “everyone plugs in when getting home”);
* **smart** charging (V1G): charging is placed in the cheapest hours, as long as the car is plugged in and its battery
  (here 16 kWh of it, ≈ two days of driving) covers the trips. No car feeds back to the grid.

Three steps: (1) one car facing the hourly prices of the published sets — it does not move the price; (2) 0 to 33
million cars inside the dispatch of France in 2035 — the fleet sets the price; (3) the same in RTE's N03 mix in 2050,
correctly copied this time.

**Scope, said once.** Energy cost only: no network tariff, no distribution-grid constraint, no battery wear. Perfect
foresight over the year. **A textbook case, not a forecast.**

The full grid (28 solves, ≈ 8 min) is in `grid.py` → `results.json`; this notebook solves a few points live and reads
the rest. Everything runs offline from a clone of the repository."""),
C("""import logging, sys
from pathlib import Path
logging.disable(logging.WARNING)          # pommes reports every parameter left at its default value
import numpy as np, pandas as pd, matplotlib.pyplot as plt
HERE = Path.cwd() if (Path.cwd() / "model.py").exists() else Path.cwd() / "B_ve_pilotes"
sys.path.insert(0, str(HERE))
import model as M, figures as F
from pommes_cases import systeme_fr as S
from pommes_cases.results import read_results
pd.set_option("display.precision", 1)
plt.rcParams.update({"axes.spines.top": False, "axes.spines.right": False, "figure.dpi": 110})
RES = read_results(HERE / "results.json")"""),
M("""## 1. The fleet

`pommes_cases.systeme_fr.Flotte` reads the TYNDP 2026 data for France: 16.6 million cars in 2035, 2,911 kWh a year each
at the plug, 7.4 kW at home (70 % of cars) or 16 kW in the street (30 %, one charger for two cars), 94 % charging
efficiency. In pommes, a smart fleet is three components on an extra resource, the energy in the cars' batteries:

* a `ConversionTechnology` *charging* (electricity → EV energy), whose hourly availability is the share of cars
  plugged in;
* a `StorageTechnology` *battery* (16 kWh per car that smart charging may shift);
* a `Demand` *driving* on the EV energy.

Natural charging is simply a fixed electricity demand with the TYNDP profile."""),
C("""fl = M.flotte(2035, 16.6e6, True)
print(fl)
pr = S.profils_flotte(2035)
h = np.arange(24 * 7)
fig, ax = plt.subplots(figsize=(8, 3))
ax.plot(h / 24, pr["branche"][h], label="share of cars plugged in")
ax.plot(h / 24, pr["naturelle"][h] / pr["naturelle"].max(), label="natural charging (normalised)")
ax.plot(h / 24, pr["conduite"][h] / pr["conduite"].max(), label="driving (normalised)")
ax.set(xlabel="days (Friday to Thursday)", title="One week of the fleet's profiles")
ax.legend(frameon=False, fontsize=8);"""),
M("""## 2. One car facing the published prices

The car is a *price taker*: whatever it does, the price does not move. Smart charging is a small linear programme
(`model.preneur_de_prix`); natural charging is just the price times the profile."""),
C("""s = {"TYNDP 2026 NT+, 2030": M.serie("tyndp2026", "NT+", 2030, None),
     "POMMES on TYNDP 2026, 2030": M.serie("etage1_tyndp2026", "nuage_gtyndp-d1000", 2030, None)}
df, t = M.preneur_de_prix(s, 2030)
print(f"{t['variables']} variables, {t['resolution_s']:.1f} s")
df[["serie", "prix_moyen", "cout_naturelle", "cout_pilotee", "gain", "prix_paye_naturelle", "prix_paye_pilotee"]]"""),
M("""Over all the 2030 and 2040 series of the four published sets (293 series, `results.json`):"""),
C("""fig = F.figure_gain(RES, "en")
P = pd.DataFrame(RES["tables"]["prix"])
P.groupby(["annee", "jeu"]).gain.describe()[["min", "50%", "max"]]"""),
M("""Smart charging saves a car **tens of euros a year** — about 40 % of its charging bill at wholesale price. The gain
depends on the *shape* of prices (how deep and how frequent the cheap hours are) more than on their level: the
fos-sur-mer set, with many hours at the floor, gives the largest gains."""),
M("""## 3. Millions of cars in the 2035 system

Now the fleet is inside the French system of 2035 (`pommes_cases.systeme_fr`): TYNDP 2026 fleet (63 GW of nuclear,
72 GW of solar, 48 GW of wind…), its three published weather years, electrolysers that consume when power is cheap, and
the neighbours at their hourly TYNDP price with a small slope (calibrated: the model's French price follows the TYNDP
one with an hourly correlation of 0.95). The model *computes* the French price.

Live: TYNDP's 16.6 million cars, natural then smart (≈ 20 s)."""),
C("""live = pd.concat([M.france(16.6, p)[0] for p in (False, True)])
live[["ws", "pilotee", "cout_systeme_meur", "prix_moyen", "heures_prix_bas", "prix_paye_ve", "recharge_pointe_gw",
      "export_twh", "electrolyse_twh"]]"""),
C("""fig = F.figure_heures(RES, "en")
Fr = pd.DataFrame(RES["tables"]["france"])
Fr[Fr.pente == RES["meta"]["pente"]].groupby(["millions", "pilotee"])[
    ["heures_prix_bas", "prix_paye_ve", "recharge_pointe_gw", "gain_vehicule"]].mean()"""),
M("""**The cheap hours melt away; the value of smart charging much less so.** Without EVs, France has about 600 hours
below 10 €/MWh in 2035. Smart cars fill them: about 300 remain with 16.6 million smart cars, 70 to 140 with 33 million.
Yet the gain per car only drops from ≈ 50 to ≈ 45 € a year: the cars take the place of exports and of electrolysers,
which also wanted those hours, and the neighbours' price still sets the French price most of the time.

How deep the neighbours are matters. With exchanges four times shallower (1 €/MWh per GW instead of 0.25), the fleet
moves the French price more:"""),
C("""Fr.groupby(["pente", "millions", "pilotee"])[["heures_prix_bas", "prix_paye_ve", "gain_vehicule"]].mean().unstack("pente")"""),
M("""**The smart fleet creates its own peak** — not a scarcity peak, a *charging* peak: all the plugged-in cars charge at
once in the cheapest hours (≈ 50 GW for 16.6 million cars, against 25 GW with natural charging). The power system is happy
with it; the distribution grid would not be — a mini-project.

## 4. RTE's N03 mix, corrected

The 2025 notebook called “N03” a mix with **39 GW of nuclear and 88 GW of onshore wind**. RTE's report (*Futurs
énergétiques 2050*, February 2022, ch. 5, p. 204) gives N03 **51 GW of nuclear** (24 existing + 27 new) and **43 GW
onshore + 22 GW offshore**; 88 GW is N2's *total* wind (52 + 36). The corrected capacities are in `hypotheses.yaml`
(`n03_*`) and `model.capacites_n03`."""),
C("""pd.Series(M.capacites_n03()).div(1000).round(1).rename("GW (GWh for energy)")"""),
M("""N03 needs a 2050 demand and weather. Here: RTE's 645 TWh (35.9 million EVs, 50 TWh of electrolysis as a band), with
the shape of the TYNDP 2040 demand and the TYNDP 2040 weather years, so that wind, sun, temperature and demand stay
consistent; neighbours at their TYNDP 2040 price, 39 GW of exchange capacity."""),
C("""N3 = pd.DataFrame(RES["tables"]["n03"])
N3[["ws", "pilotee", "gain_vehicule", "prix_moyen", "heures_prix_bas", "prix_paye_ve", "recharge_pointe_gw",
    "defaillance_gwh", "import_twh", "nucleaire_twh"]]"""),
M("""Smart charging is worth more in N03 (more variable renewables, fewer flexible plants) — but take this as an order of
magnitude: this N03 imports well over 100 TWh a year, because its nuclear availability (the TYNDP 2040 production
envelope) and its 2050 demand are not calibrated on RTE's. Calibrating them is a mini-project.

## 5. Going further (mini-projects)

* **Vehicle-to-grid**: add a discharge (EV energy → electricity) and count the cycles.
* **Off-peak tariff vs dynamic price**: charge on a fixed 22:00-06:00 window and compare.
* **The battery window**: 8 kWh (one day), 55 kWh (TYNDP's whole flexible battery): `hypotheses.yaml`, `fenetre`.
* **Distribution grid**: what does a 50 GW charging peak mean for local transformers?
* **N03 versus M23**: calibrate the 2050 nuclear availability and demand, then compare the value of smart charging."""),
]

nb = nbf.v4.new_notebook(cells=cells, metadata={"kernelspec": {"name": "python3", "display_name": "Python 3"},
                                                "language_info": {"name": "python"}})
nbf.write(nb, Path(__file__).resolve().parent / "notebook.ipynb")
print("notebook.ipynb écrit")
