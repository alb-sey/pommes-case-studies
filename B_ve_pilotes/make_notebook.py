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
energy per car). **Smart** charging (V1G) places charging in the cheapest hours, as long as the car is plugged in and
its battery (here 16 kWh of it, ≈ two days of driving) covers the trips; no car feeds back to the grid. It is compared
with two unmanaged references of the *same energy*, which do not stand for the same thing:

* **charging on arrival**: the same cars, same trips, same plug-in hours, same chargers; each charges as soon as it is
  plugged in, at full power, until its trips are covered (peak at 5 pm). A feasible solution of the smart fleet: the
  gain against it is what smart charging alone brings. An upper bound of spontaneous charging (not every car plugs in
  every evening);
* **the TYNDP 2026 “Fixed” profile**: the scenario's unmanaged charging (peak at 1 pm, 42 % of its energy between 10 am
  and 4 pm: tariff off-peak hours rather than “everyone plugs in when getting home”). Not the same fleet: it leaves the
  envelope of the smart fleet's plugged-in cars for 43 hours.

Three steps: (1) one car facing the hourly prices of the published sets — it does not move the price; (2) 0 to 33
million cars inside the dispatch of France in 2035 — the fleet sets the price; (3) the same in RTE's N03 mix in 2050,
correctly copied this time.

**Scope, said once.** Energy cost only: no network tariff, no distribution-grid constraint, no battery wear. Perfect
foresight over the year. **A textbook case, not a forecast.**

The full grid (28 solves, ≈ 7 min) is in `grid.py` → `results.json`; this notebook solves a few points live and reads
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
pd.set_option("display.max_columns", 30)
plt.rcParams.update({"axes.spines.top": False, "axes.spines.right": False, "figure.dpi": 110})
RES = read_results(HERE / "results.json")"""),
M("""## 1. The fleet

`pommes_cases.systeme_fr.Flotte` reads the TYNDP 2026 data for France: 16.6 million cars in 2035, 2,911 kWh a year each
at the plug, 7.4 kW at home (70 % of cars) or 16 kW in the street (30 %, one charger for two cars), 94 % charging
efficiency. The TYNDP counts passenger cars only, driving 16,900 km a year at 17.2 kWh/100 km — more than an average
French car (≈ 12,000 km), so the gains are also given per MWh. In pommes, a smart fleet is three components on an extra resource, the energy in the cars' batteries:

* a `ConversionTechnology` *charging* (electricity → EV energy), whose hourly availability is the share of cars
  plugged in;
* a `StorageTechnology` *battery* (16 kWh per car that smart charging may shift);
* a `Demand` *driving* on the EV energy.

The two references are fixed electricity demands (`S.recharge_naturelle`, profile `arrivee` or `tyndp`).
`M.diagnostic_references` says what each is, against the smart fleet's envelope and window."""),
C("""fl = M.flotte(2035, 16.6e6, True)
print(fl)
pr = S.profils_flotte(2035)
h = np.arange(24 * 7)
fig, ax = plt.subplots(figsize=(8, 3))
ax.plot(h / 24, pr["branche"][h], label="share of cars plugged in")
arr = S.recharge_naturelle(M.flotte(2035, 16.6e6, False, "arrivee"), 2035)
ax.plot(h / 24, pr["naturelle"][h] / pr["naturelle"].max(), label="TYNDP Fixed profile (normalised)")
ax.plot(h / 24, arr[h] / arr.max(), label="charging on arrival (normalised)")
ax.plot(h / 24, pr["conduite"][h] / pr["conduite"].max(), label="driving (normalised)")
ax.set(xlabel="days (Monday to Sunday)", title="One week of the fleet's profiles")
ax.legend(frameon=False, fontsize=8);
pd.DataFrame({k: v for k, v in M.diagnostic_references(2035).items() if isinstance(v, dict)})"""),
M("""## 2. One car facing the published prices

The car is a *price taker*: whatever it does, the price does not move. Smart charging is a small linear programme
(`model.preneur_de_prix`); each reference is just the price times its profile."""),
C("""s = {"TYNDP 2026 NT+, 2030": M.serie("tyndp2026", "NT+", 2030, None),
     "POMMES on TYNDP 2026, 2030": M.serie("etage1_tyndp2026", "nuage_gtyndp-d1000", 2030, None)}
df, t = M.preneur_de_prix(s, 2030)
print(f"{t['variables']} variables, {t['resolution_s']:.1f} s")
df[["serie", "prix_moyen", "prix_paye_arrivee", "prix_paye_tyndp", "prix_paye_pilotee", "gain_arrivee", "gain_tyndp"]]"""),
M("""Over all the 2030 and 2040 series of the four published sets (293 series, `results.json`):"""),
C("""fig = F.figure_gain(RES, "en")
P = pd.DataFrame(RES["tables"]["prix"])
P.groupby(["annee", "jeu"])[["gain_tyndp", "gain_arrivee"]].describe().loc[:, (slice(None), ["min", "50%", "max"])]"""),
C("""part = 1 - P.prix_paye_pilotee / P.prix_paye_tyndp
cv = [np.std(M.serie(r.jeu, r.scenario, r.annee, r.meteo)) / r.prix_moyen for r in P.itertuples()]
print(f"gain vs TYNDP profile: correlation {np.corrcoef(P.gain_tyndp, P.prix_moyen)[0, 1]:.2f} with the average price, "
      f"{np.corrcoef(P.gain_tyndp, P.heures_bas)[0, 1]:.2f} with the hours below 10 €/MWh")
print(f"share of the bill saved: median {part.median():.0%}, correlation {np.corrcoef(part, cv)[0, 1]:.2f} with the "
      f"coefficient of variation of the hourly price")"""),
M("""Smart charging saves a car **tens of euros a year** — about a third of its charging bill at wholesale price against
the TYNDP profile, nearly half against charging on arrival. The gain *in euros* follows mostly the **level** of prices
(correlation 0.87 with the average price, almost none with the number of very cheap hours); the **share** of the bill
saved follows their **shape** (their hourly variability). fos-sur-mer gives the largest gains among the central series;
the POMMES set ranges from 11 € (gas at 15 €/MWh) to 171 € (gas at 65 €/MWh): the level again."""),
M("""## 3. Millions of cars in the 2035 system

Now the fleet is inside the French system of 2035 (`pommes_cases.systeme_fr`): TYNDP 2026 fleet (63 GW of nuclear,
72 GW of solar, 48 GW of wind…), its three published weather years, electrolysers that consume when power is cheap, and
the neighbours at their hourly TYNDP price with a small slope (calibrated: the model's French price follows the TYNDP
one with an hourly correlation of 0.95). The model *computes* the French price.

**The system cost is the solver's whole objective**: pommes' annualised cost (`cout_systeme_meur`) plus the premiums of
the exchange steps that the hook adds to the objective (`primes_echange_meur`); `cout_objectif_meur` is their sum, and
the model checks that it gives back the objective value. Two quantities per car: the **value for the system** (system
cost with the reference minus with the smart fleet) and the **bill saving** (price paid × kWh, reference minus smart).
The smart charging peak is not unique (the same cost can be reached charging harder in the same hours): a 1 €/MW term
picks the lowest peak among the least-cost solutions.

Live: TYNDP's 16.6 million cars, the two references (in one solve, six operation years), then smart (≈ 30 s)."""),
C("""live = pd.concat([M.france(16.6, p)[0] for p in (False, True)])
live[["ws", "recharge", "cout_systeme_meur", "primes_echange_meur", "cout_objectif_meur", "prix_moyen", "heures_prix_bas",
      "prix_paye_ve", "recharge_pointe_gw", "defaillance_gwh", "export_twh", "import_twh", "electrolyse_twh"]]"""),
C("""fig = F.figure_heures(RES, "en")
Fr = pd.DataFrame(RES["tables"]["france"])
G = ["heures_prix_bas", "prix_paye_ve", "recharge_pointe_gw", "defaillance_gwh", "export_twh", "import_twh", "electrolyse_twh",
     "gain_tyndp", "gain_eur_mwh_tyndp", "economie_facture_tyndp", "gain_arrivee", "defaillance_evitee_arrivee"]
Fr[G] = Fr[G].astype(float)
Fr[Fr.pente == RES["meta"]["pente"]].groupby(["millions", "recharge"])[G].mean()"""),
M("""**The cheap hours melt away.** Without EVs, France has about 590 hours below 10 €/MWh in 2035; about 275 remain with
16.6 million smart cars, 34 to 98 with 33 million.

**Against the TYNDP profile, the value for the system drops by 14 %** from 8 to 33 million cars (49 → 42 € per car and
per year, 16.7 → 14.6 €/MWh), **the bill saving by 26 %** (46 → 34 €): the smart fleet raises the price of the hours
it charges in (29 → 36 €/MWh), so drivers see less and less of the value. The cars take the place of exports
(95 → 64 TWh) and call in imports (15 → 46 TWh); electrolysis gives up almost nothing (36.4 → 34.0 TWh).

**Against charging on arrival, smart charging is worth far more**, because the 2035 fleet of plants cannot serve such an
evening charging peak: 101 € at 8 million cars (0.01 TWh shed), 172 € at 16.6 million of which 70 € of avoided load
shedding (0.4 TWh), 1,067 € at 33 million of which 953 € (10.5 TWh shed a year, 78 GW of charging at 5 pm). Without the
avoided load shedding, 96 to 114 €.

How deep the neighbours are matters. With exchanges four times shallower (1 €/MWh per GW instead of 0.25), the fleet
moves the French price more:"""),
C("""Fr.groupby(["pente", "millions", "recharge"])[["heures_prix_bas", "prix_paye_ve", "gain_tyndp"]].mean().unstack("pente").rename(
    columns=lambda c: f"slope {c:g} €/MWh per GW" if isinstance(c, float) else c)"""),
M("""**The smart fleet creates its own peak** — not a scarcity peak, a *charging* peak: the plugged-in cars charge
together in the cheapest hours (50 GW at least for 16.6 million cars, the lowest among the least-cost solutions,
against 25 GW for the TYNDP profile). The power system is happy with it; the distribution grid would not be — a
mini-project.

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
N3[["ws", "recharge", "gain_tyndp", "defaillance_evitee_tyndp", "gain_arrivee", "prix_moyen", "heures_prix_bas",
    "prix_paye_ve", "recharge_pointe_gw", "defaillance_gwh", "import_twh", "nucleaire_twh"]]"""),
M("""Against the TYNDP profile, smart charging is worth more in N03 (64 to 82 € per car, of which up to 20 € of avoided
load shedding) — more variable renewables, fewer flexible plants. Against charging on arrival, this N03 sheds 14 to
16 TWh a year: the gain then says only that. Take all this as an order of magnitude: this N03 imports well over 100 TWh a year, because its nuclear availability (the TYNDP 2040 production
envelope) and its 2050 demand are not calibrated on RTE's. Calibrating them is a mini-project.

## 5. Going further (mini-projects)

* **Vehicle-to-grid**: add a discharge (EV energy → electricity) and count the cycles.
* **Off-peak tariff vs dynamic price**: charge on a fixed 22:00-06:00 window and compare with the two references.
* **Part of the fleet smart-charged**: the TYNDP smart-charges 15 % of the fleet in 2035, the case all or nothing.
* **The battery window**: 8 kWh (one day), 55 kWh (TYNDP's whole flexible battery): `hypotheses.yaml`, `fenetre`.
* **Distribution grid**: what does a 50 GW charging peak mean for local transformers?

**Left out**: charging at work (only 10 % of cars are plugged in on weekdays from 6 am to 3 pm), prices below 0 €/MWh
(free curtailment) or above 3,000 €/MWh (load shedding), a demand that reacts, neighbours whose fleet reacts (the
multi-node variant in the README gives a ≈ 15 % lower gain), and the model has fewer cheap hours than the TYNDP itself
(452 against 786 below 10 €/MWh in 2035).
* **N03 versus M23**: calibrate the 2050 nuclear availability and demand, then compare the value of smart charging."""),
]

nb = nbf.v4.new_notebook(cells=cells, metadata={"kernelspec": {"name": "python3", "display_name": "Python 3"},
                                                "language_info": {"name": "python"}})
nbf.write(nb, Path(__file__).resolve().parent / "notebook.ipynb")
print("notebook.ipynb écrit")
