"""Cas G — figures FR/EN (pour les posts), depuis ``results.json``.

    python G_mix_100_enr/figures.py
"""

from __future__ import annotations

import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

ICI = Path(__file__).resolve().parent
sys.path.insert(0, str(ICI))
sys.path.insert(0, str(ICI.parent))  # pommes_cases (racine du dépôt)
from pommes_cases.results import read_results  # noqa: E402

RES = read_results(ICI / "results.json")
LANG = {"fr": {"titre": "Délestage de la pire semaine, par année météo (2040)",
               "x": "année météo (WS)", "y": "énergie non servie dans la pire semaine (GWh)",
               "pire": "pire année"},
        "en": {"titre": "Load shed in the worst week, by weather year (2040)",
               "x": "weather year (WS)", "y": "unserved energy in the worst week (GWh)", "pire": "worst year"}}


def figure_scan(lang: str) -> Path:
    t = LANG[lang]
    scan = pd.DataFrame(RES["tables"]["scan"]).sort_values("semaine_pire_gwh", ascending=False)
    fig, ax = plt.subplots(figsize=(8, 3.2))
    ax.bar(scan.ws, scan.semaine_pire_gwh / 1e3, color="#2a78d6")
    ax.bar([scan.ws.iloc[0]], [scan.semaine_pire_gwh.iloc[0] / 1e3], color="#c0392b", label=t["pire"])
    ax.set(title=t["titre"], xlabel=t["x"], ylabel=t["y"])
    ax.tick_params(axis="x", rotation=90, labelsize=7)
    ax.legend(frameon=False)
    fig.tight_layout()
    out = ICI / "figures" / f"pire_semaine_par_ws_{lang}.png"
    fig.savefig(out, dpi=150)
    plt.close(fig)
    return out


def figure_pire_semaine(lang: str) -> Path:
    ext = next(e for e in RES["tables"]["extraits"] if e["variante"] == "base")
    h = np.arange(len(ext["demande_gw"]))
    fig, ax = plt.subplots(figsize=(8, 3.2))
    ax.plot(h / 24, ext["demande_gw"], lw=1.4, color="#1f1e1b", label="demande (4 pays)" if lang == "fr" else "demand (4 countries)")
    ax.plot(h / 24, ext["enr_gw"], lw=1.2, color="#2a78d6", label="EnR")
    sto = np.array(ext["lac_gw"]) + np.array(ext["step_gw"]) + np.array(ext["batterie_gw"])
    ax.plot(h / 24, sto, lw=1.2, color="#2a9d8f", label="lacs + STEP + batteries" if lang == "fr" else "lakes + PSH + batteries")
    ax.bar(h / 24, ext["defaillance_gw"], width=0.04, color="#c0392b",
           label="délestage" if lang == "fr" else "load shedding")
    ax.set(xlabel="jour" if lang == "fr" else "day", ylabel="GW",
           title=(f"La pire semaine de {RES['meta']['ws_pire']} (semaine {RES['meta']['semaine_pire'] + 1})"
                  if lang == "fr" else f"The worst week of {RES['meta']['ws_pire']} (week {RES['meta']['semaine_pire'] + 1})"))
    ax.legend(frameon=False, fontsize=8)
    fig.tight_layout()
    out = ICI / "figures" / f"pire_semaine_horaire_{lang}.png"
    fig.savefig(out, dpi=150)
    plt.close(fig)
    return out


def figure_fer_air(lang: str) -> Path:
    """Délestage (3 WS publiés pondérés) selon la puissance de stockage de 100 h, une courbe par multiplicateur des EnR,
    sans turbine (trait plein) et avec 20 GW de turbine à H₂ (tirets)."""
    import couts as C

    p = C.points(RES["tables"]["fer_air"])
    fr = lang == "fr"
    fig, ax = plt.subplots(figsize=(8, 3.6))
    for k, c in zip(sorted(p.vre.unique()), ("#c0392b", "#2a78d6", "#2a9d8f")):
        for tu, ls in ((0.0, "-"), (20.0, "--")):
            q = p[(p.vre == k) & (p.turbine_gw == tu)].sort_values("fer_air_gw")
            lab = (f"EnR ×{k:g}".replace(".", ",") if fr else f"RES ×{k:g}") + (
                "" if tu == 0 else (" + turbine H₂ 20 GW" if fr else " + 20 GW H₂ turbine"))
            ax.plot(q.fer_air_gw, q.delestage_twh, ls, marker="o", ms=3.5, lw=1.5, color=c, label=lab)
    ax.set(xlabel="stockage de 100 h, fer-air (GW sur les 4 pays)" if fr else "100-hour iron-air storage (GW, 4 countries)",
           ylabel="délesté (TWh/an, 3 WS pondérés)" if fr else "load shed (TWh/yr, 3 weighted WS)",
           title="Ce que fait un stockage de 100 h, selon le surdimensionnement" if fr
           else "What a 100-hour storage does, depending on overbuild")
    ax.set_ylim(bottom=0)
    ax.legend(frameon=False, fontsize=8, ncol=2)
    fig.tight_layout()
    out = ICI / "figures" / f"fer_air_delestage_{lang}.png"
    fig.savefig(out, dpi=150)
    plt.close(fig)
    return out


if __name__ == "__main__":
    for lang in ("fr", "en"):
        print(figure_scan(lang).name, figure_pire_semaine(lang).name, figure_fer_air(lang).name)
