"""Écrit ``notebook.ipynb`` (sans l'exécuter) : le récit du cas G, en anglais.

    python G_mix_100_enr/make_notebook.py
    jupyter nbconvert --to notebook --execute --inplace G_mix_100_enr/notebook.ipynb
"""

from pathlib import Path

import nbformat as nbf

M, C = nbf.v4.new_markdown_cell, nbf.v4.new_code_cell
cells = [
M("""# Case G — Does a near-100 % renewable mix get through a windless week?

In winter, a cold, dark, windless week can hit several European countries at once. A power system that is almost
entirely wind and solar then has to cover its demand with what is left: hydro, batteries, pumped hydro,
interconnections — or it sheds load.

**The question:** does a ~100 % renewable mix in four countries (Spain, France, Italy, Germany) get through a
windless week, and with what?

**How.** A four-country hourly dispatch (`pommes_cases.europe`, TYNDP 2026 NT+ 2040 fleet) in which thermal and
nuclear are removed and renewables are rescaled so that an average year's energy covers the annual demand plus a
10 % margin. The fleet is replayed over the **30 weather years** (WS) of TYNDP 2026 for 2040. For each year, the worst
week is detected on the wind/solar profiles (a 168 h window of maximum residual load — the RES-drought method of
Morin et al. 2025, DOI 10.1016/j.renene.2025.123392), then read back in the dispatch: what is shed, and what covers
the rest. Levers (batteries, pumped hydro, a hydrogen backup turbine, nuclear, more interconnection) are replayed on
top.

**Scope, said once.** Four countries modelled; Belgium, Switzerland and Great Britain at their imposed TYNDP flows.
Power system only (no hydrogen demand inside the model). For a weather year outside the three published by the TYNDP,
demand, flows and lake budgets are the hourly average of the published ones. No internal grid, no reserves, no
outages; perfect foresight over the year. **A textbook case, not a forecast.**

**Plan.** (1) the ~100 % RES fleet; (2) the worst week of each of the 30 years, detected on the profiles; (3) one year
solved live with `pommes_craft` + HiGHS; (4) the levers; (5) limitations.

The full grid (21 solves, ≈ 20 min) is in `grid.py` → `results.json`; this notebook solves one weather year live
(≈ 15 s) and reads the rest. Everything runs offline from a clone of the repository."""),
C("""import logging, sys
from pathlib import Path
logging.disable(logging.WARNING)          # pommes reports every parameter left at its default value
import numpy as np, pandas as pd, matplotlib.pyplot as plt
HERE = Path.cwd() if (Path.cwd() / "model.py").exists() else Path.cwd() / "G_mix_100_enr"
sys.path.insert(0, str(HERE))
import model as M, figures as F
from pommes_cases import europe as E
from pommes_cases.results import read_results
pd.set_option("display.precision", 1)
plt.rcParams.update({"axes.spines.top": False, "axes.spines.right": False, "figure.dpi": 110})
RES = read_results(HERE / "results.json")
SCAN = pd.DataFrame(RES["tables"]["scan"]).sort_values("semaine_pire_gwh", ascending=False)
VAR = pd.DataFrame(RES["tables"]["variantes"])"""),
M("""## 1. The ~100 % renewable fleet

The TYNDP 2026 NT+ 2040 fleet, minus thermal and nuclear (and minus electrolysis: power system only), with
renewables rescaled by a per-country factor so that an average year covers the annual demand + 10 % margin
(`model.facteur_echelle`):"""),
C("""pd.DataFrame(RES["tables"]["mix"]).set_index("zone")"""),
M("""## 2. The worst week of each of the 30 weather years

For each weather year, the worst week is the 168 h window of maximum **residual load** over the four countries
(demand − wind/solar − lakes), detected on the PECD profiles of that year (`model.residu`, `model.pire_semaine`).
The model's own worst week (by load shed) agrees with it:"""),
C("""fig = F.figure_scan("en")
SCAN[["ws", "semaine_pire", "semaine_detectee", "residu_detecte_gwh", "semaine_pire_gwh",
      "defaillance_gwh", "defaillance_max_gw"]].head(10)"""),
M("""## 3. One year, solved live

The worst year of the scan, solved live with HiGHS (four countries, 8 760 h, ≈ 15 s). The dispatch reads back the
detected week: the residual says how much is missing, the model sheds what the storages cannot cover:"""),
C("""ws_pire = RES["meta"]["ws_pire"]
b, info, ext = M.resoudre([ws_pire], {}, extraits=(ws_pire,))
print(f"{ws_pire} : {info['variables']/1e6:.1f} M variables, {info['resolution_s']:.0f} s")
b[["ws", "semaine_pire", "residu_detecte_gwh", "semaine_pire_gwh", "defaillance_gwh",
   "defaillance_max_gw", "lac_twh", "batterie_gwh", "step_gwh", "prix_moyen_fr"]]"""),
C("""fig = F.figure_pire_semaine("en")"""),
M("""## 4. The levers

Each lever replayed over the 3 published weather years (weighted as the TYNDP) and over the worst year. Batteries and
pumped hydro are the TYNDP's own (small) ones, multiplied; the hydrogen backup turbine buys its fuel at 60 €/MWh;
nuclear is added in France only; +2 GW on every French border:"""),
C("""VAR.groupby("variante").apply(lambda g: pd.Series({
    "shed_3ws_GWh": (g.defaillance_gwh * g.poids).sum(),
    "max_GW": g.defaillance_max_gw.max(),
    "cost_Meur": (g.cout_meur * g.poids).sum()}), include_groups=False).round(0)"""),
C("""pire = pd.DataFrame(RES["tables"]["variante_pire"]).set_index("variante")
pire[["ws", "semaine_pire_gwh", "defaillance_gwh", "defaillance_max_gw"]].round(0)"""),
M("""## 5. Limitations

* **Scope**: four countries, the rest of Europe at its imposed TYNDP flows (it does not feel the windless week);
  power system only; no grid, no reserves, no outages; perfect foresight. Prices bounded by 3 000 €/MWh (value of
  lost load).
* **Weather years outside the three published ones**: demand, flows and lake budgets are the hourly average of the
  published years (only the wind/solar profiles follow the year) — the neighbours do not get cold with France.
* **The fleet is fixed, not sized**: the renewables scaling factor is calibrated on the annual energy of an average
  year; sizing the system (how many GW of what) is a mini-project.
* **Storage is the TYNDP's own** (small batteries, pumped hydro), multiplied in the levers; long-duration hydrogen
  storage is not modelled (only a backup turbine with fuel bought at a fixed price).

## 6. Going further (mini-projects)

* How many weather years before the worst week stops moving?
* Size the fleet: what mix of overcapacity, storage and backup minimises the cost of the worst week?
* Demand response (EVs, heating) during the windless week.
* Give every country its own weather in a 7-country model (the `pommes_cases.europe` brick models all seven)."""),
]

nb = nbf.v4.new_notebook(cells=cells, metadata={"kernelspec": {"name": "python3", "display_name": "Python 3"},
                                                "language_info": {"name": "python"}})
nbf.write(nb, Path(__file__).resolve().parent / "notebook.ipynb")
print("notebook.ipynb écrit")
