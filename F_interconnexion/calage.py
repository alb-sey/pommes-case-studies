"""Cas F — le calage du multi-nœuds sur le TYNDP 2026 NT+ → ``calage.json``.

Pour 2030, 2035 et 2040, sous l'année météo de plus grand poids de chacune, les sept zones modélisées (parc du TYNDP)
sont comparées aux sorties publiées du TYNDP 2026 NT+ : prix moyen, écart-type, corrélation horaire, heures sous
10 €/MWh, rente par MW de FR-ES et FR-DE, flux annuels entre la France et l'Espagne ou l'Allemagne. Le multi-nœuds
n'est pas le modèle du TYNDP (ni réseau d'hydrogène, ni contraintes dynamiques) : ce tableau dit où il s'en écarte.

    python F_interconnexion/calage.py      # 3 résolutions, ≈ 2 min
"""

from __future__ import annotations

import json
import logging
import time

import numpy as np

import model as M
from pommes_cases import europe as E
from pommes_cases.prices import load_prices


def main() -> None:
    logging.disable(logging.WARNING)
    out = {"date": time.strftime("%Y-%m-%d"), "annees": {}}
    for annee in (2030, 2035, 2040):
        ws = max(E.ws_poids(annee).items(), key=lambda kv: kv[1])[0]
        r = M.resoudre("europe", ws=[ws], annee=annee, garder_prix=True)
        pr = {z: v[1] for z, v in r["prix"].items()}
        t = {z: load_prices("tyndp2026", "NT+", z, annee, ws)["import_price"].to_numpy().astype(float) for z in E.ZONES}
        zones = {}
        for z in E.ZONES:
            zones[z] = {"prix_modele": float(pr[z].mean()), "prix_tyndp": float(t[z].mean()),
                        "ecart_type_modele": float(pr[z].std()), "ecart_type_tyndp": float(t[z].std()),
                        "correlation": float(np.corrcoef(pr[z], t[z])[0, 1]),
                        "heures_bas_modele": int((pr[z] < 10).sum()), "heures_bas_tyndp": int((t[z] < 10).sum())}
        rentes = {}
        for x in M.FRONTIERES:
            rentes[x] = {"modele": sum(E.rente_par_mw(pr["FR"], pr[x])), "tyndp": sum(E.rente_par_mw(t["FR"], t[x])),
                         "flux_modele_twh": r.get(f"flux_FR{x}_twh"),
                         "flux_tyndp_twh": float(E.flux_tyndp(annee, ws, "FR", x).sum() / 1e6)}
        out["annees"][str(annee)] = {"ws": ws, "zones": zones, "rentes": rentes,
                                     "resolution_s": r["temps"]["resolution_s"], "variables": r["temps"]["variables"]}
        print(annee, ws, {z: round(v["correlation"], 2) for z, v in zones.items()},
              {x: (round(v["modele"] / 1e3), round(v["tyndp"] / 1e3)) for x, v in rentes.items()}, flush=True)
    (M.ICI / "calage.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
