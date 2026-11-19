"""Écrit ``notebook.ipynb`` (sans l'exécuter) : le récit du cas I, en anglais.

    python I_e_kerosene/make_notebook.py
    jupyter nbconvert --to notebook --execute --inplace I_e_kerosene/notebook.ipynb
"""

from pathlib import Path

import nbformat as nbf

M, C = nbf.v4.new_markdown_cell, nbf.v4.new_code_cell
cells = [
M("""# Case I — e-kerosene in France: the electricity, the hours or the rule?

An archetype plant in France produces **100 kt/yr of e-kerosene** (≈ 11.4 t/h, the order of magnitude of the French
2030 synthetic-fuel mandate of ReFuelEU: 1.2 % of ≈ 6.7 Mt of jet fuel). The chain is **electricity → electrolysis →
Fischer-Tropsch synthesis**, with a hydrogen tank in between and a CO₂ source: purchased biogenic or cement-plant
CO₂, or direct air capture (DAC) on site. `pommes` sizes everything at least annual cost (annuities at 8 %,
operating costs, purchases), with electricity at the **hourly price of a published price set**.

**The three levers of the question.** (1) *The price of electricity*: the central 2030 and 2040 series of the four
published sets (TYNDP 2024, TYNDP 2026 NT+, POMMES on TYNDP 2026, fos-sur-mer). (2) *The operating hours*: flat plant,
free hourly profile, or at most 75 / 50 / 25 % of the hours at full power (annual delivery fixed). (3) *The rule*:
the RFNBO rule of Delegated Regulation (EU) 2023/1184 — no rule, monthly matching, or hourly matching from 2030.
**The rule code is imported from case D** (`D_electrolyseur/model.py`, `crochet_regle`), not copied: under the rule the
site builds a PPA (PV + onshore wind, PECD profiles) sized by `pommes`, paid at the higher of full cost and market
value, capped at twice the electrolyser's consumption, and resells the surplus at the hourly price.

**What changed since the 2025 notebook** (`legacy_tp2025/notebooks/e_fuels_pathways.ipynb`). That notebook used
historical day-ahead prices clipped at zero, generic multi-year costs, and per-tonne factors taken from a first draft
of the SAF branch of pommes-industry. Here: published hourly price sets, single-year sites, the electrolyser and tank
costs of case D (TYNDP 2024), the **revised** Fischer-Tropsch factors of the public pommes-industry SAF branch
(0.62 t H₂, 4.43 t CO₂, 0.38 MWh per tonne of kerosene; CAPEX 2 875 €/t/yr), a sourced CO₂ price per origin, and the
RFNBO rule as explicit constraints.

**Scope, said once.** One plant in France, perfect foresight over the year, no grid tariff, no taxes, no subsidy,
price floor at 0 €/MWh. A textbook case, not a forecast — and a starting point: the groups build the rest during the
week (leads in § 8).

**Plan.** (1) the model and one live solve; (2) the cost per litre by price set; (3) the hours lever; (4) the rule
lever; (5) the CO₂ origin; (6) the cost breakdown; (7) limits; (8) leads.

The heavy computations are done by `grid.py` and stored in `results.json`; this notebook re-solves two
configurations live (≈ 2 min) and reads the rest. Everything runs offline from a clone of the repository."""),
C("""import logging, sys
from pathlib import Path
logging.disable(logging.WARNING)          # pommes reports every parameter left at its default value
import numpy as np, pandas as pd, matplotlib.pyplot as plt
HERE = Path.cwd() if (Path.cwd() / "model.py").exists() else Path.cwd() / "I_e_kerosene"
sys.path.insert(0, str(HERE))
import model as M
from pommes_cases.results import read_results
pd.set_option("display.precision", 2)
pd.set_option("display.float_format", lambda x: f"{x:.2f}")
plt.rcParams.update({"axes.spines.top": False, "axes.spines.right": False, "figure.dpi": 110})
DOC = read_results(HERE / "results.json")
RES = pd.DataFrame(DOC["tables"]["sites"])
DENS = M.V("densite_kerosene") / 1000.0     # €/L per €/t
JEUX = ["tyndp2024", "tyndp2026", "etage1_tyndp2026", "fos_sur_mer"]
NOMJ = {"tyndp2024": "TYNDP 2024", "tyndp2026": "TYNDP 2026 NT+", "etage1_tyndp2026": "POMMES (étage 1)", "fos_sur_mer": "fos-sur-mer"}
print(f"{len(RES)} sites, {DOC['meta']['n_resolutions']} solves, pommes {DOC['meta']['versions']['pommes']}, commit {DOC['meta']['commit']}")"""),
M("""## 1. One site in `pommes_craft`, solved live

`M.Site` describes a configuration (chain, CO₂ origin, price series); `M.resoudre` builds one `pommes` area per
configuration — all in one solve — with the electrolyser converting 1.73 MWh of electricity into 1 MWh of hydrogen
(2030 vintage, TYNDP 2024), the pressurised tank, the Fischer-Tropsch synthesis (0.62 t H₂, 4.43 t CO₂ and 0.38 MWh
per tonne of kerosene), and a `NetImport` of electricity at the hourly price of the series. Two traps of `pommes`
handled in `model.py`: without a `LoadShedding` component the model may shed for free (set to zero here), and as soon
as one area of a solve has a `NetImport`, the others get a free unlimited one (every area gets an explicit zero
`NetImport`). The RFNBO rule and the delivery constraint are added **before the solve** by the hook
(`crochet` → `crochet_regle` imported from case D)."""),
C("""c = M.central("tyndp2026", 2030)
live, times = M.resoudre(M.sites_configs(c, "live|", ("base", "rfnbo_horaire")))
print({k: round(v, 1) if isinstance(v, float) else v for k, v in times.items()})
live[["config", "regle", "cout_t", "cout_l", "electrolyseur_mw_h2", "reservoir_mwh", "pv_mw", "eolien_mw",
      "facteur_charge_ft", "prix_moyen_paye", "part_rfnbo", "ppa_sur_conso"]].round(2)"""),
M("""The base plant (flat, no rule) runs its 236 MW_H2 electrolyser flat and needs **no tank**: at these prices,
shifting hydrogen through a tank costs more than the price spread. Under the **hourly rule**, the electrolyser must
follow the PPA hour by hour: `pommes` oversizes it (296 MW_H2), builds a 6.7 GWh tank, and a PPA of 1.1 GW of PV plus
2.4 GW of wind — capped at exactly twice the electrolyser's consumption (`ppa_sur_conso = 2.0`)."""),
M("""## 2. The electricity price lever: four published sets, 2030 and 2040

Base plant (flat, no rule, cement-plant CO₂), central series of each set (`grid.py`, family `co2`):"""),
C("""base = RES[(RES.famille == "co2") & (RES.config == "base") & (RES.co2 == "cimenterie")]
piv = base.pivot(index="annee", columns="jeu", values="cout_l")[JEUX]
ax = piv.plot(marker="o", figsize=(7, 3.4))
ax.axhline(640 * DENS, color="k", ls=":", lw=1)
ax.text(2030, 640 * DENS + 0.03, "fossil kerosene, EASA 2025 reference (640 €/t)", fontsize=9)
ax.set_ylabel("€/L of e-kerosene"); ax.set_xlabel("target year"); ax.legend(frameon=False, ncols=2)
piv.round(2)"""),
M("""The four sets agree on the order of magnitude in 2030 and diverge in 2040 — the question of case 0. Electricity is
the first post of the cost: at the mean price paid, each €/MWh is worth ≈ 0.036 €/L (36 MWh of electricity per tonne
of kerosene, × 0.8 kg/L ÷ 1 000)."""),
C("""e = base.assign(elec_u=base.achat_electricity_u * DENS).pivot(index="annee", columns="jeu", values="elec_u")[JEUX]
(e / base.pivot(index="annee", columns="jeu", values="prix_moyen_paye")[JEUX]).round(3)"""),
M("""## 3. The hours lever: how many hours does the plant run?

Annual delivery fixed at 100 kt; the hourly profile is free (`libre`) or capped at 75 / 50 / 25 % of the hours at full
power (`h75`, `h50`, `h25`); `base` is the flat plant. Family `heures`, 2030:"""),
C("""h = RES[(RES.famille == "heures") & (RES.annee == 2030)]
piv = h.pivot(index="jeu", columns="config", values="cout_l")[["libre", "h75", "h50", "h25"]].loc[JEUX]
piv.insert(0, "base (flat)", RES[(RES.famille == "co2") & (RES.config == "base") & (RES.co2 == "cimenterie")
                                 & (RES.annee == 2030)].set_index("jeu").cout_l.loc[JEUX])
ax = piv.plot(marker="o", figsize=(7, 3.4))
ax.set_ylabel("€/L"); ax.set_yscale("log"); ax.legend(frameon=False, title="profile")
fc = h[h.jeu == "tyndp2026"].set_index("config").facteur_charge_ft[["libre", "h75", "h50", "h25"]]
pd.DataFrame({"cout_l": piv.loc["tyndp2026"], "load factor": fc}).round(3)"""),
M("""Running flat is not optimal: the free profile runs ≈ 80 % of the hours at 1.25 × the flat capacity and buys its
electricity ≈ 10 €/MWh cheaper — but capping the hours below that (50 %, 25 %) costs more in capex than it saves in
electricity. The U-curve is the lever: **the hours are worth little against the price level, unless the set has hours
at 0 €/MWh** (fos-sur-mer, TYNDP 2024 — check the other columns)."""),
M("""## 4. The rule lever: monthly vs hourly matching (RFNBO)

Family `regle`, base plant with cement-plant CO₂, under the rule of Delegated Regulation (EU) 2023/1184 (code
imported from case D):"""),
C("""g = RES[(RES.famille == "regle") & (RES.co2 == "cimenterie")]
piv = g.pivot(index=["annee", "jeu"], columns="config", values="cout_l")[["rfnbo_mensuelle", "rfnbo_horaire"]]
piv["horaire − mensuelle"] = piv["rfnbo_horaire"] - piv["rfnbo_mensuelle"]
piv.round(3)"""),
C("""r = RES[(RES.famille == "regle") & (RES.jeu == "tyndp2026") & (RES.annee == 2030) & (RES.config == "rfnbo_horaire")].iloc[0]
print(f"TYNDP 2026 2030, hourly rule: {r.cout_l:.2f} €/L, PV {r.pv_mw:.0f} MW, wind {r.eolien_mw:.0f} MW, "
      f"tank {r.reservoir_mwh:.0f} MWh, {r.heures_prix_bas} low-price hours (threshold {r.seuil_prix_bas:.1f} €/MWh), "
      f"PPA/consumption {r.ppa_sur_conso:.2f}, share RFNBO {r.part_rfnbo:.2f}")"""),
M("""From 2030 the hourly rule costs a few cents per litre more than the monthly one — the same order as in case D for
hydrogen (0.24–0.31 €/kg). The low-price clause (art. 6) empties part of the rule: in 2040 at 297.5 €/t of CO₂ the
threshold reaches 107 €/MWh and most hours are exempt, so the rule stops biting (compare 2040)."""),
M("""## 5. The CO₂ origin: biogenic, cement plant, or direct air capture

Family `co2`, 2030, by price set. Purchased CO₂ pays capture (IEA 2020, fig. 3.4: 25–35 $/t biogenic ethanol/biogas,
60–120 $/t cement) plus 20 €/t transport-storage; the DAC is built on site (378 €/t/yr, 1.46 MWh/t) with a buffer
tank:"""),
C("""o = RES[(RES.famille == "co2") & (RES.config == "base") & (RES.annee == 2030)]
piv = o.pivot(index="jeu", columns="co2", values="cout_l")[["cimenterie", "biogenique", "dac"]].loc[JEUX]
ax = piv.plot(marker="o", figsize=(7, 3.2)); ax.set_ylabel("€/L"); ax.legend(frameon=False, title="CO₂ origin")
piv.round(2)"""),
M("""At a mean electricity price around 55–60 €/MWh, **capturing CO₂ from the air on site costs about as much as
buying cement-plant CO₂** (the DAC's electricity is the difference), and biogenic CO₂ is the cheapest. But from
**2041** only biogenic or atmospheric CO₂ will count for an RFNBO fuel (Regulation (EU) 2023/1185, annex A, points
10–11): the cement route closes then — that is a lock-in question, not just a price question."""),
M("""## 6. Cost breakdown of the base plant (TYNDP 2026 NT+, 2030, cement CO₂)"""),
C("""b = RES[(RES.famille == "co2") & (RES.config == "base") & (RES.co2 == "cimenterie") & (RES.jeu == "tyndp2026") & (RES.annee == 2030)].iloc[0]
postes = {"electricity": b.achat_electricity_u, "electrolyser": b.invest_electrolyseur_u + b.exploit_electrolyseur_u,
          "H₂ tank": b.invest_reservoir_u + b.exploit_reservoir_u, "FT synthesis": b.invest_ft_u + b.exploit_ft_u,
          "CO₂": b.achat_co2_u + b.invest_dac_u + b.exploit_dac_u}
pd.Series(postes).sort_values().plot.barh(figsize=(6, 2.8))
plt.xlabel("€/t of e-kerosene"); plt.tight_layout()
print(f"total {b.cout_t:.0f} €/t = {b.cout_l:.2f} €/L ; electricity is {100 * b.achat_electricity_u / b.cout_t:.0f} % of it")"""),
M("""## 7. Limits (said on the page too)

- The synthesis electricity (0.38 MWh/t) excludes the RWGS that literature counts at ≈ 12 kWh/kg of kerosene —
  the synthesis step is underestimated here (pommes-industry convention, SAF branch).
- Linear model: the cost per litre does not depend on the plant size (only caps would change it); no ramp, no outage,
  no minimum load on the electrolyser.
- The RFNBO rule is simplified as in case D: no additionality (art. 4(2), zone < 18 gCO₂e/MJ), low-price clause
  applied to both rules, stored hydrogen counted as produced, national objective applied to the site. The CO₂-origin
  rule of 2041 (Regulation 2023/1185) is **not** a constraint here, only a note.
- Perfect foresight over the year; prices floored at 0 €/MWh; no network tariff, taxes or subsidy; the PPA is paid at
  the higher of full cost and market value and capped at 2 × the electrolyser's consumption (case D convention).
- The weather year of the PPA profiles follows the price series (PECD); for TYNDP 2024 and fos-sur-mer it is the
  default PECD year (the price weather ≠ the profile weather — said in `hypotheses.yaml`).

## 8. Leads (mini-projects)

- Methanol-to-Jet instead of direct Fischer-Tropsch: what does the synthesis choice change? (same public source:
  3 000 €/t/yr, 0.58 t H₂, 4.12 t CO₂, 0.06 MWh per tonne)
- Produce in France or import from a sunny country (case J): add the transport chain to Rotterdam.
- The 2041 CO₂-origin rule as a real constraint: close the cement route from 2041 and re-run.
- PPA cap sensitivity (1.5 ×, 3 ×), salt cavern instead of tanks (case D), an oversized electrolyser running only
  under the hourly rule.
- Another weather year of the same set (family `meteo`), or the other scenarios of fos-sur-mer (gas at 30.4 €/MWh)."""),
]
nb = nbf.v4.new_notebook(cells=cells, metadata={"kernelspec": {"name": "python3", "display_name": "Python 3"},
                                                 "nbsphinx": {"execute": "never"}})
nbf.write(nb, Path(__file__).resolve().parent / "notebook.ipynb")
print("notebook.ipynb écrit (à exécuter)")
