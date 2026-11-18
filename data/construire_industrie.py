"""Construit ``data/industrie/`` : l'extrait France du jeu de données de pommes-industry, pour le cas H.

pommes-industry (https://git.persee.minesparis.psl.eu/energy-alternatives/pommes_studies/pommes-industry, code MIT,
données CC BY 4.0) décrit l'industrie lourde de six pays au pas annuel 2015-2050. Le cas H n'en garde que la France :

1. ``config.yaml`` : la zone ``FR`` seule ; le module de transport (échanges de kérosène et de biomasse entre pays)
   est coupé avec ses coordonnées et ses paramètres ; le prix du CO₂ (``carbon.csv``) devient indexé par zone et par
   année (``index_input: [area, year_op]``, que pommes admet), pour que le cas empile plusieurs prix du CO₂ dans une
   même résolution ; ``carbon_goal``, vide dans le jeu, est retiré ;
2. chaque CSV qui a une colonne ``area`` ne garde que les lignes ``FR`` ; les fichiers de transport et les deux tables
   de documentation que ``config.yaml`` ne lit pas (``biomass_availability.csv``, ``electricity_tariffs_etage1.csv``)
   ne sont pas recopiés ;
3. **un seul changement de valeur** : les plafonds d'import d'hydrogène de la France (``import_yearly.csv``, 73 kt en
   2031 à 705 kt en 2050) sont mis à zéro. Ils viennent des entrées d'une campagne d'étude, pas d'une publication
   (``data/SOURCES.md`` de pommes-industry : « à vérifier ») ; le cas n'en reprend aucun chiffre. L'hydrogène est donc
   produit en France ; un corridor d'import est une piste de mini-projet.

Le dépôt source doit être propre (``data/`` et ``config.yaml``) : son commit est inscrit dans ``datapackage.json``,
avec l'empreinte SHA-256 de chaque fichier écrit.

    python data/construire_industrie.py [--source ../pommes-industry]
"""

from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
from pathlib import Path

import yaml

ICI = Path(__file__).resolve().parent
SORTIE = ICI / "industrie"
ZONE = "FR"
NON_LUS = {"biomass_availability.csv", "electricity_tariffs_etage1.csv"}  # tables de documentation
DEPOT = "https://git.persee.minesparis.psl.eu/energy-alternatives/pommes_studies/pommes-industry"
ATTRIBUTION = ("« pommes-industry, M. Berchiche, Q. Raillard--Cazanove, O. Pechak, R. Girard, MINES Paris – PSL "
               "(PERSEE), 2026 », d'après Q. Raillard--Cazanove, A. Rogeau, R. Girard, « Decarbonisation modelling for "
               "key industrial sectors focusing on process changes in a cost-optimised pathway », Applied Energy 382 "
               "(2025) 125206, doi:10.1016/j.apenergy.2024.125206")


def _git(source: Path, *args: str) -> str:
    return subprocess.run(["git", "-C", str(source), *args], check=True, capture_output=True, text=True).stdout.strip()


def _lire(chemin: Path) -> tuple[list[str], list[list[str]]]:
    lignes = [l for l in chemin.read_text(encoding="utf-8").split("\n") if l != ""]
    return lignes[0].split(";"), [l.split(";") for l in lignes[1:]]


def _ecrire(chemin: Path, entete: list[str], corps: list[list[str]]) -> None:
    chemin.write_text("\n".join(";".join(c) for c in [entete] + corps) + "\n", encoding="utf-8")


def config_france(config: dict) -> dict:
    """La configuration réduite à la France, sans transport, CO₂ indexé par zone."""
    config["coords"]["area"]["values"] = [ZONE]
    config["add_modules"]["transport"] = False
    for k in ("link", "transport_tech"):
        config["coords"].pop(k, None)
    params = config["input"]["parameters"]
    for k in [k for k in params if k.startswith("transport_")]:
        del params[k]
    config["pre_process"]["annuity_computation"].pop("transport", None)
    params.pop("carbon_goal", None)
    params["carbon_tax"]["index_input"] = ["area", "year_op"]
    return config


def main(source: Path) -> None:
    source = source.resolve()
    if _git(source, "status", "--porcelain", "--", "data", "config.yaml"):
        raise SystemExit(f"{source} : data/ ou config.yaml modifiés, commiter d'abord")
    commit = _git(source, "rev-parse", "HEAD")
    SORTIE.mkdir(exist_ok=True)
    for f in SORTIE.glob("*.csv"):
        f.unlink()

    config = config_france(yaml.safe_load((source / "config.yaml").read_text(encoding="utf-8")))
    lus = {p["file"] for p in config["input"]["parameters"].values() if isinstance(p, dict) and "file" in p}
    (SORTIE / "config.yaml").write_text(
        "# Extrait France de pommes-industry (data/construire_industrie.py) : ne pas éditer à la main.\n"
        + yaml.safe_dump(config, sort_keys=False, allow_unicode=True), encoding="utf-8")

    notes = {}
    for nom in sorted(lus):
        entete, corps = _lire(source / "data" / nom)
        if nom == "carbon.csv":  # prix du CO₂ indexé par zone ; la colonne goal (vide) est retirée
            j_an, j_tax = entete.index("year_op"), entete.index("tax")
            entete, corps = ["area", "year_op", "tax"], [[ZONE, c[j_an], c[j_tax]] for c in corps]
        elif "area" in entete:
            ja = entete.index("area")
            corps = [c for c in corps if c[ja] == ZONE]
        if nom == "import_yearly.csv":
            jr, ji = entete.index("resource"), entete.index("max_yearly_energy_import")
            n = 0
            for c in corps:
                if c[jr] == "hydrogen" and c[ji] not in ("", "0"):
                    c[ji], n = "0", n + 1
            notes[nom] = f"plafond d'import d'hydrogène mis à 0 sur {n} années (chiffres d'une campagne d'étude)"
        _ecrire(SORTIE / nom, entete, corps)

    ressources = [{"name": "config", "type": "industrie", "path": "config.yaml",
                   "sha256": hashlib.sha256((SORTIE / "config.yaml").read_bytes()).hexdigest()}]
    for nom in sorted(lus):
        f = SORTIE / nom
        r = {"name": nom.removesuffix(".csv"), "type": "industrie", "path": nom,
             "sha256": hashlib.sha256(f.read_bytes()).hexdigest(), "rows": len(_lire(f)[1])}
        if nom in notes:
            r["modification"] = notes[nom]
        ressources.append(r)
    paquet = {
        "name": "pommes-case-studies-industrie",
        "description": "Extrait France du jeu de données de pommes-industry (pas annuel 2015-2050), pour le cas H. "
                       "Lecteur : H_industrie_co2/model.py. Construit par data/construire_industrie.py.",
        "source": {"depot": DEPOT, "commit": commit, "branche": _git(source, "rev-parse", "--abbrev-ref", "HEAD"),
                   "sources_par_fichier": f"{DEPOT}/-/blob/{commit}/data/SOURCES.md"},
        "licence": "CC-BY-4.0",
        "attribution": ATTRIBUTION,
        "non_recopies": sorted(NON_LUS) + ["transport_*.csv (module de transport coupé)"],
        "resources": ressources,
    }
    (SORTIE / "datapackage.json").write_text(json.dumps(paquet, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    taille = sum(f.stat().st_size for f in SORTIE.iterdir()) / 1e6
    print(f"{SORTIE} : {len(ressources)} fichiers, {taille:.1f} Mo, source {commit[:10]}")
    for k, v in notes.items():
        print(f"  {k} : {v}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--source", type=Path, default=ICI.parent.parent / "pommes-industry")
    main(ap.parse_args().source)
