"""Cas H — les prix de bascule de l'outil Economie_routes, aux prix du cas → ``economie_routes.json``.

L'outil Economie_routes (R. Girard, MINES Paris – PSL ; page publique https://www.robingirard.eu/IndustryDecarbonisation.html,
code MIT, hypothèses CC BY 4.0) calcule, route par route et usine par usine, le coût d'une tonne de produit et le **prix
du CO₂ de bascule** : celui qui égalise la route et la référence fossile. C'est la porte d'entrée du cas (N0-N2) : on le
confronte ensuite à ce que fait le parc entier dans pommes-industry (``grid.py``).

Ce script relance le moteur Python de l'outil avec, pour chaque jeu de prix et chaque année, l'électricité et le gaz du
cas : le tarif continu (gros + réseau), puis le tarif des 50 % d'heures les moins chères (celui de l'électrolyse dans
pommes-industry), le gaz du scénario. Le reste (CAPEX, consommations, taux de 8 %, transport-stockage du CO₂ à 20 €/t)
reste celui de l'outil. Le résultat est versionné : le cas ne dépend pas de l'outil pour tourner.

    python H_industrie_co2/economie_routes.py --source ~/Documents/Enseignement/Thematic_analysis/Industry/Economie_routes
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import subprocess
from datetime import date
from pathlib import Path

import model as M

#: routes de l'outil → procédés de pommes-industry qui leur correspondent (techno ou techno:mode)
CORRESPONDANCE = {
    "steel": {"bf_bof_ccs": ["BF_BOF_CCS"], "dri_ng_eaf": ["DRI_EAF:mode2"], "dri_h2_eaf": ["DRI_EAF:mode1"],
              "electrolyse_minerai": ["electrowinning"]},
    "cement": {"oxy_ccs": ["oxyfuel_plant_CCS"], "amine_ccs": ["reference_plant_CCS"],
               "four_electrifie": ["fully_electrified_plant"]},
    "hydrogen": {"smr_ccs_52": ["SMR_52_CCS", "eSMR_52_CCS"], "smr_ccs_85": ["SMR_85_CCS", "eSMR_85_CCS"],
                 "atr_ccs": ["ATR_CCS"], "electrolyse": ["electrolyser"]},
    "methanol": {"e_smr_msr": ["eSMR_MSR"], "biomasse_gazeification": ["gasification_MSR", "gasification_H2_upgrade_MSR"],
                 "e_methanol": ["CO2_to_MeOH_1_Step", "CO2_to_MeOH_2_Step_Elec", "CO2_to_MeOH_3_Step_Elec"]},
    "olefins": {"vapocraqueur_ccs": ["naphta_cracking_CCS"], "craqueur_electrique": ["naphta_cracking_electrified"],
                "mto": ["methanol_to_olefins"]},
}
#: produit de l'outil → ressource de pommes-industry
PRODUIT = {"steel": "steel_primary", "cement": "clinker", "hydrogen": "hydrogen", "methanol": "methanol",
           "olefins": "olefins"}
ANNEES = (2030, 2040)


def charger(source: Path):
    spec = importlib.util.spec_from_file_location("economie_routes_modele", source / "modele.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def main(source: Path) -> None:
    source = source.expanduser().resolve()
    mod = charger(source)
    hyp = mod.charger(source / "hypotheses")
    run = lambda *a: subprocess.run(["git", "-C", str(source), *a], capture_output=True, text=True).stdout.strip()  # noqa: E731
    version = next((l.split('"')[1] for l in (source / "build_html.py").read_text().splitlines()
                    if l.startswith("VERSION")), "?")
    lignes = []
    for jeu in M.JEUX:
        t = M.tarifs_jeu(jeu)
        gaz = M.combustibles(jeu, "gaz")
        for annee in ANNEES:
            a = min(t.index, key=lambda y: abs(y - annee))  # POMMES s'arrête en 2040, fos-sur-mer n'a pas 2035
            g = M.etaler(gaz)[annee]
            for tarif in ("electricity", "electricity_50%_LF"):
                etat = mod.etat_defaut(hyp)
                etat["prix"]["electricite"] = float(t.loc[a, tarif]) + M.V("reseau")
                etat["prix"]["gaz"] = g
                res = mod.calculer_tout(hyp, etat)
                for pid, routes in CORRESPONDANCE.items():
                    p = res[pid]
                    for rid, technos in routes.items():
                        r = p["routes"][rid]
                        lignes.append({"jeu": jeu, "annee": annee, "tarif": tarif, "produit": PRODUIT[pid],
                                       "route": rid, "reference": p["reference"], "technos": technos,
                                       "libelle_fr": next(x for x in hyp["produits"][pid]["routes"] if x["id"] == rid).get("label_fr"),
                                       "libelle_en": next(x for x in hyp["produits"][pid]["routes"] if x["id"] == rid).get("label"),
                                       "elec": etat["prix"]["electricite"], "gaz": g,
                                       "bascule": r["prix_co2_bascule"], "abattement": r["cout_abattement"],
                                       "cout": r["cout_total"], "cout_ref": p["routes"][p["reference"]]["cout_total"]})
    out = {"meta": {"date": date.today().isoformat(), "outil": "Economie_routes", "version": version,
                    "commit": run("rev-parse", "--short", "HEAD") + (" + modifs" if run("status", "--porcelain", "--", ".") else ""),
                    "page": "https://www.robingirard.eu/IndustryDecarbonisation.html",
                    "licence": "code MIT, hypothèses CC BY 4.0",
                    "hypotheses_changees": "prix de l'électricité (tarif continu ou des 50 % d'heures les moins chères, + réseau) et du gaz du cas ; le reste par défaut (taux 8 %, transport-stockage du CO₂ 20 €/t)"},
           "routes": lignes}
    (M.ICI / "economie_routes.json").write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"economie_routes.json : {len(lignes)} lignes (outil v{version}, {out['meta']['commit']})")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--source", type=Path,
                    default=Path.home() / "Documents/Enseignement/Thematic_analysis/Industry/Economie_routes")
    main(ap.parse_args().source)
