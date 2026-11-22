"""Cas F — le calage du multi-nœuds sur le TYNDP 2026 NT+ → ``calage.json``.

Pour 2030, 2035 et 2040, sous **chacune des trois années météo publiées** (celles de la grille), les sept zones
modélisées (parc du TYNDP) sont comparées aux sorties publiées du TYNDP 2026 NT+ : prix moyen, écart-type, corrélation
horaire, heures sous 10 €/MWh, rente par MW de FR-ES et FR-DE, flux annuels entre la France et l'Espagne ou
l'Allemagne, et un bilan d'énergie (production thermique, électrolyse, solde des échanges avec les six autres zones).
Les moyennes sont pondérées comme le TYNDP. Le multi-nœuds n'est pas le modèle du TYNDP (ni réseau ni stockage
d'hydrogène — à partir de 2040, des tranches de rareté sur les turbines H₂ représentent la marge que le TYNDP leur
laisse en heures de rareté — ni contraintes dynamiques). À partir de 2040, ``model.resoudre`` applique les tranches
de rareté H₂ de ``hypotheses.yaml`` (``tranches_h2_rarete``) ; en 2030/2035 elles sont inactives (pas de rareté H₂
dans le TYNDP). Ce tableau dit où le modèle s'écarte du TYNDP.

    python F_interconnexion/calage.py      # 9 résolutions d'une année météo, ≈ 6 min
"""

from __future__ import annotations

import json
import logging
import time
from importlib.metadata import version

import numpy as np

import model as M
from pommes_cases import europe as E
from pommes_cases.page import git_commit
from pommes_cases.prices import load_prices


def un_ws(annee: int, ws: str) -> dict:
    r = M.resoudre("europe", ws=[ws], annee=annee, garder_prix=True)
    pr = {z: v[1] for z, v in r["prix"].items()}
    t = {z: load_prices("tyndp2026", "NT+", z, annee, ws)["import_price"].to_numpy().astype(float) for z in E.ZONES}
    bil = r["bilan"].set_index("zone")
    zones = {}
    for z in E.ZONES:
        h = E.horaire(annee, ws, z)
        export_tyndp = sum(E.flux_tyndp(annee, ws, z, x).sum() for x in E.ZONES if x != z) / 1e6
        zones[z] = {"prix_modele": float(pr[z].mean()), "prix_tyndp": float(t[z].mean()),
                    "ecart_type_modele": float(pr[z].std()), "ecart_type_tyndp": float(t[z].std()),
                    "correlation": float(np.corrcoef(pr[z], t[z])[0, 1]),
                    "heures_bas_modele": int((pr[z] < 10).sum()), "heures_bas_tyndp": int((t[z] < 10).sum()),
                    "thermique_modele_twh": float(bil.loc[z, "thermique_twh"]),
                    "thermique_tyndp_twh": float(h.thermique.sum() / 1e6),
                    "electrolyse_modele_twh": float(bil.loc[z, "electrolyse_twh"]),
                    "electrolyse_tyndp_twh": float(h.electrolyse.sum() / 1e6),
                    "export_modele_twh": float(bil.loc[z, "export_net_twh"]), "export_tyndp_twh": float(export_tyndp)}
    rentes = {x: {"modele": sum(E.rente_par_mw(pr["FR"], pr[x])), "tyndp": sum(E.rente_par_mw(t["FR"], t[x])),
                  "flux_modele_twh": r.get(f"flux_FR{x}_twh"),
                  "flux_tyndp_twh": float(E.flux_tyndp(annee, ws, "FR", x).sum() / 1e6)} for x in M.FRONTIERES}
    return {"zones": zones, "rentes": rentes, "resolution_s": r["temps"]["resolution_s"],
            "variables": r["temps"]["variables"]}


def pondere(par_ws: dict, poids: dict) -> dict:
    """Moyenne pondérée de chaque grandeur sur les WS (et, pour la corrélation, le min et le max)."""
    w = lambda f: float(sum(poids[ws] * f(d) for ws, d in par_ws.items()))  # noqa: E731
    un = next(iter(par_ws.values()))
    zones = {z: {k: w(lambda d: d["zones"][z][k]) for k in un["zones"][z]} for z in un["zones"]}
    for z in zones:
        c = [d["zones"][z]["correlation"] for d in par_ws.values()]
        zones[z] |= {"correlation_min": min(c), "correlation_max": max(c)}
    rentes = {x: {k: w(lambda d: d["rentes"][x][k]) for k in un["rentes"][x]} for x in un["rentes"]}
    for x in rentes:
        rentes[x] |= {"modele_min": min(d["rentes"][x]["modele"] for d in par_ws.values()),
                      "modele_max": max(d["rentes"][x]["modele"] for d in par_ws.values())}
    return {"zones": zones, "rentes": rentes}


def main() -> None:
    logging.disable(logging.WARNING)
    t0 = time.perf_counter()
    out = {"date": time.strftime("%Y-%m-%d"), "commit": git_commit(M.ICI),
           "versions": {"pommes": version("pommes"), "pommes_craft": version("pommes_craft")}, "annees": {}}
    for annee in (2030, 2035, 2040):
        poids = E.ws_poids(annee)
        par_ws = {}
        for ws in poids:
            par_ws[ws] = un_ws(annee, ws)
            print(annee, ws, {z: round(v["correlation"], 2) for z, v in par_ws[ws]["zones"].items()},
                  {x: (round(v["modele"] / 1e3), round(v["tyndp"] / 1e3)) for x, v in par_ws[ws]["rentes"].items()},
                  flush=True)
        out["annees"][str(annee)] = {"poids": poids, "par_ws": par_ws, **pondere(par_ws, poids)}
    out["temps_total_s"] = round(time.perf_counter() - t0)
    (M.ICI / "calage.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"calage.json : {out['temps_total_s']} s")


if __name__ == "__main__":
    main()
