"""Écrit ``notebook.ipynb`` (sans l'exécuter) : le récit du cas M, en anglais.

    python M_port_shore_power/make_notebook.py
    jupyter nbconvert --to notebook --execute --inplace M_port_shore_power/notebook.ipynb
"""

from pathlib import Path

import nbformat as nbf

M, C = nbf.v4.new_markdown_cell, nbf.v4.new_code_cell
cells = [
M("""# Case M — Port: how far should the quays be electrified (shore power)?

From 2030, passenger and container ships above 5,000 GT calling at EU TEN-T ports for more than two hours must plug
in at berth (AFIR art. 9, FuelEU Maritime art. 6). A cruise ship draws **4 to 18 MW** at berth, a container ship
**0.5 to 2 MW** (EMSA 2022, Part 2, table 7.7). The case takes the two ports of Eliot Southon's PhD (IMT Mines Albi,
EU project ORION), with his scope: **electricity only**.

* **Ålesund** (Norway): 240 to 300 cruise calls a year, three shore-power outlets already in service (16 MVA each),
  but a **32 MW grid limit for the whole port**, its own consumption included; almost carbon-free grid, prices from
  the TYNDP 2026 (central Norway, NO3) plus the grid operator's tariffs (Linja), among them a **power tariff on each
  month's peak**.
* **Mindelo** (Cape Verde): container-ship calls, an oil-fired grid (462 g CO₂e/kWh) sold at a medium-voltage
  tariff of €281/MWh, and a strong solar resource (PVGIS capacity factor 20 %).

`pommes` decides, for 2030, 2035, 2040, 2045 and 2050 (one year simulated hour by hour every five years), how much
**shore power per berth**, **grid reinforcement**, **PV** and **battery** to build; at each hour, each berth serves its
ship either from shore power or from the ship's **auxiliary engines on MGO**. The objective is the sum of the
annual costs (annuities at 8 %, fixed costs, electricity, fuel) plus a **CO₂ price** times the emissions: sweeping the
price traces the **annualised total cost (ATC) – annualised total emissions (ATE)** front, against the counterfactual
where every ship stays on its engines.

**Ålesund's calls are those published by the ORION project** (Southon 2026, Zenodo, doi:10.5281/zenodo.24473920,
CC BY 4.0: a stable-traffic scenario, one row per call, 2030 to 2050), converted by the case to winter time and
allocated to the berths (first free berth, as in Saeedi et al. 2026, §6). **Mindelo's calls are simulated roughly**
(`escales.py`: seasonal Poisson draws, a trend, a year-to-year random level).

**Plan.** (1) the call generator; (2) one live solve; (3) the ATC-ATE front; (4) what moves the verdict; (5) what the
two papers cited by Eliot say; (6) limits and leads. The 25 solves of `grid.py` are stored in `results.json`."""),
C("""import logging, sys
from pathlib import Path
logging.disable(logging.WARNING)          # pommes reports every parameter left at its default value
import numpy as np, pandas as pd, matplotlib.pyplot as plt
HERE = Path.cwd() if (Path.cwd() / "model.py").exists() else Path.cwd() / "M_port_shore_power"
sys.path.insert(0, str(HERE))
import model as M, escales as E
from pommes_cases.results import read_results
pd.set_option("display.precision", 2)
plt.rcParams.update({"axes.spines.top": False, "axes.spines.right": False, "figure.dpi": 110})
DOC = read_results(HERE / "results.json")
PTS = DOC["tables"]["points"]
CO2C = M.V("prix_co2_central")
print(f"results.json: {DOC['meta']['n_resolutions']} solves, grid commit {DOC['meta']['commit']}, {DOC['meta']['date']}")"""),
M("""## 1. The call generator

One year of calls per port: arrival hour, time at berth, power drawn, berth (−1: no free berth, the ship waits at
anchor on its engines). Ålesund: the 2030 calls of the published data set (`donnees/alesund_zenodo/`); Mindelo: a
draw of the rough generator, whose parameters are in `hypotheses.yaml` (block `escales_mindelo`)."""),
C("""rows = []
for port in M.PORTS:
    if port == "alesund":
        postes = int(M.H.value("alesund_postes"))
        e = E.depuis_zenodo(2030, postes)
    else:
        t = E.Trafic.depuis(M.H, port)
        postes, e = t.postes, E.tirer(t, port, 2030, 1)
    rows.append({"port": port, **E.resume(e)})
    q, rade = E.profils(e, postes)
    h0 = int(np.argmax(np.convolve(q.sum(0), np.ones(168), "valid")))
    plt.figure(figsize=(9, 2.2)); plt.stackplot(np.arange(168), q[:, h0:h0 + 168], labels=[f"berth {k + 1}" for k in range(postes)])
    plt.title(f"{M.NOMS[port]}, busiest week of 2030 (MW at berth)"); plt.legend(fontsize=8, ncol=3); plt.show()
pd.DataFrame(rows).set_index("port")"""),
M("""## 2. One live solve: Ålesund at the central CO₂ price

About a minute. The table gives, year by year, the shore power in service per berth (existing + new), the grid
connection (32 MW for the whole port + reinforcement), the peak drawn from the grid and the power tariff it costs,
the share of the berth demand served by shore power, the cost and the emissions. At the hours that would set the
month's peak, keeping a ship on its engines can cost less than the power tariff: that is why the share is below 100 %."""),
C("""r = M.run("alesund")
cols = ["annee", "escales", "en_rade", "pointe_mw", "ops_mw", "reseau_mw", "renforcement_mw", "pointe_reseau_mw",
        "tarif_puissance_meur", "part_ops", "cout_meur", "co2_t"]
display(pd.DataFrame(r["annees"])[cols])
print(f"ATC {r['atc_meur']:.2f} M€/yr vs {r['atc_0_meur']:.2f} without shore power; "
      f"ATE {r['ate_t']:.0f} t/yr vs {r['ate_0_t']:.0f}; {r['resolution_s']:.1f} s, {r['taille']}")"""),
M("""## 3. The ATC-ATE front

Each point is one solve of the grid; its label is the CO₂ price (€/t). The red point is the counterfactual without
shore power, the diamond the 90 % minimum share (AFIR). Port and ship costs together: the resale tariff to the ship
is a transfer between them."""),
C("""fig, axes = plt.subplots(1, 2, figsize=(10, 3.8))
for ax, port in zip(axes, M.PORTS):
    pts = sorted([p for p in PTS if p["port"] == port and "_co2_" in p["id"]], key=lambda p: p["prix_co2"])
    ax.plot([p["ate_t"] / 1e3 for p in pts], [p["atc_meur"] for p in pts], "o-")
    for p in pts:
        ax.annotate(f"{p['prix_co2']:.0f}", (p["ate_t"] / 1e3, p["atc_meur"]), textcoords="offset points", xytext=(4, 4), fontsize=8)
    ax.plot(pts[0]["ate_0_t"] / 1e3, pts[0]["atc_0_meur"], "o", color="tab:red", label="no shore power")
    ob = next(p for p in PTS if p["id"] == f"{port}_obligation")
    ax.plot(ob["ate_t"] / 1e3, ob["atc_meur"], "D", color="tab:green", label="share ≥ 90 %")
    ax.set(title=M.NOMS[port], xlabel="emissions (kt CO₂/yr)", ylabel="cost (M€/yr)"); ax.legend(fontsize=8)
plt.tight_layout(); plt.show()"""),
M("""## 4. What moves the verdict

All solves, with the capacities in service in 2050 and the cost of an avoided tonne against the counterfactual of
the same traffic draw."""),
C("""def ligne(p):
    a = p["annees"][-1]
    return {"id": p["id"], "ATC M€/yr": p["atc_meur"], "ATE t/yr": p["ate_t"], "shore power 2050 MW": a["ops_total_mw"],
            "new shore power MW": a["ops_neuf_mw"], "reinforcement MW": a["renforcement_mw"], "PV MW": a["pv_mw"],
            "battery MWh": a.get("batterie_mwh", 0.0), "€/t avoided": p["cout_tonne_evitee"]}
pd.DataFrame([ligne(p) for p in PTS]).set_index("id")"""),
M("""## 5. What the two papers cited by Eliot say (reading notes in `lectures.md`)

* **Saeedi et al. 2026** (Energy Conversion and Management 352, 121053): a Finnish container port over **72 hours**,
  two OPS berths of 5 and 4 MW. Against LNG dual-fuel engines, shore power roughly **halves the ships' cost at berth**
  (€14,970 vs €30,130) **and the emissions** (53.7 t vs 103.6 t), but **not the port's cost** (€7,090 vs €6,280).
  No investment is counted. This case takes its allocation of calls to berths and its MGO counterfactual, and adds
  what it leaves out: capital costs, a 20-year horizon, cruise ships.
* **Gabrielii et al. 2025** (Applied Energy 380, 125003): a qualitative study of four Norwegian ports; 8 to 12 MW
  shore power planned for 20 to 200 cruise calls a year; limited grid capacity is the main barrier. It calls for
  coupling qualitative storylines with quantitative modelling — what this case starts to do."""),
M("""## 6. Limits and leads

* **Calls**: Ålesund's are the published ORION scenario (stable traffic; the port's own consumption held at its
  2024 mean); Mindelo's are simulated, with the number of berths, time at berth, power distribution and traffic trend
  as case choices.
* **Costs**: shore-power CAPEX from CE Delft 2022 (Rotterdam quotes, 1.37 M$/MVA, grid connection partly included);
  reinforcement cost without a read source (€300k/MW, `mémoire`); PV and battery: ORION costs at Ålesund, TYNDP 2024
  at Mindelo.
* **Emissions**: Norwegian grid at its 2024 mean (Statnett, 6.7 g/kWh), Cape Verdean grid in life-cycle intensity
  (Ember), MGO from tank to propeller.
* **One draw per year, perfect foresight** over 2030-2050; no resale tariff (who pays is lead 4).

Leads: see the case card (`card.yaml`) — Ålesund's power tariff against a battery, emissions cap by ε-constraint, number of traffic draws
and myopia, resale tariff, cruise calls at Mindelo."""),
]
nb = nbf.v4.new_notebook(cells=cells, metadata={"kernelspec": {"name": "python3", "display_name": "Python 3"}})
nbf.write(nb, Path(__file__).resolve().parent / "notebook.ipynb")
print("notebook.ipynb écrit (à exécuter avec nbconvert)")
