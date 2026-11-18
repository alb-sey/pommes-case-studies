"""Cas H — À quel prix du CO₂ l'industrie française change-t-elle de procédé, et qu'est-ce qui se verrouille ?

Le modèle est **pommes-industry réduit à la France** (``data/industrie/``, extrait CC BY 4.0, construit par
``data/construire_industrie.py``) : une demande annuelle de produits (acier, ciments, verre, ammoniac, méthanol,
oléfines) à servir de 2015 à 2050, au pas annuel, par ≈ 110 procédés qui achètent leur énergie et leurs matières à des
prix exogènes ; pommes choisit au moindre coût total (investissements annualisés, coûts fixes et variables, achats, CO₂)
en prévision parfaite. Pas d'équilibre offre-demande : l'industrie est preneuse des prix.

Ce que le cas change dans l'extrait, par **variante** (:class:`Variante`) :

- le **prix du CO₂** : constant à partir de 2026 (le balayage), celui du scénario qui a produit les prix de
  l'électricité, ou une trajectoire en marches (le verrouillage) ;
- les **prix de l'électricité** : les trois tarifs du modèle (continu, 50 % et 25 % d'heures les moins chères, plus
  le réseau) tirés des prix horaires d'un jeu publié (:func:`tarifs_jeu`), et le **gaz** du même scénario ;
- l'**aviation** (demandes de kérosène de ReFuelEU) : retirée par défaut, remise en variante ;
- des **investissements imposés** jusqu'à une année (:func:`investissements`) : une usine construite pour un prix
  annoncé, qui doit vivre avec le prix qui vient.

Chaque variante est une **zone** pommes, copie de la France avec ses propres prix : plusieurs variantes se résolvent
dans une seule résolution (pommes admet un prix du CO₂ par zone ; sans liaison, les zones sont indépendantes).

    import model as M
    v = [M.Variante("co2_0", co2=0), M.Variante("co2_150", co2=150)]
    res, t = M.resoudre(v)            # une résolution, ≈ 10 s
    res["series"]                     # émissions, coûts, achats d'énergie, par variante et par année
"""

from __future__ import annotations

import logging
import shutil
import sys
import tempfile
import time
import warnings
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
import pandas as pd
import yaml

ICI = Path(__file__).resolve().parent
REPO = ICI.parent
sys.path.insert(0, str(REPO))
from pommes_cases import prices  # noqa: E402
from pommes_cases._donnees import IntegrityError, resources, sha256  # noqa: E402
from pommes_cases.hypotheses import load_hypotheses  # noqa: E402

H = load_hypotheses(ICI / "hypotheses.yaml")
V = lambda k: float(H.value(k))  # noqa: E731
DONNEES = REPO / "data" / "industrie"
ZONE = "FR"
ANNEES = list(range(2015, 2051))
DEBUT = int(V("annee_debut"))  # première année des prix du cas (avant : ceux de l'extrait)
TARIFS = ("electricity", "electricity_50%_LF", "electricity_25%_LF")
JEUX = ("tyndp2026", "tyndp2024", "etage1_tyndp2026", "fos_sur_mer")
#: le gaz et le CO₂ du scénario : TYNDP 2024 pour fos-sur-mer (qui en reprend les hypothèses), TYNDP 2026 pour POMMES
SCENARIO_COMBUSTIBLES = {"tyndp2024": "tyndp2024", "fos_sur_mer": "tyndp2024", "tyndp2026": "tyndp2026",
                         "etage1_tyndp2026": "tyndp2026"}

#: produits suivis, et ce que la page en montre : ressource pommes → (fr, en)
PRODUITS = {
    "steel_primary": ("acier primaire", "primary steel"),
    "clinker": ("clinker", "clinker"),
    "melted_flat": ("verre plat (fusion)", "flat glass (melting)"),
    "melted_container": ("verre creux (fusion)", "container glass (melting)"),
    "hydrogen": ("hydrogène", "hydrogen"),
    "methanol": ("méthanol", "methanol"),
    "olefins": ("oléfines", "olefins"),
    "kiln_heat": ("chaleur du four à clinker", "clinker kiln heat"),
    "b_kerosene": ("biokérosène", "bio-kerosene"),
    "e_kerosene": ("e-kérosène", "e-kerosene"),
}
#: famille de chaque route (procédé, ou procédé:mode quand le mode change la famille)
FAMILLES = ("fossile", "captage", "hydrogène", "électrique", "biomasse", "recyclage")


def famille(techno: str, mode: str = "") -> str:
    """Famille d'une route : la lecture que fait la page (fossile, captage, hydrogène, électrique, biomasse)."""
    t = techno
    if "CCS" in t or t == "storage":
        return "captage"
    if t == "DRI_EAF":
        return "hydrogène" if mode == "mode1" else "fossile"
    if t in ("Haber_Bosch", "biogas_methanation") or "hydrogen_kiln" in t or t.startswith("hybrid_melter") \
            or t.startswith("CO2_to_MeOH"):
        return "hydrogène"
    if t in ("electrolyser", "electrowinning", "fully_electrified_plant", "eleccalciner_oxy_kiln", "DAC",
             "naphta_cracking_electrified", "methanol_to_olefins") or t.startswith("all_electric_furnace"):
        return "électrique"
    if t in ("Kiln_DRI_EAF", "bio_kerosene", "bio_e_kerosene", "bio_ATJ_kerosene", "HVO_kerosene",
             "bionaphta_making", "biogas_digester") or t.startswith("gasification") or t.startswith("biomass"):
        return "biomasse"
    if t == "solid_fuels":
        return "biomasse" if mode in ("mode2", "mode3") else "fossile"
    if t in ("EAF", "fast_carb_recycling", "municipal_wastes", "agriculture_wastes"):
        return "recyclage"
    return "fossile"


#: secteurs de la page : (fr, en)
SECTEURS = {"acier": ("acier", "steel"), "ciment": ("ciment", "cement"), "verre": ("verre", "glass"),
            "hydrogene": ("hydrogène", "hydrogen"), "ammoniac": ("ammoniac", "ammonia"),
            "methanol": ("méthanol", "methanol"), "olefines": ("oléfines", "olefins"),
            "aviation": ("aviation", "aviation"), "autres": ("autres", "other")}


def secteur(techno: str) -> str:
    """Secteur d'un procédé, pour ranger les consommations d'électricité et d'hydrogène."""
    t = techno
    if t in ("BF_BOF", "BF_BOF_CCS", "DRI_EAF", "Kiln_DRI_EAF", "EAF", "electrowinning"):
        return "acier"
    if t == "Haber_Bosch":
        return "ammoniac"
    if "MSR" in t or "MeOH" in t:
        return "methanol"
    if t.startswith(("naphta_cracking", "oxidative_coupling", "methanol_to_olefins", "oil_refining", "bionaphta")):
        return "olefines"
    if "kerosene" in t or t in ("Fischer_Tropsch",):
        return "aviation"
    if t.startswith(("SMR", "ATR", "eSMR", "pyrolysis", "gasification", "electrolyser")):
        return "hydrogene"
    if any(k in t for k in ("furnace", "melter", "TCR", "oxy_fuel_", "recuperative", "regenerative", "batch",
                            "forming")):
        return "verre"
    if any(k in t for k in ("plant", "kiln", "grinding", "BYF", "solidia", "calcined_clay", "solid_fuels",
                            "fast_carb")):
        return "ciment"
    return "autres"


# ---------------------------------------------------------------------------------------------------------------
# Prix
# ---------------------------------------------------------------------------------------------------------------

def _central(jeu: str, annee: int) -> str:
    c = prices.CENTRAL[jeu]
    return (c[annee] if isinstance(c, dict) else c)[0]


def tarifs_jeu(jeu: str) -> pd.DataFrame:
    """Les trois tarifs de gros (€/MWh, sans réseau) de chaque année du jeu, série centrale, années météo moyennées.

    Sur la courbe des 8 760 prix classés : moyenne de toutes les heures (``electricity``, fonctionnement continu), des
    50 % et des 25 % d'heures les moins chères (``electricity_50%_LF``, ``electricity_25%_LF`` : électrolyseur et
    vaporeformeur électrifié à charge partielle) ; comme ``scripts/tarifs_etage1.py`` de pommes-industry.
    """
    df = prices.read_set(jeu)
    df = df[(df.zone == ZONE) & (df.annee >= 2030)]
    lignes = []
    for annee in sorted(df.annee.unique()):
        g = df[(df.annee == annee) & (df.scenario == _central(jeu, int(annee)))]
        for meteo, s in g.groupby("meteo"):
            p = np.sort(s.price.to_numpy(float))
            n = len(p)
            lignes.append({"annee": int(annee), "meteo": meteo, "electricity": p.mean(),
                           "electricity_50%_LF": p[: n // 2].mean(), "electricity_25%_LF": p[: n // 4].mean()})
    out = pd.DataFrame(lignes)
    return out.groupby("annee")[list(TARIFS)].mean().assign(n_meteo=out.groupby("annee").meteo.nunique())


def combustibles(jeu: str, quoi: str) -> dict[int, float]:
    """Gaz (€/MWh PCI) ou CO₂ (€/t) du scénario du jeu, aux années que donne la source (``hypotheses.yaml``)."""
    s = SCENARIO_COMBUSTIBLES[jeu]
    ids = [h["id"] for _, h in H if h["id"].startswith(f"{quoi}_{s}_")]
    return {int(i.rsplit("_", 1)[1]): V(i) for i in ids}


def etaler(points: dict[int, float], ancre: tuple[int, float] | None = None) -> dict[int, float]:
    """Valeurs de ``DEBUT`` à 2050 : interpolation linéaire entre les points (et l'ancre), tenue après le dernier."""
    pts = dict(points)
    if ancre is not None:
        pts[ancre[0]] = ancre[1]
    a = sorted(pts)
    return {y: float(np.interp(y, a, [pts[k] for k in a])) for y in range(DEBUT, ANNEES[-1] + 1)}


# ---------------------------------------------------------------------------------------------------------------
# Variantes
# ---------------------------------------------------------------------------------------------------------------

@dataclass
class Variante:
    """Une copie de la France avec ses prix. ``co2`` : €/t constant à partir de ``annee_co2`` ; ``"scenario"`` : le
    CO₂ du scénario du jeu ; ``{annee: prix}`` : des marches (le prix vaut à partir de chaque année donnée)."""

    etiquette: str
    jeu: str = "tyndp2026"
    co2: float | str | dict = 0.0
    aviation: bool = False
    delta_elec: float | dict = 0.0  # €/MWh ajoutés aux trois tarifs ; {tarif: €/MWh} : un écart par tarif (boucle H ↔ L)
    figer: dict | None = None  # investissements imposés : {"conversion"|"combined": DataFrame(techno, year_inv, valeur)}
    famille: str = ""
    infos: dict = field(default_factory=dict)

    def co2_trajectoire(self, extrait: dict[int, float]) -> dict[int, float]:
        """Prix du CO₂ de chaque année 2015-2050 (avant ``annee_co2`` : ceux de l'extrait, sauf marches)."""
        out = dict(extrait)
        if isinstance(self.co2, (int, float)):
            out.update({y: float(self.co2) for y in ANNEES if y >= V("annee_co2")})
        elif self.co2 == "scenario":
            out.update(etaler(combustibles(self.jeu, "co2"), (DEBUT, extrait[DEBUT])))
        else:
            marches = sorted((int(a), float(p)) for a, p in self.co2.items())
            for y in ANNEES:
                for a, p in marches:
                    if y >= a:
                        out[y] = p
        return out

    def co2_libelle(self) -> str:
        if isinstance(self.co2, (int, float)):
            return f"{self.co2:g}"
        return "scénario" if self.co2 == "scenario" else " → ".join(f"{p:g} ({a})" for a, p in sorted(self.co2.items()))


def deltas_elec(v: Variante) -> dict[str, float]:
    """L'écart (€/MWh) ajouté à chacun des trois tarifs : le même pour un float, tarif par tarif pour un dict."""
    if isinstance(v.delta_elec, dict):
        return {r: float(v.delta_elec.get(r, 0.0)) for r in TARIFS}
    return dict.fromkeys(TARIFS, float(v.delta_elec))


def prix_variante(v: Variante, extrait_2024: dict[str, float]) -> dict[str, dict[int, float]]:
    """Prix d'achat de la variante, aux unités du modèle : électricité €/MWh (gros + réseau), gaz €/t."""
    t = tarifs_jeu(v.jeu)
    reseau, pci = V("reseau"), V("pci_methane")
    ancre = DEBUT - 1
    d = deltas_elec(v)
    out = {r: etaler({int(a): float(p) + reseau + d[r] for a, p in t[r].items()},
                     (ancre, extrait_2024[r])) for r in TARIFS}
    out["methane"] = etaler({a: g * pci for a, g in combustibles(v.jeu, "gaz").items()},
                            (ancre, extrait_2024["methane"]))
    return out


# ---------------------------------------------------------------------------------------------------------------
# Préparer et résoudre
# ---------------------------------------------------------------------------------------------------------------

def verifier_extrait() -> dict:
    """Contrôle l'empreinte de chaque fichier de ``data/industrie/`` ; renvoie les entrées du datapackage."""
    res = resources([DONNEES], "industrie")
    for r in res.values():
        if sha256(r.path) != r.sha256:
            raise IntegrityError(f"{r.path} ne correspond pas à son empreinte (data/industrie/datapackage.json)")
    return res


def _lire(nom: str) -> pd.DataFrame:
    return pd.read_csv(DONNEES / nom, sep=";", dtype=str, keep_default_na=False)


def _num(x: float) -> str:
    return repr(round(float(x), 6))


def preparer(variantes: list[Variante], dossier: Path) -> dict[str, Variante]:
    """Écrit dans ``dossier`` un jeu pommes à une zone par variante ; renvoie ``{zone: variante}``."""
    res = verifier_extrait()
    zones = {f"Z{k:02d}": v for k, v in enumerate(variantes, start=1)}
    if dossier.exists():
        shutil.rmtree(dossier)
    (dossier / "data").mkdir(parents=True)
    config = yaml.safe_load((DONNEES / "config.yaml").read_text(encoding="utf-8"))
    config["coords"]["area"]["values"] = list(zones)
    config["input"]["path"] = str(dossier / "data") + "/"
    (dossier / "config.yaml").write_text(yaml.safe_dump(config, sort_keys=False, allow_unicode=True), encoding="utf-8")

    imp = _lire("import_hourly.csv")
    p24 = {r: float(imp[(imp.resource == r) & (imp.year_op == str(DEBUT - 1))].import_price.iloc[0])
           for r in (*TARIFS, "methane")}
    co2_ext = {int(a): float(p) for a, p in _lire("carbon.csv")[["year_op", "tax"]].values}
    for r in res.values():
        if r.path.suffix != ".csv":
            continue
        df = _lire(r.path.name)
        if "area" not in df:
            df.to_csv(dossier / "data" / r.path.name, sep=";", index=False)
            continue
        morceaux = []
        for z, v in zones.items():
            d = df.copy()
            d["area"] = z
            morceaux.append(_geste(r.path.name, d, v, p24, co2_ext))
        pd.concat(morceaux, ignore_index=True).to_csv(dossier / "data" / r.path.name, sep=";", index=False)
    return zones


def _geste(nom: str, d: pd.DataFrame, v: Variante, p24: dict, co2_ext: dict) -> pd.DataFrame:
    """Ce que la variante ``v`` change dans le fichier ``nom`` (déjà recopié pour sa zone)."""
    an = d.year_op.astype(int) if "year_op" in d else None
    if nom == "carbon.csv":
        traj = v.co2_trajectoire(co2_ext)
        d["tax"] = [_num(traj[y]) for y in an]
    elif nom == "import_hourly.csv":
        for r, traj in prix_variante(v, p24).items():
            m = (d.resource == r) & (an >= DEBUT)
            d.loc[m, "import_price"] = [_num(traj[y]) for y in an[m]]
    elif nom == "demand.csv" and not v.aviation:
        d.loc[d.resource.isin(["e_kerosene", "b_kerosene"]), "demand"] = "0"
    elif nom == "conversion_operation.csv" and not v.aviation:  # plancher de Fischer-Tropsch (e-kérosène)
        d.loc[d.conversion_tech == "Fischer_Tropsch", "min_cumul_capacity"] = ""
    elif nom in ("conversion_investment.csv", "combined.csv") and v.figer:
        cle, tech = ("conversion", "conversion_tech") if nom.startswith("conversion") else ("combined", "combined_tech")
        cmin, cmax = (("min_install_capacity", "max_install_capacity") if cle == "conversion" else
                      ("power_capacity_investment_min", "power_capacity_investment_max"))
        f = v.figer[cle].set_index(["techno", "year_inv"]).valeur
        jusqua = v.figer["jusqua"]
        m = d.year_inv.astype(int) <= jusqua
        vals = [f.get((t, int(y)), 0.0) for t, y in zip(d.loc[m, tech], d.loc[m, "year_inv"])]
        d.loc[m, cmin] = [_num(x * (1 - 1e-6)) for x in vals]  # tolérance numérique : l'investissement imposé
        d.loc[m, cmax] = [_num(x * (1 + 1e-6) + 1e-3) for x in vals]
    return d


def resoudre(variantes: list[Variante], dossier: Path | None = None, solveur: str = "highs",
             options: dict | None = None) -> tuple[dict[str, pd.DataFrame], dict]:
    """Prépare, construit et résout les variantes en une résolution ; renvoie ``(tables, temps)``."""
    from linopy import LinopySemanticsWarning
    from pommes.io.build_input_dataset import build_input_parameters, read_config_file
    from pommes.model.build_model import build_model
    from pommes.model.data_validation.dataset_check import check_inputs

    warnings.filterwarnings("ignore", category=LinopySemanticsWarning)
    logging.getLogger("pommes").setLevel(logging.ERROR)
    tmp = None
    if dossier is None:
        tmp = tempfile.TemporaryDirectory(prefix="cas_H_")
        dossier = Path(tmp.name)
    try:
        t0 = time.perf_counter()
        zones = preparer(variantes, Path(dossier))
        config = read_config_file(file_path=str(Path(dossier) / "config.yaml"))
        mp = check_inputs(build_input_parameters(config))
        model = build_model(mp)
        t1 = time.perf_counter()
        opts = {"output_flag": False, **(options or {})} if solveur == "highs" else (options or {})
        statut = model.solve(solver_name=solveur, **opts)
        t2 = time.perf_counter()
        if model.termination_condition != "optimal":
            raise RuntimeError(f"résolution non optimale : {statut}")
        tables = lire_solution(model, mp, zones)
        temps = {"construction_s": round(t1 - t0, 1), "resolution_s": round(t2 - t1, 1), "variantes": len(zones),
                 "variables": int(model.nvars), "contraintes": int(model.ncons),
                 "objectif": float(model.objective.value)}
        return tables, temps
    finally:
        if tmp is not None:
            tmp.cleanup()


# ---------------------------------------------------------------------------------------------------------------
# Lire la solution
# ---------------------------------------------------------------------------------------------------------------

def _df(da, nom="valeur") -> pd.DataFrame:
    return da.to_dataframe(name=nom).reset_index()


def lire_solution(model, mp, zones: dict[str, Variante]) -> dict[str, pd.DataFrame]:
    """Trois tables longues : ``series`` (zone, annee, grandeur, valeur), ``routes`` (zone, annee, produit, techno,
    mode, famille, valeur en t/an) et ``investissements`` (zone, techno, year_inv, life_span, valeur en t/an)."""
    sol = model.solution
    s = lambda v: sol[v].sum([d for d in sol[v].dims if d not in ("area", "year_op")])  # noqa: E731
    morceaux = []
    for nom, da in {"emissions_t": s("operation_carbon_emissions"), "totex_eur": s("annualised_totex"),
                    "cout_co2_eur": s("operation_carbon_costs")}.items():
        morceaux.append(_df(da).assign(grandeur=nom))
    imp = sol.operation_net_import_import.sum("hour")
    for r in (*TARIFS, "methane", "coal", "hydrogen", "oil", "naphta", "iron_ore", "scrap_steel"):
        if r in imp.resource:
            morceaux.append(_df(imp.sel(resource=r, drop=True)).assign(grandeur=f"achat_{r}"))
    series = pd.concat(morceaux, ignore_index=True).rename(columns={"area": "zone", "year_op": "annee"})

    # production de chaque produit par route ; consommation d'électricité et d'hydrogène par procédé
    conv = sol.operation_conversion_net_generation.sum("hour")
    lignes = []
    for r in PRODUITS:
        if r in conv.resource:
            d = _df(conv.sel(resource=r, drop=True)).rename(columns={"conversion_tech": "techno"})
            lignes.append(d[d.valeur > 1e-3].assign(produit=r, mode=""))
    puis = sol.operation_combined_power.sum("hour")
    fac = mp.combined_factor
    for r in PRODUITS:
        if r not in fac.resource:
            continue
        prod = puis * fac.sel(resource=r, drop=True).fillna(0)
        d = _df(prod).rename(columns={"combined_tech": "techno"})
        lignes.append(d[d.valeur > 1e-3].assign(produit=r))
    conso = []
    for r in (*TARIFS, "hydrogen"):
        if r in conv.resource:
            d = _df(-conv.sel(resource=r, drop=True)).rename(columns={"conversion_tech": "techno"})
            conso.append(d[d.valeur > 1e-3].assign(produit=f"conso_{r}", mode=""))
        if r in fac.resource:
            d = _df(-(puis * fac.sel(resource=r, drop=True).fillna(0))).rename(columns={"combined_tech": "techno"})
            conso.append(d[d.valeur > 1e-3].assign(produit=f"conso_{r}"))
    routes = pd.concat(lignes + conso, ignore_index=True).rename(columns={"area": "zone", "year_op": "annee"})
    routes["famille"] = [famille(t, m) for t, m in zip(routes.techno, routes["mode"])]
    routes = routes.groupby(["zone", "annee", "produit", "techno", "mode", "famille"], as_index=False).valeur.sum()

    inv = []
    for var, tech, vie in (("planning_conversion_power_capacity", "conversion_tech", "conversion_life_span"),
                           ("planning_combined_power_capacity", "combined_tech", "combined_life_span")):
        da = sol[var].sum("year_dec")
        d = _df(da).rename(columns={tech: "techno"})
        d = d[d.valeur > 1e-3]
        ls = _df(mp[vie], "life_span").rename(columns={tech: "techno"})
        ls = ls.drop(columns=[c for c in ls.columns if c not in ("area", "techno", "year_inv", "life_span")])
        d = d.merge(ls, on=[c for c in ("area", "techno", "year_inv") if c in ls.columns], how="left")
        inv.append(d.assign(type="conversion" if "conversion" in var else "combined"))
    invest = pd.concat(inv, ignore_index=True).rename(columns={"area": "zone"})

    infos = pd.DataFrame([{"zone": z, "etiquette": v.etiquette, "jeu": v.jeu, "co2": v.co2_libelle(),
                           "co2_num": float(v.co2) if isinstance(v.co2, (int, float)) else None,
                           "aviation": v.aviation, "delta_elec": deltas_elec(v)["electricity"],
                           "delta_elec_50": deltas_elec(v)["electricity_50%_LF"],
                           "delta_elec_25": deltas_elec(v)["electricity_25%_LF"], "famille": v.famille,
                           "fige_jusqua": (v.figer or {}).get("jusqua"), **v.infos} for z, v in zones.items()])
    return {"variantes": infos, "series": series, "routes": routes, "investissements": invest}


def investissements(tables: dict[str, pd.DataFrame], etiquette: str, jusqua: int) -> dict:
    """Les investissements de la variante ``etiquette`` jusqu'à ``jusqua`` inclus, prêts pour ``Variante.figer``."""
    z = tables["variantes"].set_index("etiquette").zone[etiquette]
    inv = tables["investissements"]
    inv = inv[(inv.zone == z) & (inv.year_inv <= jusqua)]
    return {"jusqua": jusqua, **{t: inv[inv.type == t][["techno", "year_inv", "valeur"]].reset_index(drop=True)
                                 for t in ("conversion", "combined")}}


def en_service(invest: pd.DataFrame, annee: int) -> pd.DataFrame:
    """Capacité encore en service en ``annee`` (t/an), par zone, procédé et année de construction."""
    i = invest.copy()
    vivant = (i.year_inv <= annee) & (i.year_inv + i.life_span > annee)
    return i[vivant]
