"""Le contrôle après la cellule : les valeurs laissées au défaut de pommes_craft qui pèsent sur le résultat.

``controler(m)`` lit un modèle pommes_craft construit (et, s'il est résolu, son coût total) et renvoie des phrases en
français, une par chose à regarder : un investissement annualisé sans intérêt (``finance_rate`` à 0), une durée de vie
laissée à 5 ans, un composant sans aucun coût, un délestage gratuit, un import gratuit, un coût total nul. Il ne
bloque rien et n'appelle aucun modèle de langage : c'est du Python local, quelques millisecondes.

Il ne distingue pas « laissé au défaut » de « écrit égal au défaut » : il signale des valeurs qui pèsent, pas une
provenance. Les règles reprennent celles de pommes-assistant sur un StudySpec (``spec/rules.py`` :
``check_rate_default_zero``, ``check_craft_defaults``, ``check_load_shedding``), lues ici directement en mémoire.

``inventaire(espace)`` décrit les modèles d'un espace de noms (celui du noyau) pour le banc d'essai.
"""

from __future__ import annotations

import inspect
import math
from typing import Any

#: le taux sourcé que l'aide propose (TYNDP 2024, finance_rate)
TAUX_SOURCE = 0.04
#: les classes qui investissent, et leurs coûts d'investissement
_INVEST = {"ConversionTechnology": ("invest_cost",),
           "StorageTechnology": ("invest_cost_power", "invest_cost_energy")}
_FLUX = ("factor", "factor_in", "factor_out", "factor_keep")
_HORS_ZONE = ("EconomicHypothesis", "TimeStepManager", "Area", "Link")


def defauts_de_classe(cls: type) -> dict[str, Any]:
    """Les valeurs que craft applique aux attributs non écrits (signature de ``__init__``), comme
    ``_craft_defaults`` de pommes-assistant."""
    params = inspect.signature(cls.__init__).parameters
    return {attr: params[attr].default for attr in getattr(cls, "attr_index_dict", {})
            if attr in params and params[attr].default is not inspect.Parameter.empty}


def valeur(comp: Any, attr: str) -> list[float]:
    """Les valeurs numériques distinctes d'un attribut d'un composant (vide si absent ou NaN)."""
    v = getattr(comp, attr, None)
    if v is None or isinstance(v, bool):
        return []
    if isinstance(v, (int, float)):
        return [] if (isinstance(v, float) and math.isnan(v)) else [float(v)]
    if isinstance(v, dict):
        return sorted({float(x) for x in v.values() if isinstance(x, (int, float)) and not math.isnan(x)})
    if hasattr(v, "columns") and attr in v.columns:
        serie = v[attr]
        try:
            xs = [x for x in serie.unique().to_list() if x is not None]
        except Exception:                  # pragma: no cover - type non numérique
            return []
        out = set()
        for x in xs:
            if isinstance(x, bool):
                continue
            try:
                f = float(x)
            except (TypeError, ValueError):
                continue
            if not math.isnan(f):
                out.add(f)
        return sorted(out)
    return []


def _max(comp: Any, attr: str) -> float | None:
    xs = valeur(comp, attr)
    return max(xs) if xs else None


def _est(xs: list[float], x: float) -> bool:
    """Vrai si l'attribut vaut partout x."""
    return bool(xs) and all(abs(v - x) < 1e-12 for v in xs)


def _ressources(comp: Any) -> set[str]:
    """Les ressources qu'un composant consomme, produit ou sert."""
    res = set()
    r = getattr(comp, "resource", None)
    if isinstance(r, str):
        res.add(r)
    for attr in _FLUX:
        v = getattr(comp, attr, None)
        if isinstance(v, dict):
            res |= {str(k) for k in v}
        elif hasattr(v, "columns") and "resource" in v.columns:
            res |= {str(x) for x in v["resource"].unique().to_list() if x is not None}
    return res


def _zones(m: Any) -> dict[str, dict[str, Any]]:
    """{zone: {nom: composant}} d'un modèle craft (``m.areas`` est un dictionnaire, ``area.components`` aussi)."""
    areas = getattr(m, "areas", None) or {}
    if isinstance(areas, dict):
        return {str(nom): dict(getattr(a, "components", {}) or {}) for nom, a in areas.items()}
    return {str(a.name): dict(getattr(a, "components", {}) or {}) for a in areas}


def _cout_total(m: Any) -> float | None:
    lp = getattr(m, "linopy_model", None)
    try:
        return float(lp.objective.value) if lp is not None else None
    except Exception:
        return None


def controler(m: Any) -> list[str]:
    """Les phrases du contrôle pour un modèle pommes_craft construit (résolu ou non)."""
    avis: list[str] = []
    zones = _zones(m)
    for zone, comps in zones.items():
        servies: set[str] = set()
        delestages: dict[str, Any] = {}
        imports: dict[str, Any] = {}
        for nom, c in comps.items():
            cls = type(c).__name__
            if cls in _HORS_ZONE:
                continue
            if cls == "LoadShedding":
                for r in _ressources(c):
                    delestages[r] = c
                continue
            if cls == "NetImport":
                for r in _ressources(c):
                    imports[r] = c
                continue
            servies |= _ressources(c)
            avis += _avis_composant(nom, c, cls)
        for r in sorted(servies):
            if r not in delestages:
                avis.append(f"Aucun délestage n'est écrit pour « {r} » dans la zone {zone} : pommes en ajoute un "
                            f"gratuit et illimité, et le modèle peut couper toute la demande pour 0 € (le piège de "
                            f"l'étape 5 du premier modèle). Ajoutez LoadShedding(name=…, resource=\"{r}\", "
                            f"max_capacity=0.0), ou un coût de défaillance en €/MWh.")
            else:
                d = delestages[r]
                if _est(valeur(d, "cost"), 0.0) and not _est(valeur(d, "max_capacity"), 0.0):
                    avis.append(f"Le délestage « {d.name} » coûte 0 €/MWh sans plafond : couper la demande est "
                                f"gratuit. Donnez-lui un coût, ou max_capacity=0.0 pour l'interdire.")
        for r, ni in imports.items():
            prix = valeur(ni, "import_price")
            if _est(prix, 0.0):
                avis.append(f"Le réseau « {ni.name} » vend « {r} » à 0 €/MWh : import_price n'a pas été renseigné, "
                            f"la zone s'alimente gratuitement.")
            if any(x != 0.0 for x in valeur(ni, "export_price")) and _est(valeur(ni, "max_yearly_energy_export"), 0.0):
                avis.append(f"Le réseau « {ni.name} » a un prix d'export mais max_yearly_energy_export=0 : il ne rachète "
                            f"rien, la zone ne vend pas. Pour vendre, donnez un plafond annuel d'export en MWh.")
        if imports:
            for r in sorted(servies - set(imports)):
                avis.append(f"La ressource « {r} » n'a pas de NetImport dans la zone {zone} alors qu'une autre en a "
                            f"un : en pommes 0.11, elle s'importe alors gratuitement. Ajoutez-lui un NetImport, ou "
                            f"vérifiez que c'est voulu.")
    cout = _cout_total(m)
    if cout is not None and abs(cout) < 1e-6 and zones:
        avis.append("Le coût total vaut 0 € : un modèle qui ne coûte rien doit faire chercher le piège (délestage "
                    "gratuit, demande nulle, import à prix nul).")
    return avis


def _avis_composant(nom: str, c: Any, cls: str) -> list[str]:
    avis: list[str] = []
    defauts = defauts_de_classe(type(c))
    if cls in _INVEST:
        invest = [x for a in _INVEST[cls] for x in valeur(c, a)]
        investit = any(x > 0 for x in invest)
        taux = valeur(c, "finance_rate")
        if investit and _est(taux, 0.0):
            avis.append(f"« {nom} » est annualisé sans intérêt : finance_rate vaut 0 (le défaut de pommes_craft). "
                        f"L'annuité est sous-estimée et la capacité construite surestimée. Écrivez "
                        f"finance_rate={TAUX_SOURCE} (taux du TYNDP 2024) si cet investissement est financé.")
        duree = valeur(c, "life_span")
        if investit and _est(duree, float(defauts.get("life_span", 5))):
            avis.append(f"« {nom} » a une durée de vie de {int(duree[0])} ans, le défaut de pommes_craft : "
                        f"l'investissement est remboursé sur {int(duree[0])} ans. Écrivez la durée de vie sourcée "
                        f"(au plus l'horizon du modèle).")
        couts = [x for a in ("invest_cost", "invest_cost_power", "invest_cost_energy", "fixed_cost",
                             "fixed_cost_power", "fixed_cost_energy", "variable_cost") for x in valeur(c, a)]
        if couts and all(x == 0 for x in couts):
            bornes = [x for a in ("power_capacity_investment_max", "power_capacity_max",
                                  "energy_capacity_investment_max") for x in valeur(c, a)]
            avis.append(f"« {nom} » n'a aucun coût (investissement, coût fixe et coût variable à 0)"
                        + (" et aucune limite de puissance : pommes en construira autant qu'il veut, gratuitement."
                           if not bornes else " : il est gratuit pour le modèle.")
                        + " Donnez-lui ses coûts, ou imposez sa puissance (min = max) si c'est une installation "
                          "existante.")
        elif cls == "ConversionTechnology" and not investit:
            bornes = [x for a in ("power_capacity_investment_min", "power_capacity_investment_max",
                                  "power_capacity_max") for x in valeur(c, a)]
            if not bornes:
                avis.append(f"« {nom} » n'a pas de coût d'investissement et aucune puissance imposée : pommes en "
                            f"construira gratuitement autant qu'il veut. Pour une centrale existante, imposez sa "
                            f"puissance : power_capacity_investment_min = power_capacity_investment_max = sa "
                            f"puissance en MW.")
    if cls == "StorageTechnology":
        garde = valeur(c, "factor_keep")
        if garde and not _est(garde, 0.0):
            avis.append(f"« {nom} » a factor_keep={garde[0]:g} : le stockage consomme de la ressource à chaque "
                        f"heure pour garder son énergie. Dans ce cours, factor_keep vaut 0 (aucune perte pour "
                        f"garder) et la perte est à la décharge (factor_out).")
        if _est(valeur(c, "invest_cost_energy"), 0.0) and not valeur(c, "energy_to_power_ratio") \
                and not valeur(c, "energy_capacity_investment_max"):
            avis.append(f"« {nom} » a une énergie gratuite (invest_cost_energy à 0) sans energy_to_power_ratio ni "
                        f"plafond d'énergie : le réservoir est infini et gratuit. Donnez un ratio (heures) ou un "
                        f"coût de l'énergie.")
    return avis


def _scalaires(c: Any) -> dict[str, Any]:
    """Les attributs d'un composant qui ont une seule valeur (pour l'inventaire du banc)."""
    out = {}
    for attr in getattr(c, "attr_index_dict", {}):
        xs = valeur(c, attr)
        if len(xs) == 1:
            out[attr] = xs[0]
        elif len(xs) > 1 and attr in _FLUX:
            out[attr] = xs
        elif xs:
            out[attr] = {"min": min(xs), "max": max(xs), "n": len(xs)}
    return out


def est_modele(v: Any) -> bool:
    return type(v).__name__ == "EnergyModel" and type(v).__module__.startswith("pommes_craft")


def inventaire(espace: dict[str, Any]) -> dict[str, Any]:
    """Les modèles craft d'un espace de noms : composants, attributs scalaires, coût total, avis du contrôle."""
    out = {}
    for nom, m in list(espace.items()):
        if nom.startswith("_") or not est_modele(m):
            continue
        comps = {}
        for zone, cs in _zones(m).items():
            for cn, c in cs.items():
                comps[cn] = {"classe": type(c).__name__, "zone": zone, **_scalaires(c)}
        out[nom] = {"id": id(m), "nom": getattr(m, "name", nom), "resolu": getattr(m, "linopy_model", None) is not None,
                    "cout_total": _cout_total(m), "composants": comps, "controle": controler(m)}
    return out
