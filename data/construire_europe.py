"""Construit ``data/europe/`` : la France et ses six voisins du TYNDP 2026 NT+, pour un modèle multi-nœuds (cas F).

Sept zones : FR, BE, CH, DE, ES, IT (zone Nord, ``ITN1``) et GB (``UK00``), chacune avec ses prosommateurs
(``XX00RETE``). Quatre fichiers, inscrits dans ``data/europe/datapackage.json`` (source, licence, SHA-256) ; le lecteur
est ``pommes_cases.europe`` :

- ``eu_horaire.parquet`` : pour 2030, 2035 et 2040, les trois scénarios météo (WS) publiés de chaque année et chaque
  zone, les séries horaires des sorties du modèle de marché du TYNDP 2026 NT+ : demande native, recharge nette des VE,
  pompes à chaleur, productions prises telles quelles (fil de l'eau, autres EnR et non EnR, solaire à concentration,
  bioénergies, EnR dédiées à l'hydrogène qui revendent leur surplus), **solde des échanges avec l'extérieur des sept
  zones** (y compris les parcs en mer raccordés à part), et, pour contrôle, électrolyse, thermique, défaillance et
  écrêtement (le coût marginal est celui du jeu de prix ``tyndp2026`` de ``data/prix``) ;
- ``eu_hebdo.parquet`` : production nucléaire maximale et énergie des lacs de chaque semaine (disponibilité du
  nucléaire et budget hebdomadaire des lacs) ;
- ``eu_flux.parquet`` : les flux horaires entre les sept zones (MW, > 0 dans le sens de la colonne ``A>B``) ;
- ``eu_parc.parquet`` : par année et par zone, capacités installées, centrales thermiques une par une (rendement,
  facteur d'émission, coût variable, combustible), réservoirs des STEP, batteries, effacements par bande de prix,
  électrolyseurs et leur courbe de demande (tranches de capacité et seuil de prix, lues dans les sorties) ; pour l'Europe (zone ``EU``), prix des combustibles et du CO₂ et capacités d'échange entre les sept
  zones (flux extrêmes des sorties sur les 3 WS, comme ``data/systeme``).

Sources (ENTSO-E & ENTSOG, TYNDP 2026 Scenarios, version provisoire du 10/06/2026, CC BY 4.0) lues dans
``Code/Data/Data_TYNDP2026`` : sorties horaires converties par ``tyndp2026 hourly``, PEMMDB et CommonData convertis par
``tyndp2026 pemmdb`` et ``tyndp2026 fuels`` (paquet public https://git.persee.minesparis.psl.eu/energy-alternatives/tyndp2026).

    python data/construire_europe.py                      # depuis Code/Data/Data_TYNDP2026
    python data/construire_europe.py --data <dossier>     # autre emplacement du paquet TYNDP 2026
"""

from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import re
from pathlib import Path

import numpy as np
import pandas as pd

ICI = Path(__file__).resolve().parent
SORTIE = ICI / "europe"
N_HOURS = 8760
DATA = Path.home() / "Documents" / "Code" / "Data" / "Data_TYNDP2026"
ANNEES = (2030, 2035, 2040)
WS_PUBLIES = {2030: ("WS003", "WS021", "WS029"), 2035: ("WS032", "WS037", "WS059"), 2040: ("WS065", "WS071", "WS077")}
SOURCE = "ENTSO-E & ENTSOG, TYNDP 2026 Scenarios, National Trends + (version provisoire du 10/06/2026)"
LICENCE = "CC-BY-4.0"
ATTRIBUTION = "« TYNDP 2026 Scenarios », ENTSO-E & ENTSOG (version provisoire, juin 2026), CC BY 4.0"
URL = "https://2026.entsos-tyndp-scenarios.eu/download/"

# zone du dépôt → (fichier pays des sorties, nœuds du TYNDP qui la forment, nœud principal)
ZONES = {
    "FR": ("FR", ("FR00", "FR00RETE"), "FR00"),
    "BE": ("BE", ("BE00", "BE00RETE"), "BE00"),
    "CH": ("CH", ("CH00", "CH00RETE"), "CH00"),
    "DE": ("DE", ("DE00", "DE00RETE"), "DE00"),
    "ES": ("ES", ("ES00", "ES00RETE"), "ES00"),
    "IT": ("IT", ("ITN1", "ITN1RETE"), "ITN1"),
    "GB": ("UK", ("UK00",), "UK00"),
}

# Séries horaires gardées : nom → catégories (début du libellé) dont les séries s'additionnent sur les nœuds de la zone ;
# un nom préfixé de « - » se soustrait.
SERIES = {
    "demande": ["Native Demand", "Fixed Demand"],   # « Fixed Demand » : nulle, sauf en Suisse (PV en toiture, < 0)
    "ve": ["EV charge", "-EV discharge"],
    "pac": ["CH4 Heat Pump (load)", "H2 Heat Pump (load)"],
    "fixe": ["Run-of-River", "Pondage", "Others renewable", "Others non-renewable", "Solar CSP", "Gas biofuel",
             "Hard Coal biofuel", "SRES Onshore Wind", "SRES Solar PV", "SRES Offshore Wind", "Adequacy Units",
             "Elec Adequacy Units"],
    "nucleaire": ["Nuclear"],
    "lac": ["Reservoir"],
    "electrolyse": ["Electrolyzers to H2"],
    "thermique": ["Gas CCGT", "Gas OCGT", "Gas conventional", "Hard coal", "Lignite", "Light oil", "Heavy oil",
                  "Hydrogen CCGT", "Hydrogen OCGT", "Hydrogen Fuel cell"],
    "defaillance": ["Energy Not Served"],
    "ecretement": ["RES curtailment"],
}
# Centrales pilotables, une par élément installé : libellé → (combustible du CommonData, type, clé du prix du combustible)
THERMIQUE = [
    (r"^Gas (CCGT .*|OCGT .*|conventional .*)$", "Gas", "gaz"),
    (r"^Hard coal (.*)$", "Hard coal", "houille"),
    (r"^Lignite (.*)$", "Lignite", "lignite"),
    (r"^Heavy oil (.*)$", "Heavy oil", "fioul_lourd"),
    (r"^Light oil$", "Light oil", "fioul"),
    (r"^Hydrogen (CCGT|OCGT|Fuel cell)$", "Hydrogen", "hydrogene"),
]
COMBUSTIBLES = {"gaz": "Natural Gas", "houille": "Hard coal", "lignite": "Lignite G2", "fioul_lourd": "Heavy oil",
                "fioul": "Light oil", "hydrogene": "Hydrogen", "nucleaire": "Nuclear"}
# Capacités (onglet « installed » des sorties) : nom → éléments, sur le nœud principal (sauf mention)
CAPACITES = {
    "nucleaire": ["Nuclear"],
    "pv": ["Solar (Photovoltaic)"],                  # nœud principal : PV au sol
    "eolien_terrestre": ["Wind Onshore"],
    "eolien_mer": ["Wind Offshore"],                 # raccordé au nœud principal (les parcs des nœuds « _OFF » sont des échanges)
    "lac": ["Reservoir"],
    "step": ["Pump Storage - Open Loop (turbine)", "Pump Storage - Closed Loop (turbine)"],
    "step_pompe": ["Pump Storage - Open Loop (pump)", "Pump Storage - Closed Loop (pump)"],
    "electrolyse": ["Electrolyzers P2G"],
}


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def _cat(category: str) -> str:
    return re.sub(r" \[.*", "", category)


def horaire(data: Path) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    rows, flux = [], []
    noeud_zone = {n: z for z, (_, ns, _) in ZONES.items() for n in ns}
    for ty in ANNEES:
        cat = pd.read_parquet(data / "output" / "hourly" / f"series_TY{ty}.parquet")
        for ws in WS_PUBLIES[ty]:
            f_ws = {}
            for z, (pays, noeuds, principal) in ZONES.items():
                v = pd.read_parquet(data / "output" / "hourly" / "values" / f"TY{ty}" / ws / f"{pays}.parquet")
                if len(v) != N_HOURS:
                    raise ValueError(f"TY{ty} {ws} {pays} : {len(v)} heures")
                c = cat[(cat.ws == ws) & (cat.country == pays)]
                e = c[c.sheet.isin(("E-Market", "Prosumer")) & c.zone.isin(noeuds)].assign(cat2=lambda d: d.category.map(_cat))
                ligne = {"annee": ty, "meteo": ws, "zone": z, "hour": np.arange(N_HOURS)}
                for nom, cats in SERIES.items():
                    total = np.zeros(N_HOURS)
                    for k in cats:
                        signe, k = (-1, k[1:]) if k.startswith("-") else (1, k)
                        for s in e[e.cat2.str.startswith(k)].series:
                            total += signe * v[str(s)].to_numpy(float)
                    ligne[nom] = total
                m = c[c.category.str.startswith("Marginal Cost") & (c.zone == principal)]
                ligne["prix"] = v[str(m.series.iloc[0])].to_numpy(float)
                # Échanges : chaque liaison une fois ; > 0 quand la zone exporte
                x = c[(c.sheet == "Exchanges") & c.category.str.startswith("E-Market")].drop_duplicates("element")
                ext = np.zeros(N_HOURS)
                for _, r in x.iterrows():
                    a, b = r.element.split("-")
                    if (a in noeuds) == (b in noeuds):
                        continue
                    sens, autre = (1, b) if a in noeuds else (-1, a)
                    f = sens * v[str(r.series)].to_numpy(float)
                    za = noeud_zone.get(autre)
                    if za is None:
                        ext += f
                    else:
                        f_ws[(z, za)] = f_ws.get((z, za), 0) + f
                ligne["export_ext"] = ext
                # contrôle : le bilan se referme heure par heure
                gen = sum(v[str(s)].to_numpy(float) for s in e[e.gen_load == "Generation"].series)
                load = sum(v[str(s)].to_numpy(float) for s in e[e.gen_load == "Load"].series)
                exp_tot = ext + sum(f for (a, _), f in f_ws.items() if a == z)
                ecart = np.abs(gen + ligne["defaillance"] - load - exp_tot).max()
                if ecart > 1.0:
                    raise ValueError(f"TY{ty} {ws} {z} : bilan horaire non refermé (écart {ecart:.0f} MW)")
                rows.append(pd.DataFrame(ligne))
            # flux entre zones : une colonne par couple (ordre alphabétique), contrôle de l'antisymétrie
            d = {"annee": ty, "meteo": ws, "hour": np.arange(N_HOURS)}
            for (a, b), f in sorted(f_ws.items()):
                if a < b:
                    if np.abs(f + f_ws[(b, a)]).max() > 1.0:
                        raise ValueError(f"TY{ty} {ws} : flux {a}>{b} incohérent entre les deux fichiers pays")
                    d[f"{a}>{b}"] = f
            flux.append(pd.DataFrame(d))
    h = pd.concat(rows, ignore_index=True)
    fl = pd.concat(flux, ignore_index=True).fillna(0.0)
    courbe = courbe_electrolyse(h, data)
    # Nucléaire et lacs : seules comptent leurs valeurs hebdomadaires (semaines de 168 h, la 53e d'un jour)
    sem = h.hour // 168
    hebdo = (h.assign(semaine=sem).groupby(["annee", "meteo", "zone", "semaine"])
             .agg(nucleaire_max=("nucleaire", "max"), lac_mwh=("lac", "sum")).reset_index())
    # Le prix (coût marginal) est celui de data/prix (jeu tyndp2026, identique à 0,005 €/MWh près) : non répété ici
    h = h.drop(columns=["nucleaire", "lac", "prix"])
    for df in (h, fl, hebdo):
        df["annee"] = df["annee"].astype("int16")
        for c in df.columns:
            if c in ("hour", "semaine"):
                df[c] = df[c].astype("int16")
            elif c not in ("annee", "meteo", "zone"):
                df[c] = df[c].round(0).astype("float32")
    return h, fl, hebdo, courbe


# Seuils des tranches d'électrolyseurs (€/MWh d'électricité) : bornes hautes des classes de prix
SEUILS_ELECTROLYSE = (10.0, 20.0, 30.0, 40.0, 50.0, 60.0, 80.0, 100.0)


def courbe_electrolyse(h: pd.DataFrame, data: Path) -> pd.DataFrame:
    """La demande des électrolyseurs de chaque zone en fonction du prix, lue dans les sorties du TYNDP.

    Le TYNDP valorise l'hydrogène heure par heure (réseau et stockage d'hydrogène) : ses électrolyseurs tournent
    presque à plein sous 40 €/MWh, à moitié entre 40 et 80, plus au-delà. Un modèle qui donne à l'hydrogène une
    valeur unique fait un plateau de prix à ``valeur × rendement`` dès que les électrolyseurs sont marginaux. On
    garde donc la courbe : taux d'utilisation moyen par classe de prix (3 WS réunis), rendu décroissant, puis découpé
    en tranches de capacité ``part`` qui consomment quand le prix est sous ``seuil``. La part qui tourne au-delà de
    100 €/MWh est une tranche sans seuil (``seuil`` = 3 000, la défaillance).
    """
    rows = []
    bornes = (-np.inf,) + SEUILS_ELECTROLYSE + (np.inf,)
    for ty in ANNEES:
        inst = pd.read_parquet(data / "output" / "hourly" / f"installed_TY{ty}.parquet")
        inst = inst[inst.ws == WS_PUBLIES[ty][0]]
        for z, (_, _, principal) in ZONES.items():
            cap = inst[(inst.zone == principal) & (inst["item"] == "Electrolyzers P2G")]["value"].sum() * 1000
            if cap <= 0:
                continue
            x = h[(h.annee == ty) & (h.zone == z)]
            u, prix = (x.electrolyse / cap).clip(0, 1).to_numpy(), x.prix.to_numpy()
            classe = np.digitize(prix, bornes[1:-1], right=True)
            moy = np.array([u[classe == k].mean() if (classe == k).any() else np.nan for k in range(len(bornes) - 1)])
            moy = pd.Series(moy).ffill().bfill().cummin().to_numpy()   # décroissante avec le prix
            parts = np.append(moy[:-1] - moy[1:], moy[-1])
            seuils = SEUILS_ELECTROLYSE + (3000.0,)
            for k, (part, seuil) in enumerate(zip(parts, seuils), start=1):
                if part > 1e-3:
                    rows.append({"annee": ty, "zone": z, "seuil": seuil, "part": round(float(part), 4)})
    return pd.DataFrame(rows)


def parc(data: Path, flux: pd.DataFrame, courbe: pd.DataFrame) -> pd.DataFrame:
    rows = []

    def add(annee, zone, cle, valeur, unite, source):
        rows.append({"annee": annee, "zone": zone, "cle": cle, "valeur": float(valeur), "unite": unite, "source": source})

    fuels = pd.read_parquet(data / "output" / "fuels.parquet")
    common = pd.read_parquet(data / "output" / "commondata.parquet")
    src_inst = "sorties horaires du TYNDP 2026 NT+, capacités installées (installed_TY)"
    for ty in ANNEES:
        inst = pd.read_parquet(data / "output" / "hourly" / f"installed_TY{ty}.parquet")
        inst = inst[inst.ws == WS_PUBLIES[ty][0]]
        cap = pd.read_parquet(data / "output" / "pemmdb" / f"TY{ty}" / "capacities.parquet")
        dsr = pd.read_parquet(data / "output" / "pemmdb" / f"TY{ty}" / "dsr.parquet")
        ely = pd.read_parquet(data / "output" / "pemmdb" / f"TY{ty}" / "electrolyser.parquet")
        for z, (_, noeuds, principal) in ZONES.items():
            i = inst[inst.zone.isin(noeuds)]
            ip = inst[inst.zone == principal]
            for nom, items in CAPACITES.items():
                add(ty, z, f"capacite_{nom}", ip[ip["item"].isin(items)]["value"].sum() * 1000, "MW", src_inst)
            rete = [n for n in noeuds if n.endswith("RETE")]
            add(ty, z, "capacite_pv_toiture", inst[inst.zone.isin(rete) & (inst["item"] == "Solar (Photovoltaic)")]["value"].sum()
                * 1000, "MW", src_inst + " (nœud des prosommateurs)")
            add(ty, z, "capacite_batterie", i[i["item"] == "Li-Ion Battery Capacity"]["value"].sum() * 1000, "MW", src_inst)
            add(ty, z, "capacite_batterie_gwh", i[i["item"] == "Li-Ion Battery Volume"]["value"].sum() * 1000, "MWh", src_inst)
            for it, mw in ip.groupby("item")["value"].sum().items():
                for motif, fuel, comb in THERMIQUE:
                    mt = re.match(motif, it)
                    if mt is None or mw <= 0:
                        continue
                    typ = "-" if fuel == "Light oil" else mt.group(1)
                    r = common[(common.fuel == fuel) & (common["type"] == typ)]
                    if r.empty:
                        raise KeyError(f"CommonData : pas de ligne ({fuel}, {typ}) pour « {it} »")
                    r = r.iloc[0]
                    slug = re.sub(r"[^a-z0-9]+", "_", it.lower()).strip("_")
                    add(ty, z, f"th:{slug}:mw", mw * 1000, "MW", src_inst)
                    add(ty, z, f"th:{slug}:rendement", r.efficiency, "MWh élec/MWh PCI", "PEMMDB_CommonData.xlsx")
                    add(ty, z, f"th:{slug}:co2", r.co2_kg_per_gj * 3.6 / 1000, "t/MWh PCI", "PEMMDB_CommonData.xlsx")
                    add(ty, z, f"th:{slug}:variable", r.vom_eur_per_mwh, "€/MWh élec", "PEMMDB_CommonData.xlsx")
                    add(ty, z, f"th:{slug}:combustible:{comb}", 1, "-", "PEMMDB_CommonData.xlsx")
            c = cap[cap.node == principal]
            step = c[c["item"].str.contains("Pump Storage") & c["item"].str.contains("reservoir capacity")]
            add(ty, z, "energie_step", step.value_mw.sum(), "MWh", "PEMMDB du TYNDP 2026, onglet Hydro (réservoirs des STEP)")
            lac = c[c["item"] == "Reservoir - Total reservoir capacity"]
            add(ty, z, "energie_lac", lac.value_mw.sum(), "MWh", "PEMMDB du TYNDP 2026, onglet Hydro")
            d = dsr[(dsr.node.isin(noeuds)) & (dsr.capacity_mw > 0)].sort_values("price_eur_per_mwh")
            for k, (_, r) in enumerate(d.iterrows(), start=1):
                add(ty, z, f"dsr:{k}:mw", r.capacity_mw, "MW", "PEMMDB du TYNDP 2026, effacements (DSR), bande de prix")
                add(ty, z, f"dsr:{k}:prix", r.price_eur_per_mwh, "€/MWh", "PEMMDB du TYNDP 2026, effacements (DSR), bande de prix")
            e = ely[(ely.node == principal) & (ely.capacity_mw > 0) & ely["type"].str.contains("e-market")]
            add(ty, z, "rendement_electrolyse", (e.efficiency * e.capacity_mw).sum() / e.capacity_mw.sum() if len(e) else 0.7,
                "MWh H2/MWh", "PEMMDB du TYNDP 2026, électrolyseurs raccordés au marché")
        src_c = ("sorties horaires du TYNDP 2026 NT+ (3 WS) : taux d'utilisation des électrolyseurs par classe de "
                 "prix, rendu décroissant (construire_europe.courbe_electrolyse)")
        for z, c in courbe[courbe.annee == ty].groupby("zone"):
            for k, r in enumerate(c.itertuples(), start=1):
                add(ty, z, f"ely:{k}:part", r.part, "part de la capacité", src_c)
                add(ty, z, f"ely:{k}:seuil", r.seuil, "€/MWh élec", src_c)
        f = fuels[fuels.ty == ty]
        for nom, fuel in COMBUSTIBLES.items():
            add(ty, "EU", f"prix_{nom}", f[f.fuel == fuel].eur_per_mwh.iloc[0], "€/MWh PCI", "TYNDP2026Scenarios_Fuel_CO2_Prices.xlsx")
        add(ty, "EU", "prix_co2", f[f.fuel == "CO2 price"].value.iloc[0], "€/t", "TYNDP2026Scenarios_Fuel_CO2_Prices.xlsx")
        n = common[common.fuel == "Nuclear"].iloc[0]
        add(ty, "EU", "rendement_nucleaire", n.efficiency, "MWh élec/MWh", "PEMMDB_CommonData.xlsx")
        add(ty, "EU", "variable_nucleaire", n.vom_eur_per_mwh, "€/MWh élec", "PEMMDB_CommonData.xlsx")
        # Capacités d'échange entre les sept zones : flux extrêmes sur les 3 WS, dans chaque sens
        fl = flux[flux.annee == ty]
        for col in [c for c in fl.columns if ">" in c]:
            a, b = col.split(">")
            x = fl[col].to_numpy(float)
            if np.abs(x).max() <= 0:
                continue
            src = "sorties horaires du TYNDP 2026 NT+, flux maximal (3 WS)"
            add(ty, "EU", f"ntc_{a}_{b}", max(x.max(), 0), "MW", src)
            add(ty, "EU", f"ntc_{b}_{a}", max(-x.min(), 0), "MW", src)
    return pd.DataFrame(rows)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--data", type=Path, default=DATA, help="dossier Data_TYNDP2026 (input/ et output/)")
    a = ap.parse_args()
    SORTIE.mkdir(parents=True, exist_ok=True)
    h, fl, hebdo, courbe = horaire(a.data)
    p_h, p_f, p_p = SORTIE / "eu_horaire.parquet", SORTIE / "eu_flux.parquet", SORTIE / "eu_parc.parquet"
    p_w = SORTIE / "eu_hebdo.parquet"
    h.to_parquet(p_h, index=False, compression="zstd", compression_level=19)
    fl.to_parquet(p_f, index=False, compression="zstd", compression_level=19)
    hebdo.to_parquet(p_w, index=False, compression="zstd", compression_level=19)
    parc(a.data, fl, courbe).to_parquet(p_p, index=False)
    commun = {"source": SOURCE, "url": URL, "licence": LICENCE, "attribution": ATTRIBUTION,
              "construit": dt.date.today().isoformat(), "script": "data/construire_europe.py"}
    zones = {z: list(n) for z, (_, n, _) in ZONES.items()}
    pkg = {
        "name": "pommes-case-studies-europe",
        "description": "La France et ses six voisins (BE, CH, DE, ES, IT Nord, GB) du TYNDP 2026 NT+ : séries horaires, "
                       "flux, parc, pour un modèle multi-nœuds (cas F). Lecteur : pommes_cases/europe.py.",
        "resources": [
            {"name": "eu_horaire", "type": "europe", "path": p_h.name, "sha256": sha256(p_h), "rows": len(h),
             "titre": "Séries horaires des sept zones, modèle de marché du TYNDP 2026 NT+ (MW ; prix en €/MWh)",
             "colonnes": {k: v for k, v in SERIES.items() if k not in ("nucleaire", "lac")}
                         | {"export_ext": "solde des échanges avec les nœuds hors des sept zones (> 0 : export)"},
             "zones": zones, "meteo": {str(k): list(v) for k, v in WS_PUBLIES.items()}, **commun},
            {"name": "eu_hebdo", "type": "europe", "path": p_w.name, "sha256": sha256(p_w), "rows": len(hebdo),
             "titre": "Production nucléaire maximale (MW) et énergie des lacs (MWh) de chaque semaine de 168 h, par zone et WS",
             **commun},
            {"name": "eu_flux", "type": "europe", "path": p_f.name, "sha256": sha256(p_f), "rows": len(fl),
             "titre": "Flux horaires entre les sept zones (MW, > 0 de A vers B)", **commun},
            {"name": "eu_parc", "type": "europe", "path": p_p.name, "sha256": sha256(p_p),
             "titre": "Parc des sept zones (capacités, centrales, STEP, batteries, effacements, électrolyseurs), prix des "
                      "combustibles et du CO₂, capacités d'échange, TYNDP 2026 NT+", **commun},
        ],
    }
    (SORTIE / "datapackage.json").write_text(json.dumps(pkg, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    for p in (p_h, p_w, p_f, p_p):
        print(f"{p} : {p.stat().st_size / 1e6:.2f} Mo")


if __name__ == "__main__":
    main()
