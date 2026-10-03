"""Gèle les données du cas dans `data/` (à lancer une fois, sur le Mac de Robin ; lecture seule ailleurs).

Deux extraits, chacun avec son empreinte SHA-256 dans `data/datapackage.json` :

1. `prix_fr_etage1.parquet` — prix horaires de l'électricité en France (€/MWh), parc européen 2030 du modèle
   POMMES Europe (« étage 1 », thèse de T. Knibiehly, PERSEE), 11 années climatiques × gaz 15/30/65 €/MWh,
   demande européenne nominale. Convention de lecture des plans DGEC (`regles.prix.chronique(..., source="pommes")`) :
   heures de délestage ramenées au plus haut prix observé sous 1 000 €/MWh, plancher à 0.
2. `pommes_fos_sans_acierie.csv` — les résultats agrégés de la modélisation pommes de Fos SANS aciérie
   (campagnes D82/D83, `summary.json` de chaque jeu ; aucune résolution, lecture seule).

Usage : `python extrait_donnees.py` (depuis ce dossier).
"""
from __future__ import annotations

import hashlib
import json
import subprocess
import sys
from datetime import date
from pathlib import Path

import pandas as pd

ICI = Path(__file__).resolve().parent
DATA = ICI / "data"
POMMES_STUDIES = ICI.parents[1]
REGLES = POMMES_STUDIES / "regles_parametriques"
ARBRE = POMMES_STUDIES / "DGEC/Anaelle_replay_oblig_h2/output/fos_h2_oblig_h2/tree"

ANNEES = ("cy1983", "cy1985", "cy1987", "cy1990", "cy1996", "cy2000",
          "cy2003", "cy2009", "cy2010", "cy2012", "cy2014")
GAZ = (15, 30, 65)

#: Grandeurs reprises de chaque `summary.json` (unités dans le nom).
CLES = ["annualised_totex_eur", "cost::carbone", "cost::import_methane", "cost::import_electricity",
        "cost::turpe_variable", "cost::capex_conversion", "cost::capex_storage", "cost::opex_conversion_fixe",
        "h2_served_mwh", "lcoh_eur_per_kg_h2", "emissions_tco2", "emissions_totales_tco2",
        "power_capacity::electrolysis_alkaline", "power_capacity::salt_cavern_manosque",
        "energy_capacity::salt_cavern_manosque", "production_mwh::electrolysis_alkaline", "production_mwh::smr",
        "production_mwh::chlore_kem_one", "part_produite::electrolysis_alkaline", "elec_price_paid_eur_per_mwh",
        "filiere_lcoh_eur_per_mwh_h2::vert", "load_factor::electrolysis_alkaline"]


def sha256(chemin: Path) -> str:
    return hashlib.sha256(chemin.read_bytes()).hexdigest()


def commit(depot: Path) -> str:
    r = subprocess.run(["git", "-C", str(depot), "rev-parse", "--short", "HEAD"], capture_output=True, text=True)
    sale = subprocess.run(["git", "-C", str(depot), "status", "--porcelain", "regles"], capture_output=True, text=True)
    return r.stdout.strip() + ("+modifs" if sale.stdout.strip() else "")


def extrait_prix() -> pd.DataFrame:
    sys.path.insert(0, str(REGLES))
    from regles import prix                                      # lit DGEC/Anaelle_replay (lecture seule)
    lignes = []
    for an in ANNEES:
        for g in GAZ:
            p = prix.chronique(an, g, 1000, "FR", source="pommes")
            lignes.append(pd.DataFrame({"annee": an, "gaz_eur_mwh": g, "heure": range(len(p)), "prix_eur_mwh": p}))
    return pd.concat(lignes, ignore_index=True)


def extrait_pommes() -> pd.DataFrame:
    lignes = []
    for f in sorted(ARBRE.glob("*/summary.json")):
        d = json.loads(f.read_text())
        a = d["description"]
        lignes.append({"taxe_eur_t": int(a["carbon_tax"][1:]), "stockage": a["storage_topology"],
                       "niveau_capex": a["electrolysis_capex"], "obligation": int(a["min_share"][1:]) / 100,
                       "gaz_eur_mwh": int(a["prices"][1:3]), "demande_europe": int(a["prices"][-4:]),
                       "annee": a["annee_meteo"], **{k: d.get(k, 0.0) for k in CLES}})
    return pd.DataFrame(lignes)


def main() -> None:
    DATA.mkdir(exist_ok=True)
    p = extrait_prix()
    fp = DATA / "prix_fr_etage1.parquet"
    p.to_parquet(fp, index=False)
    r = extrait_pommes()
    fr = DATA / "pommes_fos_sans_acierie.csv"
    r.to_csv(fr, index=False)
    paquet = {
        "name": "cas-fos-h2-stockage",
        "created": date.today().isoformat(),
        "regles_parametriques_commit": commit(REGLES),
        "regles_parametriques_etiquette": "regles-gelees-v2-2026-10-03",
        "regles_parametriques_depot": "https://git.persee.minesparis.psl.eu/energy-alternatives/regles_parametriques",
        "resources": [
            {"path": fp.name, "sha256": sha256(fp), "rows": len(p),
             "description": "Prix horaires FR (€/MWh), parc européen 2030, 11 années climatiques × gaz 15/30/65 "
                            "€/MWh_PCS, demande européenne nominale ; heures de délestage (≥ 1 000 €/MWh) ramenées au plus haut prix observé en dessous, plancher 0.",
             "source": "Modèle POMMES Europe, étage 1, jeu european_energy_system_0716 (et _meteo), "
                       "thèse de T. Knibiehly (PERSEE, MINES Paris – PSL)",
             "credit": "Prix : T. Knibiehly (thèse, PERSEE)",
             "accord": "T. Knibiehly, publication autorisée le 03/10/2026"},
            {"path": fr.name, "sha256": sha256(fr), "rows": len(r),
             "description": "Résultats agrégés de la modélisation pommes de Fos sans aciérie (83,5 kt/an d'H2), "
                            "un jeu par ligne : obligation, stockage, CAPEX, gaz, année climatique.",
             "source": "PERSEE, campagnes D82/D83 (octobre 2026), résumés summary.json"},
        ],
    }
    (DATA / "datapackage.json").write_text(json.dumps(paquet, indent=2, ensure_ascii=False) + "\n")
    print(f"{fp.name}: {len(p)} lignes ; {fr.name}: {len(r)} jeux")


if __name__ == "__main__":
    main()
