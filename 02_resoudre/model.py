"""Cas 2 — Résoudre plus vite sans changer la décision. Le modèle.

La France de 2035 (parc du TYNDP 2026 NT+, :mod:`pommes_cases.systeme_fr`), seule, où le modèle choisit deux
capacités : une **turbine de pointe** au gaz et des **batteries**. Plusieurs années météo du PECD 2026, une année
d'exploitation chacune, partagent ces capacités (une seule année d'investissement, durées de vie de 1 000 ans).

Le modèle est **natif** : aucun crochet, pour que :func:`pommes.solver.solve_benders` le prenne tel quel. Les lacs
ont un budget annuel (``max_yearly_production``) ; ``lacs="semaine"`` ajoute le budget hebdomadaire par le crochet de
:mod:`pommes_cases.systeme_fr`, pour le monolithe seulement (c'est l'effet chiffré sur la carte).

**Les méthodes** (:func:`resoudre`) : le monolithe (tout d'un bloc, HiGHS), la relaxation par blocs d'heures
consécutives (:func:`pommes.solver.relax_hours`, dont le coût est une borne inférieure), Benders et Benders
multi-fidélité. **Une décision se juge** rejouée au pas horaire (:func:`cout_decision`, année par année puisqu'à
capacités fixées le problème se sépare) et face à la **bande des décisions presque optimales**
(:func:`point_bande` : turbine imposée, batteries réoptimisées sur toutes les années à la fois).

**L'ouverture** (pour les groupes rapides) : :func:`sous_problemes` et :func:`evaluer`, de quoi écrire son propre
Benders (le corrigé est dans ``benders_maison.py``).

Ce que le modèle ne voit pas : les voisins (France seule), le réseau intérieur, les contraintes dynamiques des
centrales, une année sèche ou une faible disponibilité du nucléaire (communes aux années), les électrolyseurs.
"""

from __future__ import annotations

import functools
import gc
import importlib.util
import resource
import sys
import threading
import time
from pathlib import Path

import numpy as np
import pandas as pd

ICI = Path(__file__).resolve().parent
REPO = ICI.parent
sys.path.insert(0, str(REPO))
from pommes_cases import systeme_fr as S  # noqa: E402
from pommes_cases.hypotheses import load_hypotheses  # noqa: E402
from pommes_cases.meteo import meteos  # noqa: E402
from pommes_craft import (Area, ConversionTechnology, Demand, LoadShedding, NetImport, Spillage,  # noqa: E402
                          StorageTechnology)

H = load_hypotheses(ICI / "hypotheses.yaml")
V = lambda k: float(H.value(k))  # noqa: E731
ANNEE = int(V("annee"))
FUTURS = {"A": V("defaillance_a"), "B": V("defaillance_b")}
ZONE = S.ZONE
THERMIQUE = (("ccgt", "gaz"), ("ocgt", "gaz"), ("fioul", "fioul"))


def annuite(taux: float, duree: float) -> float:
    return taux / (1 - (1 + taux) ** -duree)


def cout_turbine() -> float:
    """Coût annuel d'un MW de turbine (€/MW/an) : annuité de l'investissement + coût fixe."""
    return annuite(V("tac_taux"), V("tac_duree")) * V("tac_invest") + V("tac_fixe")


def cout_variable_turbine() -> float:
    """Coût variable de la turbine (€/MWh) : gaz et CO₂ du TYNDP 2026 de l'année, rendement d'une OCGT neuve."""
    p = S.parc(ANNEE)
    return (p["prix_gaz"] + p["co2_ocgt"] * p["prix_co2"]) / p["rendement_ocgt"] + p["variable_ocgt"]


def couts_batteries() -> tuple[float, float]:
    """Coût annuel des batteries : (€/MW/an pour la puissance, €/MWh/an pour l'énergie)."""
    a = annuite(V("bat_taux"), V("bat_duree_vie"))
    return a * V("bat_cout_puissance") * 1000 + V("bat_cout_fixe"), a * V("bat_cout_energie") * 1000


# --------------------------------------------------------------------------- les années météo


def annees_meteo(k: int | None = None) -> list[str]:
    """Les trois années publiées du TYNDP 2026 (WS032, WS037, WS059), puis les 27 autres du PECD dans l'ordre."""
    pub = S.ws_publies(ANNEE)
    tout = pub + [w for w in meteos(ZONE, ANNEE) if w not in pub]
    return tout if k is None else tout[:k]


@functools.lru_cache(maxsize=1)
def _cas_c():
    """Le model.py du cas C (régression de la demande sur la température), chargé sous un nom propre."""
    spec = importlib.util.spec_from_file_location("model_C_pour_cas_2", REPO / "C_thermosensibilite" / "model.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)
    return mod


@functools.lru_cache(maxsize=1)
def _decomposition():
    return _cas_c().decomposition(ANNEE)


def demande(ws: str) -> np.ndarray:
    """Demande de l'année météo ``ws`` (MW), recharge des VE du TYNDP comprise : celle du TYNDP pour une année
    publiée, sinon la part fixe et la part thermosensible du cas C recalculée sur la température de ``ws``."""
    ve = S.ve_tyndp(ANNEE)
    if ws in S.ws_publies(ANNEE):
        return S.horaire(ANNEE, ws)["demande_native"].to_numpy(float) + ve
    c = _cas_c()
    return c.demande(_decomposition(), c.temperature(ANNEE, ws)) + ve


def entrees(ws_list: list[str]) -> dict[int, S.Annee]:
    return {i: S.systeme(ANNEE, w, demande=demande(w)) for i, w in enumerate(ws_list, 1)}


# --------------------------------------------------------------------------- le modèle


def modele(ws_list: list[str], defaillance: float | None = None, turbine: float | None = None,
           batteries: tuple[float, float] | None = None, libres: tuple[str, ...] = ("turbine", "batteries")):
    """Le modèle pommes_craft des années météo ``ws_list`` (une année d'exploitation chacune).

    ``defaillance`` : coût d'une coupure (€/MWh, défaut : futur A). ``turbine`` (MW) et ``batteries`` ((MW, MWh)) :
    capacités imposées ; ``None`` : laissées au choix du modèle. ``libres`` : les capacités nouvelles qui existent
    dans le modèle (``()`` : le parc du TYNDP seul).
    """
    defaillance = FUTURS["A"] if defaillance is None else float(defaillance)
    an = entrees(ws_list)
    p = S.parc(ANNEE)
    y = sorted(an)
    m = S._modele("cas_2", y, [S.ELEC], None)

    def F(vals, col):
        return S._frame(y, vals, col)

    with m.context():
        a = Area(ZONE)
        a.add_component(Demand(name="demande", resource=S.ELEC, demand=F({k: an[k].demande - an[k].fixe for k in y}, "demand")))
        a.add_component(LoadShedding(name="defaillance", resource=S.ELEC, cost=defaillance))
        a.add_component(Spillage(name="ecretement", resource=S.ELEC, cost=0.0, max_capacity=1e6))
        a.add_component(NetImport(name="aucun_echange", resource=S.ELEC, max_yearly_energy_import=0.0,
                                  max_yearly_energy_export=0.0))
        cn = p["prix_nucleaire"] / p["rendement_nucleaire"] + p["variable_nucleaire"]
        a.add_component(S._fixe("nucleaire", p["capacite_nucleaire"], factor={S.ELEC: 1.0}, variable_cost=cn,
                                availability=F({k: an[k].nucleaire_dispo for k in y}, "availability")))
        for t, c in THERMIQUE:
            if p.get(f"capacite_{t}", 0) > 0:
                cv = (p[f"prix_{c}"] + p[f"co2_{t}"] * p["prix_co2"]) / p[f"rendement_{t}"] + p[f"variable_{t}"]
                a.add_component(S._fixe(t, p[f"capacite_{t}"], factor={S.ELEC: 1.0}, variable_cost=cv))
        for t in S.VRE:
            if p.get(f"capacite_{t}", 0) > 0:
                a.add_component(S._fixe(t, p[f"capacite_{t}"], factor={S.ELEC: 1.0},
                                        availability=F({k: an[k].cf[t] for k in y}, "availability")))
        budget_lacs = float(np.mean([an[k].lac_hebdo.sum() for k in y]))  # le même pour toutes (moyenne des 3 publiées)
        a.add_component(S._fixe("lac", p["capacite_lac"], factor={S.ELEC: 1.0}, max_yearly_production=budget_lacs))
        if p.get("capacite_effacement", 0) > 0:
            a.add_component(S._fixe("effacement", p["capacite_effacement"], factor={S.ELEC: 1.0},
                                    variable_cost=p["prix_effacement"]))
        for t, rend, mw, e in (("step", V("rendement_step"), p.get("capacite_step", 0), p.get("energie_step", 0)),
                               ("batterie", V("bat_rendement"), p.get("capacite_batterie", 0), p.get("capacite_batterie_gwh", 0))):
            if mw > 0:
                a.add_component(StorageTechnology(
                    name=t, factor_in={S.ELEC: -1.0}, factor_out={S.ELEC: rend}, factor_keep={S.ELEC: 0.0},
                    dissipation=0.0, life_span=1000, power_capacity_investment_min=mw, power_capacity_investment_max=mw,
                    energy_capacity_investment_min=e, energy_capacity_investment_max=e))
        if "turbine" in libres:
            lo, hi = (0.0, 1e5) if turbine is None else (float(turbine),) * 2
            a.add_component(ConversionTechnology(
                name="turbine", factor={S.ELEC: 1.0}, life_span=1000, invest_cost=0.0, fixed_cost=cout_turbine(),
                variable_cost=cout_variable_turbine(), power_capacity_investment_min=lo, power_capacity_investment_max=hi))
        if "batteries" in libres:
            cp, ce = couts_batteries()
            (plo, phi), (elo, ehi) = ((0.0, 1e5), (0.0, 1e6)) if batteries is None else \
                ((float(batteries[0]),) * 2, (float(batteries[1]),) * 2)
            a.add_component(StorageTechnology(
                name="batteries", factor_in={S.ELEC: -1.0}, factor_out={S.ELEC: V("bat_rendement")},
                factor_keep={S.ELEC: 0.0}, dissipation=0.0, life_span=1000, invest_cost_power=0.0, invest_cost_energy=0.0,
                fixed_cost_power=cp, fixed_cost_energy=ce, power_capacity_investment_min=plo,
                power_capacity_investment_max=phi, energy_capacity_investment_min=elo, energy_capacity_investment_max=ehi))
    m.meta = {"ws": dict(zip(y, ws_list)), "annees": an, "defaillance": defaillance}
    return m


def parametres(ws_list, **kw):
    """Le jeu de paramètres pommes (``xarray.Dataset``) du modèle : ce que prennent build_model et les solveurs."""
    m = modele(ws_list, **kw)
    return m, m.build_pommes_parameters()


# --------------------------------------------------------------------------- lire une solution


def _somme(sol_ou_var, nom: str, **sel) -> float:
    if nom not in sol_ou_var:
        return 0.0
    v = sol_ou_var[nom]
    return float(v.sel(**{k: x for k, x in sel.items() if k in v.dims or k in v.coords}).sum())


def decision(sol) -> dict:
    """Turbine (GW), batteries (GW, GWh) et délestage moyen (GWh/an) d'une solution."""
    pc = sol["planning_conversion_power_capacity"]
    tur = float(pc.sel(conversion_tech="turbine", area=ZONE).sum()) / 1e3 if "turbine" in pc.conversion_tech.values else 0.0
    bp = be = 0.0
    if "planning_storage_power_capacity" in sol:
        sp = sol["planning_storage_power_capacity"]
        if "batteries" in sp.storage_tech.values:
            bp = float(sp.sel(storage_tech="batteries", area=ZONE).sum()) / 1e3
            be = float(sol["planning_storage_energy_capacity"].sel(storage_tech="batteries", area=ZONE).sum()) / 1e3
    sh = sol["operation_load_shedding_power"].sel(area=ZONE)
    return {"turbine_gw": tur, "batteries_gw": max(bp, 0.0), "batteries_gwh": max(be, 0.0),
            "delestage_gwh_an": float(sh.sum()) / 1e3 / sol.year_op.size}


def duales_turbine(lp, params, ws: dict) -> dict:
    """Valeur d'un MW de turbine dans chaque année météo (€/MW) : somme sur les heures de la valeur duale de la
    contrainte de capacité, divisée par son facteur d'échelle. À l'optimum, leur somme égale le coût annuel de la
    turbine multiplié par le nombre d'années (en valeur absolue : la duale d'une contrainte ≤ est négative)."""
    from pommes.utils import dual_scale
    sc = dual_scale(params)
    d = lp.dual["operation_conversion_power_max_constraint"].sel(conversion_tech="turbine", area=ZONE)
    return {ws[int(y)]: -float((d.sel(year_op=y) / sc.sel(year_op=y)).sum()) for y in d.year_op.values}


def revenu_turbine(lp, params, defaillance: float) -> dict:
    """Ce que la turbine gagne sur les prix du modèle (les valeurs duales de l'équilibre offre-demande), au-dessus de
    son coût variable, en €/MW/an : en tout, et sans les heures au coût de coupure."""
    from pommes.utils import dual_scale
    sc = dual_scale(params)
    prix = lp.dual["operation_adequacy_constraint"].sel(area=ZONE, resource=S.ELEC) / sc
    g = lp.solution["operation_conversion_power"].sel(area=ZONE, conversion_tech="turbine")
    k = int(prix.year_op.size)
    cap = float(lp.solution["planning_conversion_power_capacity"].sel(conversion_tech="turbine", area=ZONE).sum())
    if cap < 1.0:
        return {"revenu_eur_mw_an": None, "revenu_hors_coupures_eur_mw_an": None, "cout_annuel_eur_mw_an": cout_turbine()}
    marge = (prix - cout_variable_turbine()) * g
    rare = prix >= 0.999 * defaillance
    return {"revenu_eur_mw_an": float(marge.sum()) / cap / k,
            "revenu_hors_coupures_eur_mw_an": float(marge.where(~rare, 0).sum()) / cap / k,
            "heures_au_cout_de_coupure_an": float(rare.sum()) / k, "heures_de_marche_an": float((g > 1).sum()) / k,
            "cout_annuel_eur_mw_an": cout_turbine()}


# --------------------------------------------------------------------------- les méthodes


@functools.lru_cache(maxsize=1)
def _lecteur_memoire():
    """La fonction qui lit la mémoire occupée par le processus, en Go.

    Sur macOS, l'**empreinte physique** (``phys_footprint`` de ``proc_pid_rusage``, ce que montre le Moniteur
    d'activité) : la mémoire privée réellement occupée. La mémoire résidente ne convient pas dans un processus qui
    enchaîne les résolutions : macOS y laisse comptées les pages libérées mais pas encore reprises, et elle monte d'une
    résolution à l'autre (mesuré le 23/11/2026 : 1,55 puis 1,74, 1,92 et 2,00 Go pour quatre résolutions d'une année,
    contre une empreinte qui revient à 0,45 Go entre deux). Ailleurs, la mémoire résidente (``psutil``) ; ``None`` si
    rien n'est lisible.
    """
    if sys.platform == "darwin":
        try:
            import ctypes
            import os

            class _RusageInfoV2(ctypes.Structure):  # struct rusage_info_v2 de <sys/resource.h>
                _fields_ = [("ri_uuid", ctypes.c_uint8 * 16)] + [(n, ctypes.c_uint64) for n in (
                    "ri_user_time", "ri_system_time", "ri_pkg_idle_wkups", "ri_interrupt_wkups", "ri_pageins",
                    "ri_wired_size", "ri_resident_size", "ri_phys_footprint", "ri_proc_start_abstime",
                    "ri_proc_exit_abstime", "ri_child_user_time", "ri_child_system_time", "ri_child_pkg_idle_wkups",
                    "ri_child_interrupt_wkups", "ri_child_pageins", "ri_child_elapsed_abstime",
                    "ri_diskio_bytesread", "ri_diskio_byteswritten")]
            libc, pid = ctypes.CDLL("/usr/lib/libSystem.B.dylib"), os.getpid()

            def empreinte():
                ri = _RusageInfoV2()
                return ri.ri_phys_footprint / 1e9 if libc.proc_pid_rusage(pid, 2, ctypes.byref(ri)) == 0 else None
            if empreinte() is not None:
                return empreinte
        except (OSError, AttributeError):
            pass
    try:
        import psutil
        proc = psutil.Process()
        return lambda: proc.memory_info().rss / 1e9
    except ImportError:
        return None


class PicMemoire:
    """Le pic de mémoire du processus (Go) pendant un bloc ``with`` : ``pic``, et ``depart``, la mémoire au début du
    bloc, que le pic comprend. La mémoire est lue par :func:`_lecteur_memoire` (l'empreinte physique sur macOS).

    Un fil d'exécution relève la mémoire toutes les ``pas`` secondes ; HiGHS relâche le GIL pendant qu'il résout, le
    fil continue donc de mesurer. Le pic d'un bloc plus court que ``pas`` peut échapper au relevé. Sans lecteur,
    ``pic`` est le pic de toute la vie du processus (``ru_maxrss``) et ``depart`` reste NaN.
    """

    def __init__(self, pas: float = 0.02):
        self.pas, self.pic, self.depart = pas, float("nan"), float("nan")
        self._stop, self._lire = threading.Event(), _lecteur_memoire()

    def __enter__(self) -> "PicMemoire":
        gc.collect()
        if self._lire is None:
            return self
        self.depart = self.pic = self._lire()

        def relever():
            while not self._stop.wait(self.pas):
                self.pic = max(self.pic, self._lire())
        self._fil = threading.Thread(target=relever, daemon=True)
        self._fil.start()
        return self

    def __exit__(self, *exc) -> None:
        if self._lire is None:
            r = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
            self.pic = r / 1e9 if sys.platform == "darwin" else r / 1e6
            return
        self._stop.set()
        self._fil.join()
        self.pic = max(self.pic, self._lire())


def resoudre(ws_list: list[str], futur: str = "A", methode: str = "monolithe", tol: float | None = None,
             bloc: int | None = None, lacs: str = "annee", lancers: int = 1, decaler_h: int = 0) -> dict:
    """Une résolution du modèle : ``methode`` parmi ``monolithe``, ``blocs`` (relaxation par blocs de ``bloc`` heures),
    ``benders``, ``multi_fidelite``.

    Le temps (``temps_s``) est mesuré à partir du jeu de paramètres déjà construit (même périmètre pour toutes les
    méthodes) ; ``lancers`` > 1 en donne la médiane. La mémoire (``memoire_go``) est le pic du processus pendant tout
    l'appel, construction des paramètres comprise (:class:`PicMemoire`). ``decaler_h`` : décale les heures de l'année
    (contrôle de l'alignement des blocs). Renvoie la décision, le coût (M€, somme des années ; pour les blocs, celui du
    problème relâché, une borne inférieure), les tailles et les temps.
    """
    with PicMemoire() as mem:
        out = _resoudre(ws_list, futur, methode, tol, bloc, lacs, lancers, decaler_h)
    return out | {"memoire_go": mem.pic, "memoire_depart_go": mem.depart}


def _resoudre(ws_list, futur, methode, tol, bloc, lacs, lancers, decaler_h) -> dict:
    from pommes import solve_model
    from pommes.model.build_model import build_model
    from pommes.solver import relax_hours, solve_benders, solve_benders_multi_fidelity

    defaillance = FUTURS[futur]
    m, p = parametres(ws_list, defaillance=defaillance)
    if decaler_h:
        p = p.roll(hour=decaler_h, roll_coords=False)
    tol = V("tol_fine") if tol is None else tol
    temps, out = [], {}
    for _ in range(lancers):
        lp = res = None  # le modèle du lancer précédent est rendu avant de construire le suivant
        gc.collect()
        t0 = time.perf_counter()
        if methode in ("monolithe", "blocs"):
            q = relax_hours(p, bloc) if methode == "blocs" else p
            lp = build_model(q)
            if lacs == "semaine":
                S.lake_hook(m.meta["annees"])(lp, q)
            st, cond = solve_model(lp, "highs", io_api="direct")
            if cond != "optimal":
                raise RuntimeError(f"{methode} : {st} / {cond}")
            temps.append(time.perf_counter() - t0)
            out = {"variables": int(lp.nvars), "contraintes": int(lp.ncons), "cout_meur": lp.objective.value / 1e6,
                   **decision(lp.solution)}
            if methode == "monolithe" and lacs == "annee" and not decaler_h:
                out["duales_turbine"] = duales_turbine(lp, p, m.meta["ws"])
                out["revenu_turbine"] = revenu_turbine(lp, p, defaillance)
        else:
            f = solve_benders if methode == "benders" else solve_benders_multi_fidelity
            kw = {"blocks": tuple(H.value("blocs_multi_fidelite"))} if methode == "multi_fidelite" else {}
            res = f(p, solver="highs", tol=tol, max_iter=300, **kw)
            temps.append(time.perf_counter() - t0)
            out = {"statut": res.status, "iterations": int(res.n_iterations), "gap": float(res.gap),
                   "cout_meur": res.objective / 1e6, "borne_inf_meur": res.lower_bound / 1e6,
                   "relachement_elastique": float(getattr(res, "elastic_slack", 0.0)), **decision(res.solution)}
    return {"methode": methode, "futur": futur, "defaillance": defaillance, "annees": len(ws_list), "ws": list(ws_list),
            "bloc_h": bloc, "tol": tol if methode in ("benders", "multi_fidelite") else None, "lacs": lacs,
            "decaler_h": decaler_h, "temps_s": float(np.median(temps)), "temps_lancers_s": temps, **out}


def cout_decision(ws_list: list[str], futur: str, turbine_gw: float, batteries: tuple[float, float],
                  lacs: str = "annee") -> dict:
    """Le coût (M€, somme des années) d'une décision rejouée au pas horaire : turbine et batteries imposées, chaque
    année résolue à part (à capacités fixées, le problème se sépare par année). ``lacs="semaine"`` ajoute le budget
    hebdomadaire des lacs (crochet de :mod:`pommes_cases.systeme_fr`) : c'est ainsi qu'on juge la décision du cœur,
    prise avec un budget annuel, dans un modèle où les lacs sont gérés à la semaine."""
    from pommes_cases.solve import solve_with_extra_constraints
    par, t0 = {}, time.perf_counter()
    for w in ws_list:
        m = modele([w], FUTURS[futur], turbine=turbine_gw * 1e3, batteries=(batteries[0] * 1e3, batteries[1] * 1e3))
        lp = solve_with_extra_constraints(m, S.lake_hook(m.meta["annees"]) if lacs == "semaine" else None)
        par[w] = lp.objective.value / 1e6
    return {"cout_rejoue_meur": sum(par.values()), "cout_rejoue_par_annee_meur": par, "temps_rejeu_s": time.perf_counter() - t0}


def point_bande(ws_list: list[str], futur: str, turbine_gw: float) -> dict:
    """Un point de la bande : la turbine imposée, les batteries réoptimisées sur toutes les années à la fois."""
    from pommes_cases.solve import solve_with_extra_constraints
    t0 = time.perf_counter()
    with PicMemoire() as mem:
        lp = solve_with_extra_constraints(modele(ws_list, FUTURS[futur], turbine=turbine_gw * 1e3))
        out = {"cout_meur": lp.objective.value / 1e6, **decision(lp.solution)}
        del lp
    return {"methode": "bande", "futur": futur, "annees": len(ws_list), "turbine_imposee_gw": turbine_gw,
            "temps_s": time.perf_counter() - t0, "memoire_go": mem.pic, "memoire_depart_go": mem.depart, **out}


def residu(ws: str) -> tuple[np.ndarray, np.ndarray]:
    """Demande résiduelle horaire (MW) pour la méthode graphique : demande − productions fixes − éolien et solaire −
    nucléaire disponible − thermique existant ; avant lacs, STEP et effacements. Renvoie (demande, résidu)."""
    an = S.systeme(ANNEE, ws, demande=demande(ws))
    p = S.parc(ANNEE)
    r = an.demande - an.fixe - sum(p.get(f"capacite_{t}", 0) * an.cf[t] for t in S.VRE) \
        - p["capacite_nucleaire"] * an.nucleaire_dispo - sum(p.get(f"capacite_{t}", 0) for t, _ in THERMIQUE)
    return an.demande, r


def flexibilites_mw() -> dict:
    """Ce que la méthode graphique peut compter à la pointe : lacs, STEP et effacements, à leur puissance."""
    p = S.parc(ANNEE)
    return {"lacs": p["capacite_lac"], "step": p.get("capacite_step", 0.0), "effacements": p.get("capacite_effacement", 0.0)}


# --------------------------------------------------------------------------- l'ouverture : son propre Benders

CAPACITES = ("turbine", "batteries_mw", "batteries_mwh")


def sous_problemes(ws_list: list[str], futur: str = "A") -> dict:
    """Un programme linéaire par année météo, où turbine et batteries sont fixées par trois contraintes d'égalité
    (``fixe_turbine``, ``fixe_batteries_mw``, ``fixe_batteries_mwh``) dont :func:`evaluer` change le second membre."""
    from pommes.model.build_model import build_model
    subs = {}
    for w in ws_list:
        lp = build_model(parametres([w], defaillance=FUTURS[futur])[1])
        pc = lp.variables["planning_conversion_power_capacity"].sel(conversion_tech="turbine", area=ZONE).sum()
        bp = lp.variables["planning_storage_power_capacity"].sel(storage_tech="batteries", area=ZONE).sum()
        be = lp.variables["planning_storage_energy_capacity"].sel(storage_tech="batteries", area=ZONE).sum()
        for nom, v in zip(CAPACITES, (pc, bp, be)):
            lp.add_constraints(v == 0.0, name=f"fixe_{nom}")
        subs[w] = lp
    return subs


def evaluer(lp, x: dict) -> tuple[float, dict]:
    """Le coût de l'année (M€, coûts annuels des capacités compris) et ses pentes (M€ par MW ou par MWh) quand les
    capacités valent ``x`` (``{"turbine": MW, "batteries_mw": MW, "batteries_mwh": MWh}``). Une pente est la valeur
    duale de la contrainte qui fixe la capacité : la coupe de Benders s'écrit coût + Σ pente × (capacité − x)."""
    from pommes import solve_model
    for nom in CAPACITES:
        lp.constraints[f"fixe_{nom}"].rhs = float(x[nom])
    st, cond = solve_model(lp, "highs", io_api="direct")
    if cond != "optimal":
        raise RuntimeError(f"sous-problème : {st} / {cond}")
    return lp.objective.value / 1e6, {nom: float(lp.dual[f"fixe_{nom}"]) / 1e6 for nom in CAPACITES}


if __name__ == "__main__":  # une année, d'un bloc, sous les deux futurs (mémoire : README, « Sur un portable de 8 Go »)
    import logging
    logging.disable(logging.WARNING)
    for f in FUTURS:
        r = resoudre(annees_meteo(1), f)
        print(f"futur {f} ({FUTURS[f]:.0f} €/MWh), {r['ws'][0]} : turbine {r['turbine_gw']:.2f} GW, batteries "
              f"{r['batteries_gw']:.2f} GW / {r['batteries_gwh']:.2f} GWh, {r['variables']:,} variables, {r['temps_s']:.1f} s")
