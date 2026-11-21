"""Construit les jeux de prix de ``data/prix/`` (et ``data/prix_locaux/``) depuis leurs sources.

Chaque commande écrit ``<jeu>.parquet`` (format long ``jeu, scenario, zone, annee, meteo, hour, price``),
puis met à jour l'entrée du jeu dans ``datapackage.json`` (source, licence, SHA-256) et ses lignes de
``scenarios.csv``. Le lecteur est ``pommes_cases.prices``.

    python data/construire_prix.py tyndp2024 --telecharger            # ≈ 2 Go depuis ENTSO-E, puis lecture
    python data/construire_prix.py tyndp2024 --source <dossier des MMStandardOutputFile>
    python data/construire_prix.py tyndp2026 --source <sortie de `tyndp2026 hourly`> [<autre>…]
    python data/construire_prix.py tyndp2026_no3 --source <sortie de `tyndp2026 hourly`>   # Norvège centre (cas M)
    python data/construire_prix.py etage1 --source <etage1-tyndp2026/2026.10.1-draft>
    python data/construire_prix.py fos --source <dépôt fos-sur-mer>
    python data/construire_prix.py historique --source <historique_horaire_fr_voisins_2019_2025.parquet>
    python data/telecharger_historique.py                             # le même jeu local, avec son jeton ENTSO-E

Le jeu ``papier_tyndp`` s'extrait hors du dépôt, des sorties des calculs de l'article (Girard et al. 2026) ; il
passe par ``ecrire_jeu`` comme les autres.

Dépendances en plus de requirements.txt : ``pyxlsb`` et ``openpyxl`` (tyndp2024 seulement), le paquet
``tyndp2026`` (https://git.persee.minesparis.psl.eu/energy-alternatives/tyndp2026) pour convertir les
tableaux horaires du TYNDP 2026 en Parquet.
"""

from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import subprocess
import urllib.request
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd

ICI = Path(__file__).resolve().parent
PUBLIC = ICI / "prix"
LOCAL = ICI / "prix_locaux"
BRUT = ICI / "brut"
COLUMNS = ["jeu", "scenario", "zone", "annee", "meteo", "hour", "price"]
N_HOURS = 8760
ZONES = ["FR", "DE", "BE", "ES", "IT", "CH", "GB"]


# ------------------------------------------------------------------ écriture commune
def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def git_commit(path: Path) -> str | None:
    try:
        return subprocess.run(["git", "-C", str(path), "rev-parse", "--short", "HEAD"], capture_output=True,
                              text=True, check=True).stdout.strip()
    except (subprocess.CalledProcessError, FileNotFoundError, NotADirectoryError):
        return None


def ecrire_jeu(df: pd.DataFrame, jeu: str, dossier: Path, meta: dict, descriptions: dict[str, str]) -> Path:
    """Contrôle, écrit ``<jeu>.parquet`` et met à jour ``datapackage.json`` et ``scenarios.csv`` de ``dossier``.

    ``meta`` : l'entrée du datapackage (sans path, sha256, rows) ; ``descriptions`` : scénario → description.
    """
    df = df.assign(jeu=jeu)[COLUMNS].copy()
    if df["price"].isna().any():
        raise ValueError(f"{jeu} : prix manquants")
    n = df.groupby(["scenario", "zone", "annee", "meteo"]).hour.agg(["size", "min", "max", "nunique"])
    bad = n[(n["size"] != N_HOURS) | (n["min"] != 0) | (n["max"] != N_HOURS - 1) | (n["nunique"] != N_HOURS)]
    if len(bad):
        raise ValueError(f"{jeu} : séries qui n'ont pas les heures 0..8759 :\n{bad.head()}")
    df["annee"] = df["annee"].astype("int16")
    df["hour"] = df["hour"].astype("int16")
    df["price"] = df["price"].astype("float64").round(2).astype("float32")
    df = df.sort_values(["scenario", "zone", "annee", "meteo", "hour"]).reset_index(drop=True)

    dossier.mkdir(parents=True, exist_ok=True)
    path = dossier / f"{jeu}.parquet"
    # hour en DELTA_BINARY_PACKED : depuis pyarrow 22, le dictionnaire par défaut de cette colonne pèse la moitié du
    # fichier (papier_tyndp : 23,7 Mo → 11,1 Mo, valeurs identiques).
    df.to_parquet(path, index=False, compression="zstd", compression_level=19,
                  use_dictionary=[c for c in COLUMNS if c != "hour"], column_encoding={"hour": "DELTA_BINARY_PACKED"})

    pkg_path = dossier / "datapackage.json"
    pkg = json.loads(pkg_path.read_text(encoding="utf-8")) if pkg_path.exists() else {
        "name": "pommes-case-studies-prix",
        "description": "Prix horaires de l'électricité (€/MWh) pour les cas d'étude POMMES, format long "
                       "jeu, scenario, zone, annee, meteo, hour (0..8759), price. Lecteur : pommes_cases/prices.py.",
        "resources": [],
    }
    entry = {"name": jeu, "type": "prix", "path": path.name, "sha256": sha256(path), "rows": len(df),
             "construit": dt.date.today().isoformat(), "script": "data/construire_prix.py", **meta}
    pkg["resources"] = [r for r in pkg["resources"] if r["name"] != jeu] + [entry]
    pkg["resources"].sort(key=lambda r: r["name"])
    pkg_path.write_text(json.dumps(pkg, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    rows = []
    for sc, g in df.groupby("scenario", sort=True):
        rows.append({"jeu": jeu, "scenario": sc,
                     "annees": " ".join(str(a) for a in sorted(g.annee.unique())),
                     "zones": " ".join([z for z in ZONES if z in set(g.zone)] + sorted(set(g.zone) - set(ZONES))),
                     "meteos": " ".join(sorted(g.meteo.unique())),
                     "description": descriptions.get(sc, "")})
    sc_path = dossier / "scenarios.csv"
    old = pd.read_csv(sc_path) if sc_path.exists() else pd.DataFrame(columns=rows[0].keys())
    new = pd.concat([old[old.jeu != jeu], pd.DataFrame(rows)], ignore_index=True).sort_values(["jeu", "scenario"])
    new.to_csv(sc_path, index=False)
    print(f"{path} : {len(df)} lignes, {path.stat().st_size / 1e6:.1f} Mo, "
          f"{df.groupby(['scenario', 'zone', 'annee', 'meteo']).ngroups} séries")
    return path


def jour_365(v: np.ndarray) -> np.ndarray:
    """Complète une année de 364 jours (8 736 h) en recopiant le dernier jour."""
    if len(v) == N_HOURS:
        return v
    if len(v) != N_HOURS - 24:
        raise ValueError(f"{len(v)} heures")
    return np.concatenate([v, v[-24:]])


def sans_29_fevrier(s: pd.Series) -> pd.Series:
    """Retire le 29 février d'une série horaire indexée par l'heure locale."""
    return s[~((s.index.month == 2) & (s.index.day == 29))]


# ------------------------------------------------------------------ TYNDP 2024 (PLEXOS, ENTSO-E)
T24_URL = "https://2024-data.entsos-tyndp-scenarios.eu/files/scenarios-outputs/"
# Licence des sorties du TYNDP : la phrase des pages de téléchargement, relue le 18/11/2026.
LICENCE_TYNDP = "« all data that is published in the Visualisation Platform and Data files are released under a Creative Commons Attribution 4.0 International License », attribution « {a} » (page de téléchargement, relue le 18/11/2026)"
T24_NT = "MMStandardOutputFile_NT{y}_Plexos_CY2009_2.5_v40.xlsx"
T24_SIMULATIONS = ([("NT", y, 2009) for y in (2030, 2040)]
                   + [(s, y, cy) for s in ("DE", "GA") for y in (2035, 2040, 2050) for cy in (1995, 2008, 2009)])
T24_NODES = {"FR": "FR00", "DE": "DE00", "BE": "BE00", "ES": "ES00", "IT": "ITN1", "CH": "CH00", "GB": "UK00"}


def t24_fichier(dossier: Path, sc: str, y: int, cy: int) -> Path:
    if sc == "NT":
        return dossier / T24_NT.format(y=y)
    return dossier / f"MMStandardOutputFile_{sc}{y}_Plexos_CY{cy}_v11_SoS.xlsb"


def t24_telecharger(dossier: Path) -> None:
    dossier.mkdir(parents=True, exist_ok=True)
    for sc, y, cy in T24_SIMULATIONS:
        if t24_fichier(dossier, sc, y, cy).exists():
            continue
        nom = T24_NT.format(y=y) + ".zip" if sc == "NT" else f"{sc}{y}CY{cy}.zip"
        zp = dossier / nom
        print(f"téléchargement {T24_URL}{nom}", flush=True)
        urllib.request.urlretrieve(T24_URL + nom, zp)
        with zipfile.ZipFile(zp) as z:
            for m in z.namelist():
                if m.startswith("__MACOSX") or not m.endswith((".xlsx", ".xlsb")) or "_H2_" in m:
                    continue
                (dossier / Path(m).name).write_bytes(z.read(m))
        zp.unlink()


def t24_lignes(path: Path):
    """Lignes (listes de valeurs) de la feuille horaire « Hourly Market Data » d'un classeur PLEXOS."""
    if path.suffix == ".xlsb":
        from pyxlsb import open_workbook

        with open_workbook(str(path)) as wb:
            nom = next(s for s in wb.sheets if s.lower().startswith("hourly market data"))
            with wb.get_sheet(nom) as sh:
                for row in sh.rows():
                    yield [c.v for c in row]
    else:
        import openpyxl

        wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
        nom = next(s for s in wb.sheetnames if s.lower().startswith("hourly market data"))
        yield from (list(r) for r in wb[nom].iter_rows(values_only=True))


def t24_prix(path: Path) -> dict[str, np.ndarray]:
    """Coût marginal horaire (€/MWh) des nœuds de T24_NODES lu dans un classeur PLEXOS."""
    print(f"lecture {path.name}", flush=True)
    cat = pays = cols = None
    heures: dict[str, list[float]] = {z: [] for z in T24_NODES}
    for row in t24_lignes(path):
        tete = row[1] if len(row) > 1 else None
        if tete == "Category":
            cat = row
        elif tete == "Country":
            pays = row
            cols = {}
            for z, node in T24_NODES.items():
                j = [i for i, (c, p) in enumerate(zip(cat, pays)) if p == node and str(c).startswith("Marginal Cost")]
                if len(j) != 1:
                    raise ValueError(f"{path.name} : {len(j)} colonnes de coût marginal pour {node}")
                cols[z] = j[0]
        elif cols and isinstance(row[0], (int, float)):
            for z, j in cols.items():
                heures[z].append(float(row[j]))
    return {z: jour_365(np.array(v)) for z, v in heures.items()}


def construire_tyndp2024(args) -> None:
    src = Path(args.source) if args.source else BRUT / "tyndp2024"
    if args.telecharger:
        t24_telecharger(src)
    from concurrent.futures import ProcessPoolExecutor

    fichiers = [t24_fichier(src, sc, y, cy) for sc, y, cy in T24_SIMULATIONS]
    with ProcessPoolExecutor(max_workers=args.processus) as ex:  # ≈ 4 min par classeur
        lus = list(ex.map(t24_prix, fichiers))
    frames = []
    for (sc, y, cy), prix in zip(T24_SIMULATIONS, lus):
        for z, v in prix.items():
            frames.append(pd.DataFrame({"scenario": sc, "zone": z, "annee": y, "meteo": f"CY{cy}",
                                        "hour": np.arange(N_HOURS), "price": v}))
    meta = {
        "titre": "TYNDP 2024 — coûts marginaux horaires des sorties officielles (PLEXOS)",
        "source": "ENTSO-E & ENTSOG, TYNDP 2024 Scenarios, fichiers MMStandardOutputFile (feuille Hourly Market "
                  "Data, catégorie Marginal Cost)",
        "url": T24_URL,
        "licence": "CC-BY-4.0",
        "attribution": "TYNDP 2024 Scenarios, ENTSO-E & ENTSOG, CC BY 4.0",
        "meteo_defaut": "CY2009",
        "zones_source": T24_NODES,
        "licence_url": "https://2024.entsos-tyndp-scenarios.eu/download/",
        "licence_releve": LICENCE_TYNDP.format(a="TYNDP 2024 Scenarios"),
        "version": "MMStandardOutputFile, version 2.5 (v40) selon la page de téléchargement ; fichiers lus au plus "
                   f"tard le {dt.date.today():%d/%m/%Y} (date de construction)",
        "heure_0": "1er janvier 00:00 du calendrier du modèle (PLEXOS, 8 736 h publiées) ; fuseau non précisé par la source",
        "traitements": "364 jours publiés : le 31 décembre recopie le 30. Italie = zone Nord (ITN1) ; GB = UK00.",
        "artefacts": "plancher à 0 €/MWh, plafond de défaillance à 3 000 €/MWh (FR : 2 h en NT 2030 ; 42 h à "
                     "1 000 €/MWh ou plus en NT 2040, dont 17 à 3 000 et 25 à ≈ 2 130 ; aucune en DE et GA).",
    }
    desc = {"NT": "National Trends (politiques nationales), 2030 et 2040, année climatique 2009",
            "DE": "Distributed Energy (décentralisé), 2035-2050, années climatiques 1995, 2008, 2009",
            "GA": "Global Ambition (centralisé), 2035-2050, années climatiques 1995, 2008, 2009"}
    ecrire_jeu(pd.concat(frames), "tyndp2024", PUBLIC, meta, desc)


# ------------------------------------------------------------------ TYNDP 2026 NT+ (draft, ENTSO-E)
T26_POIDS = {2030: {"WS003": 0.63, "WS021": 0.07, "WS029": 0.30},
             2035: {"WS032": 0.24, "WS037": 0.43, "WS059": 0.33},
             2040: {"WS065": 0.20, "WS071": 0.40, "WS077": 0.40},
             2050: {"WS091": 0.23, "WS092": 0.57, "WS106": 0.20}}
T26_NODES = {"FR": ["FR00"], "DE": ["DE00"], "BE": ["BE00"], "ES": ["ES00"], "IT": ["ITN1", "IT"],
             "CH": ["CH00"], "GB": ["UK00"]}


def meteo_defaut(poids: dict[int, dict[str, float]]) -> dict[str, str]:
    """L'année météo de plus grand poids, par année cible (la première en cas d'égalité)."""
    return {str(y): max(p, key=lambda w: (p[w], -int(w[2:]))) for y, p in poids.items()}


def construire_tyndp2026(args) -> None:
    frames = []
    for src in map(Path, args.source):
        for cat_path in sorted(src.glob("series_TY*.parquet")):
            ty = int(cat_path.stem[-4:])
            cat = pd.read_parquet(cat_path)
            for z, nodes in T26_NODES.items():
                node = next(n for n in nodes if (cat.key == f"{n}_Mgl_Cost").any())
                for _, r in cat[cat.key == f"{node}_Mgl_Cost"].iterrows():
                    v = pd.read_parquet(src / "values" / f"TY{ty}" / r.ws / f"{r.country}.parquet",
                                        columns=["hour", str(r.series)])
                    frames.append(pd.DataFrame({"scenario": "NT+", "zone": z, "annee": ty, "meteo": r.ws,
                                                "hour": v.hour.to_numpy() - 1, "price": v[str(r.series)].to_numpy()}))
    meta = {
        "titre": "TYNDP 2026 NT+ (version provisoire de juin 2026) — coûts marginaux horaires officiels",
        "source": "ENTSO-E & ENTSOG, TYNDP 2026 Scenarios (draft), NT+ Time Series Dashboard, séries <nœud>_Mgl_Cost",
        "url": "https://2026.entsos-tyndp-scenarios.eu/download/",
        "licence": "CC-BY-4.0",
        "attribution": "TYNDP 2026 Scenarios, ENTSO-E & ENTSOG (draft, June 2026), CC BY 4.0",
        "version": "draft du 10/06/2026, téléchargé le 30/09/2026 ; la version finale peut changer",
        "meteo_defaut": meteo_defaut(T26_POIDS),
        "poids_meteo": {str(y): p for y, p in T26_POIDS.items()},
        "zones_source": {z: "/".join(n) for z, n in T26_NODES.items()},
        "licence_url": "https://2026.entsos-tyndp-scenarios.eu/download/",
        "licence_releve": LICENCE_TYNDP.format(a="TYNDP 2026 Scenarios") + " ; jeu présenté comme brouillon (Draft "
                          "Version, June 2026)",
        "heure_0": "heure 1 des tableaux horaires (1er janvier 00:00) ; fuseau non précisé par la source",
        "traitements": "Italie = zone Nord (ITN1) en 2030-2040, nœud unique IT en 2050 ; GB = UK00. Poids des "
                       "années météo : tableau 36 du rapport de méthodologie.",
        "artefacts": "plancher à 0 €/MWh (CH : heures à -0,01 €/MWh, artefact numérique) ; pas de plafond fixe : "
                     "heures de défaillance entre 1 000 et 2 864 €/MWh, en 2040 surtout (DE, BE, FR, CH, ES).",
    }
    desc = {"NT+": "National Trends+ : scénario central du TYNDP 2026, 3 années météo pondérées par année cible"}
    ecrire_jeu(pd.concat(frames), "tyndp2026", PUBLIC, meta, desc)


def construire_tyndp2026_no3(args) -> None:
    """La Norvège centre (zone de prix NO3, nœud NOM1 du TYNDP 2026) : Ålesund, cas M. Jeu à part pour ne pas changer
    l'empreinte de ``tyndp2026``, que relisent les autres cas."""
    frames = []
    for src in map(Path, args.source):
        for cat_path in sorted(src.glob("series_TY*.parquet")):
            ty = int(cat_path.stem[-4:])
            cat = pd.read_parquet(cat_path)
            for _, r in cat[cat.key == "NOM1_Mgl_Cost"].iterrows():
                v = pd.read_parquet(src / "values" / f"TY{ty}" / r.ws / f"{r.country}.parquet",
                                    columns=["hour", str(r.series)])
                frames.append(pd.DataFrame({"scenario": "NT+", "zone": "NO3", "annee": ty, "meteo": r.ws,
                                            "hour": v.hour.to_numpy() - 1, "price": v[str(r.series)].to_numpy()}))
    poids = {y: w for y, w in T26_POIDS.items() if y in {int(f.annee.iloc[0]) for f in frames}}
    meta = {
        "titre": "TYNDP 2026 NT+ (version provisoire de juin 2026) — Norvège centre (NO3), coûts marginaux horaires",
        "source": "ENTSO-E & ENTSOG, TYNDP 2026 Scenarios (draft), NT+ Time Series Dashboard, série NOM1_Mgl_Cost",
        "url": "https://2026.entsos-tyndp-scenarios.eu/download/",
        "licence": "CC-BY-4.0",
        "attribution": "TYNDP 2026 Scenarios, ENTSO-E & ENTSOG (draft, June 2026), CC BY 4.0",
        "version": "draft du 10/06/2026, téléchargé le 30/09/2026 ; la version finale peut changer",
        "meteo_defaut": meteo_defaut(poids),
        "poids_meteo": {str(y): p for y, p in poids.items()},
        "zones_source": {"NO3": "NOM1"},
        "licence_url": "https://2026.entsos-tyndp-scenarios.eu/download/",
        "licence_releve": LICENCE_TYNDP.format(a="TYNDP 2026 Scenarios") + " ; jeu présenté comme brouillon (Draft "
                          "Version, June 2026)",
        "heure_0": "heure 1 des tableaux horaires (1er janvier 00:00) ; fuseau non précisé par la source",
        "traitements": "NO3 = nœud NOM1 du TYNDP (Norvège centre, dont Ålesund) ; 2030, 2035, 2040 (pas de 2050 dans "
                       "l'extraction locale). Poids des années météo : ceux du jeu tyndp2026.",
        "artefacts": "plancher proche de 0 €/MWh (heures à 0,01 €/MWh) ; quelques heures de rareté au-delà de "
                     "1 000 €/MWh en 2040.",
    }
    desc = {"NT+": "National Trends+ : scénario central du TYNDP 2026, Norvège centre (NO3), 3 années météo pondérées"}
    ecrire_jeu(pd.concat(frames), "tyndp2026_no3", PUBLIC, meta, desc)


# ------------------------------------------------------------------ POMMES sur TYNDP 2026 (energycommons)
E1_CAMPAGNES = {"t26d_valid": "tyndp", "t26d_ref": "ppe"}
E1_VOISINS_CONTEXTES = ("g15-d1000", "g30-d1000", "g65-d1000")


def e1_lire(path: Path, campagne: str, zones: list[str], contextes=None) -> pd.DataFrame:
    d = pd.read_parquet(path)
    d = d[(d.vecteur == "elec")].copy()
    d["zone"] = d.zone.astype(str).replace({"UK": "GB"})
    d["jeu_prix"] = d.jeu_prix.astype(str)
    d = d[d.zone.isin(zones)]
    if contextes is not None:
        d = d[d.jeu_prix.isin(contextes)]
    return pd.DataFrame({"scenario": campagne + "_" + d.jeu_prix, "zone": d.zone, "meteo": d.ws.map("WS{:03d}".format),
                         "hour": d.heure.astype(int) - 1, "price": d.prix})


def construire_etage1(args) -> None:
    src = Path(args.source)
    reg = pd.read_csv(src / "scenarios.csv")
    frames = []
    for _, r in reg[reg.famille.isin(["campagnes", "point_tyndp", "nuage"])].iterrows():
        f = src / r.parquet
        if sha256(f) != r.sha256_parquet:
            raise ValueError(f"{f} : empreinte différente du registre scenarios.csv")
        if r.famille == "campagnes":
            camp = E1_CAMPAGNES[r.jeu]
            parts = [e1_lire(f, camp, ["FR"]), e1_lire(f, camp, ZONES[1:], E1_VOISINS_CONTEXTES)]
        elif r.famille == "point_tyndp":
            parts = [e1_lire(f, "tyndp", ZONES)]
        else:  # nuage des 30 années météo : France seule
            parts = [e1_lire(f, "nuage", ["FR"])]
        for p in parts:
            frames.append(p.assign(annee=int(r.annee)))
    df = pd.concat(frames)
    # pecd30_2035 ne contient que les 27 années hors point TYNDP : on complète le nuage 2035 avec porteD_2035
    p35 = df[(df.scenario == "tyndp_gtyndp-d1000") & (df.annee == 2035) & (df.zone == "FR")]
    df = pd.concat([df, p35.assign(scenario="nuage_gtyndp-d1000")])
    meta = {
        "titre": "Prix POMMES sur les scénarios TYNDP 2026 NT+ (version 2026.10.1-draft)",
        "source": "Jeu energycommons « etage1-tyndp2026 », version 2026.10.1-draft (13/10/2026) : prix duaux "
                  "d'adéquation du modèle POMMES (16 zones) sur les hypothèses du TYNDP 2026 NT+ ; présentation : "
                  "https://www.energy-alternatives.eu/cas/etage1-tyndp2026.html",
        "url": "https://cloud.minesparis.psl.eu/index.php/s/v6JCrh65WTTDHBW?path=%2Fetage1-tyndp2026%2F2026.10.1-draft",
        "licence": "CC-BY-4.0",
        "attribution": "Robin Girard, Prix de l'électricité et de l'hydrogène, modèle POMMES sur les scénarios "
                       "TYNDP 2026 NT+, version 2026.10.1-draft, MINES Paris – PSL",
        "version": "2026.10.1-draft",
        "commit": "commits par scénario dans le scenarios.csv du jeu source (pommes 0.6.0)",
        "sha256_sources": dict(zip(reg.parquet, reg.sha256_parquet)),
        "meteo_defaut": meteo_defaut({y: T26_POIDS[y] for y in (2030, 2035, 2040)}),
        "poids_meteo": {str(y): T26_POIDS[y] for y in (2030, 2035, 2040)},
        "heure_0": "1er janvier 00:00, CET fixe",
        "traitements": "électricité seule ; FR : tous les contextes ; voisins : contextes "
                       + ", ".join(E1_VOISINS_CONTEXTES) + " et point TYNDP ; nuage des 30 années météo : FR "
                       "seule. Italie et GB : une zone agrégée chacune.",
        "artefacts": "prix duaux : paliers des coûts marginaux, plancher à 0 €/MWh, heures de défaillance au "
                     "coût de l'énergie non servie (3 000 €/MWh).",
    }
    desc = {}
    for camp, lib in (("tyndp", "hypothèses du TYNDP"), ("ppe", "TYNDP + trajectoire française (PPE)")):
        for ctx in sorted(df[df.scenario.str.startswith(camp + "_g")].scenario.str.split("_", n=1).str[1].unique()):
            g, d = ctx.split("-")
            gaz = "gaz du TYNDP" if g == "gtyndp" else f"gaz {g[1:]} €/MWh"
            desc[f"{camp}_{ctx}"] = f"{lib}, {gaz}, demande {int(d[1:]) / 10:g} %"
    desc["nuage_gtyndp-d1000"] = "hypothèses du TYNDP, gaz du TYNDP, les 30 années météo (France seule)"
    ecrire_jeu(df, "etage1_tyndp2026", PUBLIC, meta, desc)


# ------------------------------------------------------------------ fos-sur-mer (Jodry et al., MIT)
FOS_VARIANTES = {"": "reference", "_1": "v1_reseau_h2_2040", "_2": "v2_electrolyse_chere",
                 "_3.1": "v3_1_gaz_fossile_cher", "_3.2": "v3_2_gaz_et_biomethane_chers", "_4": "v4_smr_interdit_2040"}


def construire_fos(args) -> None:
    src = Path(args.source)
    frames = []
    for suf, sc in FOS_VARIANTES.items():
        d = pd.read_csv(src / "data" / f"import_hourly{suf}.csv", sep=";")
        d = d[d.resource == "electricity"]
        frames.append(pd.DataFrame({"scenario": sc, "zone": "FR", "annee": d.year_op, "meteo": "inconnue",
                                    "hour": d.hour - 1, "price": d.import_price}))
    meta = {
        "titre": "Prix FR de l'étude fos-sur-mer (2020-2050, 6 variantes)",
        "source": "Étude POMMES fos-sur-mer, fichiers data/import_hourly*.csv (colonne import_price, électricité) ; "
                  "Jodry et al., Energy Policy (2026), https://doi.org/10.1016/j.enpol.2026.115258",
        "url": "https://git.persee.minesparis.psl.eu/energy-alternatives/pommes_studies/fos-sur-mer",
        "licence": "MIT",
        "attribution": "© 2025 PERSEE – MINES Paris – PSL (MIT) ; Jodry et al., Energy Policy 2026, https://doi.org/10.1016/j.enpol.2026.115258",
        "commit": git_commit(src),
        "meteo_defaut": "inconnue",
        "heure_0": "heure 1 du fichier source ; fuseau non documenté par l'étude source",
        "traitements": "électricité seule ; l'étude source fixe le prix d'export à 0, ici export = import "
                       "(le lecteur renvoie le même prix aux deux).",
        "artefacts": "plancher à 0 €/MWh, plafond à 3 000 €/MWh (14 à 17 h par an au plafond ; 15 à 24 h à "
                     "1 000 €/MWh ou plus) ; année météo et modèle "
                     "d'origine des prix non documentés dans l'étude source ; la série 2020 est identique dans les "
                     "6 variantes.",
    }
    desc = {"reference": "scénario de référence", "v1_reseau_h2_2040": "réseau d'hydrogène retardé à 2040",
            "v2_electrolyse_chere": "électrolyse chère", "v3_1_gaz_fossile_cher": "gaz fossile cher",
            "v3_2_gaz_et_biomethane_chers": "gaz fossile et biométhane chers",
            "v4_smr_interdit_2040": "vaporeformage (SMR) interdit dès 2040"}
    ecrire_jeu(pd.concat(frames), "fos_sur_mer", PUBLIC, meta, desc)


# ------------------------------------------------------------------ historique day-ahead (non redistribué)
HIST_COLS = {"FR": "prix_FR", "DE": "prix_DE_LU", "BE": "prix_BE", "ES": "prix_ES", "IT": "prix_IT_Nord",
             "CH": "prix_CH"}
QUANTILES = np.linspace(0, 1, 101)
HIST_DESC = {"day-ahead": "prix day-ahead observés, une année météo = l'année elle-même"}
HIST_LICENCE = ("non redistribuable : les prix day-ahead (12.1.D) ne sont pas dans la liste des données d'ENTSO-E "
                "réutilisables librement, et les bourses (EPEX SPOT, GME) en réservent la diffusion (vérifié le "
                "17/11/2026)")


def historique_long(h: pd.DataFrame, annees=range(2019, 2026), zones=tuple(HIST_COLS)) -> pd.DataFrame:
    """Table horaire large (index heure de Paris, colonnes de HIST_COLS) → format long des jeux, 29 février retiré."""
    frames = []
    for z in zones:
        col = HIST_COLS[z]
        s = h[col]
        for y in annees:
            v = sans_29_fevrier(s[s.index.year == y])
            if len(v) != N_HOURS or v.isna().any():
                raise ValueError(f"historique {z} {y} : {len(v)} heures, {v.isna().sum()} manquantes")
            frames.append(pd.DataFrame({"scenario": "day-ahead", "zone": z, "annee": y, "meteo": str(y),
                                        "hour": np.arange(N_HOURS), "price": v.to_numpy(float)}))
    return pd.concat(frames)


def construire_historique(args) -> None:
    import sys

    sys.path.insert(0, str(ICI.parent))
    from pommes_cases.price_stats import indicators

    long = historique_long(pd.read_parquet(args.source))
    stats = []
    for (z, y), g in long.groupby(["zone", "annee"], sort=False):
        v = g.price.to_numpy(float)
        q = np.quantile(v, 1 - QUANTILES)  # monotone : du plus cher au moins cher
        stats.append({"zone": z, "annee": y, **{k: round(float(x), 3) for k, x in indicators(v).items()},
                      **{f"m{int(round(p * 100)):03d}": round(float(x), 2) for p, x in zip(QUANTILES, q)}})
    meta = {
        "titre": "Prix day-ahead observés FR et voisins, 2019-2025 (usage local, non redistribué)",
        "source": "ENTSO-E Transparency Platform (prix day-ahead, A44), dédoublonné ; heures manquantes complétées "
                  "par Energy-Charts (Fraunhofer ISE, CC BY 4.0)",
        "url": "https://transparency.entsoe.eu/",
        "licence": HIST_LICENCE,
        "meteo_defaut": None,
        "heure_0": "1er janvier 00:00, heure de Paris",
        "traitements": "année civile en heure de Paris, 29 février retiré (8 760 h) ; DE = DE-LU, IT = Italie Nord ; "
                       "pas de GB ; heures manquantes complétées par Energy-Charts.",
        "artefacts": "prix de marché : négatifs possibles (plancher -500 €/MWh), plafond d'harmonisation "
                     "européen (+4 000 puis +5 000 €/MWh) jamais atteint ici.",
    }
    ecrire_jeu(long, "historique", LOCAL, meta, HIST_DESC)
    # Les statistiques annuelles et la monotone en 101 points sont publiées (données dérivées).
    st = pd.DataFrame(stats)
    out = PUBLIC / "historique_stats.csv"
    st.to_csv(out, index=False)
    pkg_path = PUBLIC / "datapackage.json"
    pkg = json.loads(pkg_path.read_text(encoding="utf-8"))
    entry = {"name": "historique_stats", "type": "statistiques", "path": out.name, "sha256": sha256(out),
             "rows": len(st), "construit": dt.date.today().isoformat(), "script": "data/construire_prix.py",
             "titre": "Statistiques annuelles des prix day-ahead observés 2019-2025 et monotone en 101 points "
                      "(m000 = maximum, m100 = minimum)",
             "source": meta["source"], "attribution": "ENTSO-E Transparency Platform ; Energy-Charts (Fraunhofer ISE)",
             "traitements": meta["traitements"] + " Les décomptes publiés ailleurs peuvent différer (FR 2024 : "
                            "352 h négatives ici, ≈ 359 souvent citées).",
             "conditions": "statistiques dérivées, publiées sans les séries horaires : les prix day-ahead (12.1.D) ne "
                           "sont pas dans la liste des données d'ENTSO-E réutilisables librement (data/prix/README.md)"}
    pkg["resources"] = sorted([r for r in pkg["resources"] if r["name"] != entry["name"]] + [entry],
                              key=lambda r: r["name"])
    pkg_path.write_text(json.dumps(pkg, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"{out} : {len(st)} lignes")


# ------------------------------------------------------------------ ligne de commande
def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="jeu", required=True)
    p = sub.add_parser("tyndp2024")
    p.add_argument("--source", help="dossier des MMStandardOutputFile (défaut : data/brut/tyndp2024)")
    p.add_argument("--telecharger", action="store_true", help="télécharger d'abord les fichiers manquants")
    p.add_argument("--processus", type=int, default=6, help="classeurs lus en parallèle")
    p.set_defaults(f=construire_tyndp2024)
    p = sub.add_parser("tyndp2026")
    p.add_argument("--source", nargs="+", required=True, help="dossier(s) de sortie de `tyndp2026 hourly`")
    p.set_defaults(f=construire_tyndp2026)
    p = sub.add_parser("tyndp2026_no3")
    p.add_argument("--source", nargs="+", required=True, help="dossier(s) de sortie de `tyndp2026 hourly`")
    p.set_defaults(f=construire_tyndp2026_no3)
    p = sub.add_parser("etage1")
    p.add_argument("--source", required=True, help="dossier du jeu etage1-tyndp2026/2026.10.1-draft")
    p.set_defaults(f=construire_etage1)
    p = sub.add_parser("fos")
    p.add_argument("--source", required=True, help="clone du dépôt fos-sur-mer")
    p.set_defaults(f=construire_fos)
    p = sub.add_parser("historique")
    p.add_argument("--source", required=True, help="historique_horaire_fr_voisins_2019_2025.parquet")
    p.set_defaults(f=construire_historique)
    args = ap.parse_args()
    args.f(args)


if __name__ == "__main__":
    main()
