"""Cas 3 — Ce que le modèle ne voit pas : quelle simplification change la réponse ? Le modèle.

La France de 2035 de la brique commune :mod:`pommes_cases.systeme_fr`, comme les cas C et L : parc du TYNDP 2026 NT+
fixé, dispatch horaire, voisins résumés par leur prix horaire et une pente, lacs à l'énergie hebdomadaire. Le cas ne
change ni le parc ni les hypothèses : il retire, une à une, des simplifications du modèle et compare le prix français
qui en sort au prix publié pour la même année météo par un modèle de toute l'Europe (la référence).

- :func:`resoudre` — une résolution, plusieurs années météo empilées, avec quatre interrupteurs : ``pente`` des
  échanges (``math.inf`` : France isolée), ``plancher_nucleaire`` (production minimale, en part de la puissance
  disponible), ``rampe`` (vitesse de variation maximale, en part de la capacité par heure), ``lacs`` (``jour``,
  ``semaine``, ``annee`` ; la base, ``lacs_base`` de ``hypotheses.yaml`` : ``semaine``) ;
- :func:`reference`, :func:`prix_voisins` — le prix français publié, le prix des voisins, par jeu et année météo ;
- :func:`sonde_batterie` — revenu d'une batterie de 2 h preneuse de prix (la méthode du cas A) sur des séries de prix ;
- :func:`sondes` — les autres sondes, sans résolution : électrolyseur, turbine de pointe, prix capté du solaire, et la
  forme du prix ;
- :func:`part_ecart` — la part de l'écart à la référence qu'un interrupteur comble ; :func:`ecart_lisible` — si cette
  part a un sens (écart d'au moins 10 % de la base, ``seuil_ecart``, et de même signe sur les années météo).

Les crochets (contraintes posées sur le programme linéaire juste avant la résolution) sont
:func:`crochet_nucleaire` et :func:`crochet_lacs` ; ``gabarit_crochet.py`` montre comment en écrire un autre.
"""

from __future__ import annotations

import importlib.util
import math
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd
import xarray as xr

ICI = Path(__file__).resolve().parent
REPO = ICI.parent
sys.path.insert(0, str(REPO))
from pommes_cases import systeme_fr as S  # noqa: E402
from pommes_cases.hypotheses import load_hypotheses  # noqa: E402
from pommes_cases.meteo import load_meteo  # noqa: E402
from pommes_cases.prices import load_prices  # noqa: E402
from pommes_cases.solve import solve_with_extra_constraints  # noqa: E402

H = load_hypotheses(ICI / "hypotheses.yaml")
V = H.value
ANNEE = int(V("annee"))
WS = list(V("annees_meteo"))
JEUX = {"tyndp2026": tuple(V("jeu_tyndp")), "etage1": tuple(V("jeu_etage1"))}  # nom court → (jeu, scénario)
N = S.N_HOURS
LACS = ("jour", "semaine", "annee")
_A = None


def cas_a():
    """Le ``model.py`` du cas A, chargé sous un nom propre (le cas 3 a aussi son ``model.py``), comme ``boucle_HL``."""
    global _A
    if _A is None:
        spec = importlib.util.spec_from_file_location("model_A_batteries", REPO / "A_batteries" / "model.py")
        _A = importlib.util.module_from_spec(spec)
        sys.modules[spec.name] = _A
        spec.loader.exec_module(_A)
    return _A


# --------------------------------------------------------------------------- données


def annees(ws: list[str]) -> dict[int, S.Annee]:
    """Les années météo ``ws`` de 2035, une année d'exploitation chacune : demande native du TYNDP + recharge des VE."""
    ve = S.ve_tyndp(ANNEE)
    an = {}
    for i, w in enumerate(ws, start=1):
        an[i] = S.systeme(ANNEE, w, demande=S.horaire(ANNEE, w)["demande_native"].to_numpy(float) + ve)
        an[i].infos.update({"ws": w})
    return an


def prix_voisins(jeu: str, ws: str) -> np.ndarray:
    """Prix horaire « des voisins » du jeu ``jeu`` (``tyndp2026`` ou ``etage1``), pondéré par les capacités d'échange."""
    j, sc = JEUX[jeu]
    return S.prix_voisins(ANNEE, ws, jeu=j, scenario=sc)


def reference(jeu: str, ws: str) -> np.ndarray:
    """La référence : le prix français publié par le jeu ``jeu`` pour l'année météo ``ws`` (€/MWh, 8 760 h)."""
    j, sc = JEUX[jeu]
    return np.asarray(load_prices(j, sc, "FR", ANNEE, ws)["import_price"].to_numpy(), dtype=float)


def parc() -> dict[str, float]:
    return S.parc(ANNEE)


def seuil_electrolyseur() -> float:
    """€/MWh : l'électrolyseur de la sonde produit sous ce prix (valeur de l'hydrogène × rendement du parc)."""
    return float(V("valeur_h2")) * parc()["rendement_electrolyse"]


def cout_variable_turbine() -> float:
    """€/MWh : coût variable de la turbine à combustion du parc 2035 (gaz, CO₂, rendement, coût variable)."""
    p, t = parc(), V("turbine")
    return (p["prix_gaz"] + p[f"co2_{t}"] * p["prix_co2"]) / p[f"rendement_{t}"] + p[f"variable_{t}"]


def profil_solaire(ws: str) -> np.ndarray:
    """Facteur de charge horaire du PV au sol français de l'année météo ``ws`` (PECD 2026)."""
    return load_meteo("FR", ANNEE, ws).to_pandas()[V("solaire")].to_numpy(float)


def couts_batterie() -> dict[str, float]:
    """Coût annuel de la batterie de la sonde (€/kW/an), pour chaque variante du cas A retenue."""
    return {v: float(cas_a().cout_annuel(float(V("batterie_duree")), v)) for v in V("couts_batterie")}


# --------------------------------------------------------------------------- crochets


def crochet_nucleaire(an: dict[int, S.Annee], cap: float, plancher: float = 0.0, rampe: float | None = None):
    """Production minimale (``plancher`` × capacité × disponibilité) et rampe (``rampe`` × capacité par heure) du
    nucléaire. ``plancher = 0`` et ``rampe = None`` : rien n'est ajouté (le programme linéaire d'origine)."""

    def hook(lp, params):
        prod = lp.variables["operation_conversion_power"].sel(area=S.ZONE, conversion_tech="nucleaire")
        y, h = params.year_op.values, params.hour.values
        if plancher > 0:
            dispo = np.array([an[int(k)].nucleaire_dispo for k in y]).T
            minimum = xr.DataArray(plancher * cap * dispo, dims=("hour", "year_op"), coords={"hour": h, "year_op": y})
            lp.add_constraints(prod >= minimum, name="nucleaire_minimum")
        if rampe is not None:
            hausse = prod - prod.shift(hour=1)          # relier deux heures : shift et un masque (gabarit_crochet.py)
            masque = xr.DataArray(h != h[0], dims="hour", coords={"hour": h})
            lp.add_constraints(hausse <= rampe * cap, name="nucleaire_rampe_hausse", mask=masque)
            lp.add_constraints(hausse >= -rampe * cap, name="nucleaire_rampe_baisse", mask=masque)

    return hook


def crochet_lacs(an: dict[int, S.Annee], lacs: str | None = None):
    """L'énergie des lacs : par semaine (``lake_hook`` de la brique), par jour (l'énergie de la semaine répartie par
    jour au prorata : l'eau ne passe pas d'un jour à l'autre), ou sur l'année (un budget annuel, la somme des 53
    budgets hebdomadaires : l'eau passe librement d'une semaine à l'autre, prévision parfaite de l'hiver ; ni
    calendrier des apports, ni taille de réservoir). ``None`` : la base, ``lacs_base`` de ``hypotheses.yaml``."""
    lacs = V("lacs_base") if lacs is None else lacs
    if lacs not in LACS:
        raise ValueError(f"lacs = {lacs!r} hors de {LACS}")
    if lacs == "semaine":
        return S.lake_hook(an)

    def hook(lp, params):
        prod = lp.variables["operation_conversion_power"].sel(area=S.ZONE, conversion_tech="lac")
        y, h = params.year_op.values, params.hour.values
        hebdo = np.array([an[int(k)].lac_hebdo for k in y]).T          # (53 semaines, années)
        if lacs == "annee":
            budget = xr.DataArray(hebdo.sum(0), dims="year_op", coords={"year_op": y})
            lp.add_constraints(prod.sum("hour") <= budget, name="lac_annuel")
            return
        heures = np.bincount(np.arange(N) // 168)                       # 52 semaines de 168 h, une de 24 h
        moyen = hebdo[np.arange(N) // 168, :] / heures[np.arange(N) // 168][:, None]   # MW moyens de la semaine
        jour = xr.DataArray(np.arange(N) // 24, dims="hour", coords={"hour": h}, name="jour")
        budget = xr.DataArray(moyen, dims=("hour", "year_op"), coords={"hour": h, "year_op": y}).groupby(jour).sum()
        lp.add_constraints(prod.groupby(jour).sum() <= budget, name="lac_jour")

    return hook


# --------------------------------------------------------------------------- résolution


def resoudre(ws: list[str] | None = None, jeu: str = "tyndp2026", pente: float | None = None,
             plancher_nucleaire: float = 0.0, rampe: float | None = None, lacs: str | None = None,
             crochet=None, transformer=None, systeme: dict | None = None) -> tuple[pd.DataFrame, dict[str, np.ndarray], dict]:
    """La France de 2035 sur les années météo ``ws`` (défaut : les trois publiées), dans une résolution.

    ``jeu`` : prix des voisins (``tyndp2026`` ou ``etage1``) ; ``pente`` (€/MWh par GW, défaut : la pente calée,
    0,25 ; ``math.inf`` : France isolée) ; ``plancher_nucleaire``, ``rampe`` : :func:`crochet_nucleaire` ;
    ``lacs`` (défaut : ``lacs_base`` de ``hypotheses.yaml``, ``semaine``) : :func:`crochet_lacs`. Pour retirer une autre simplification (``gabarit_crochet.py``) : ``crochet``, un
    crochet de plus ; ``transformer(an, voisins)``, une fonction qui modifie en place les données avant la construction
    (``an`` : ``{année d'exploitation: Annee}``, ``voisins`` : ``{année d'exploitation: prix}``) ; ``systeme``, des
    arguments de plus pour :func:`pommes_cases.systeme_fr.france_model` (``capacites``, ``rendement_batterie``…).
    Renvoie (bilan par année météo de :func:`pommes_cases.systeme_fr.bilan`, prix horaire français par année météo,
    temps et taille de la résolution).
    """
    ws = WS if ws is None else list(ws)
    pente = float(V("pente")) if pente is None else float(pente)
    lacs = V("lacs_base") if lacs is None else lacs
    t0 = time.perf_counter()
    an = annees(ws)
    voisins = {} if math.isinf(pente) else {y: prix_voisins(jeu, a.infos["ws"]) for y, a in an.items()}
    if transformer is not None:
        transformer(an, voisins)
    if math.isinf(pente):
        ech = S.Echanges(prix=0.0, pente=0.0, ntc_import_gw=0.0, ntc_export_gw=0.0)
    else:
        ech = S.Echanges.tyndp(ANNEE, voisins, pente)
    options = {"valeur_h2": float(V("valeur_h2")), "defaillance": float(V("defaillance")),
               "rendement_step": float(V("rendement_step")), "rendement_batterie": float(V("rendement_batterie")),
               **(systeme or {})}
    m = S.france_model("cas_3", an, ANNEE, echanges=ech, **options)
    cap = m.meta["parc"]["capacite_nucleaire"]
    lp = solve_with_extra_constraints(m, S.hooks(S.exchange_hook(ech), crochet_lacs(an, lacs),
                                                 crochet_nucleaire(an, cap, plancher_nucleaire, rampe), crochet))
    b = S.bilan(m, lp)
    prix = {an[y].infos["ws"]: p for y, p in S.prix_horaires(lp).items()}
    info = {**m.solve_times, "variables": int(lp.nvars), "contraintes": int(lp.ncons),
            "total_s": time.perf_counter() - t0}
    return b, prix, info


# --------------------------------------------------------------------------- sondes


def sonde_batterie(series: dict[str, np.ndarray]) -> tuple[pd.DataFrame, dict]:
    """Revenu d'une batterie de 2 h preneuse de prix sur chaque série de ``series`` (``{étiquette: prix}``), en
    €/kW/an, par :func:`A_batteries.model.arbitrage` (une résolution pour toutes les séries). ``revenu_hors_plafond`` :
    le revenu moins ce qu'elle gagne aux heures à 1 000 €/MWh ou plus."""
    df, info = cas_a().arbitrage(series, durees=(float(V("batterie_duree")),),
                                 puissance_gw=float(V("batterie_puissance_gw")))
    df = df.rename(columns={"serie": "etiquette"})
    df["revenu_hors_plafond"] = df.revenu - df.revenu_heures_plafond
    return df[["etiquette", "revenu", "revenu_hors_plafond", "h_plafond", "cycles"]], info


def sondes(prix: np.ndarray, ws: str) -> dict:
    """Les sondes sans résolution, sur un prix horaire français de l'année météo ``ws`` : la forme du prix,
    l'électrolyseur (marge sous le seuil, €/kW/an ; heures sous le seuil, et heures où le prix vaut exactement le
    seuil, à 10⁻⁶ €/MWh près : celles où les électrolyseurs du modèle, qui achètent au même seuil, fixent le prix),
    la turbine de pointe (rente au-dessus de son coût variable, €/kW/an), le solaire (prix capté, €/MWh, et facteur
    de valeur)."""
    p = np.asarray(prix, dtype=float)
    pv, seuil, cv = profil_solaire(ws), seuil_electrolyseur(), cout_variable_turbine()
    capte = float((p * pv).sum() / pv.sum())
    return {"prix_moyen": float(p.mean()), "ecart_type": float(p.std()),
            "heures_bas": int((p < float(V("seuil_bas"))).sum()), "heures_plafond": int((p >= float(V("plafond"))).sum()),
            "electrolyseur_marge": float(np.clip(seuil - p, 0, None).sum() / 1000),
            "electrolyseur_heures": int((p < seuil).sum()),
            "electrolyseur_heures_au_seuil": int((np.abs(p - seuil) < 1e-6).sum()),
            "turbine_rente": float(np.clip(p - cv, 0, None).sum() / 1000),
            "solaire_prix_capte": capte, "solaire_facteur_valeur": capte / float(p.mean())}


def part_ecart(x: float, base: float, ref: float) -> float:
    """Part de l'écart à la référence comblée : 0 au modèle de base, 1 à la référence ; à lire avec l'écart lui-même
    (``ref − base``) : quand il est petit, la part n'a plus de sens (:func:`ecart_lisible`)."""
    return (x - base) / (ref - base) if ref != base else float("nan")


def ecart_lisible(ecarts: list[float], bases: list[float], seuil: float | None = None) -> list[bool]:
    """Pour une sonde et un jeu de prix, sur les années météo : la part de l'écart comblée a-t-elle un sens ?

    ``ecarts`` : écart à la référence de chaque année (``référence − base``, dans l'unité de la sonde) ; ``bases`` : la
    sonde du modèle de base, mêmes années. Une année est lisible si ``|écart| ≥ seuil × |base|`` (``seuil`` : défaut
    ``seuil_ecart`` de ``hypotheses.yaml``, 10 %). Si l'écart n'a pas le même signe toutes les années (ou s'annule),
    aucune ne l'est : on ne peut pas dire de quel côté de la référence est le modèle."""
    seuil = float(V("seuil_ecart")) if seuil is None else float(seuil)
    signes = {float(np.sign(e)) for e in ecarts}
    if len(signes) != 1 or signes == {0.0}:
        return [False] * len(ecarts)
    return [abs(e) >= seuil * abs(b) for e, b in zip(ecarts, bases)]


def monotone(p: np.ndarray, n: int = 25) -> list[float]:
    """La monotone des prix en ``n`` points (du plus cher au moins cher)."""
    t = np.sort(np.asarray(p, float))[::-1]
    return [float(v) for v in t[np.linspace(0, len(t) - 1, n).astype(int)]]


def profil_journalier(p: np.ndarray) -> list[float]:
    """Le prix moyen de chaque heure de la journée, rapporté au prix moyen de l'année."""
    p = np.asarray(p, float)
    return [float(v) for v in p[:364 * 24].reshape(364, 24).mean(0) / p.mean()]


if __name__ == "__main__":  # la base sur WS037 et sa référence TYNDP (≈ 5 s)
    import logging

    logging.disable(logging.WARNING)
    b, prix, info = resoudre(["WS037"])
    ref = reference("tyndp2026", "WS037")
    bat, _ = sonde_batterie({"modèle": prix["WS037"], "référence": ref})
    print(bat.round(2).to_string(index=False))
    print({k: round(v, 1) if isinstance(v, float) else v for k, v in info.items()})
