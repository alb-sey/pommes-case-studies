"""Cas B — VE pilotés : que deviennent les heures à prix bas ? Le modèle.

Une flotte de voitures électriques en France, à recharge « naturelle » (chacun branche en rentrant : le profil de
recharge non pilotée du TYNDP 2026) ou **pilotée** (la recharge est placée aux heures les moins chères, tant que les
véhicules sont branchés et que la batterie couvre les trajets ; pas de réinjection, V1G). Même énergie dans les deux
cas. Trois usages, du plus simple au plus riche (:mod:`pommes_cases.systeme_fr` pour la flotte et le système) :

- :func:`preneur_de_prix` — la flotte achète au prix horaire d'un jeu de prix publié, sans le faire bouger : ce que
  rapporte le pilotage par véhicule et par an, sous chaque série de prix ;
- :func:`france` — la flotte dans le dispatch de la France de 2035 (parc du TYNDP 2026 NT+, voisins au prix horaire du
  TYNDP), de 0 à 33 millions de véhicules : la flotte fait le prix, et les heures à prix bas se remplissent ;
- :func:`n03` — la même question dans le mix N03 de RTE en 2050 (51 GW de nucléaire), placé dans les années météo
  et la forme de demande du TYNDP 2040.
"""

from __future__ import annotations

import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

ICI = Path(__file__).resolve().parent
REPO = ICI.parent
sys.path.insert(0, str(REPO))
from pommes_cases import prices  # noqa: E402
from pommes_cases import systeme_fr as S  # noqa: E402
from pommes_cases.hypotheses import load_hypotheses  # noqa: E402
from pommes_cases.solve import solve_with_extra_constraints  # noqa: E402

H = load_hypotheses(ICI / "hypotheses.yaml")
V = lambda k: float(H.value(k))  # noqa: E731
ANNEE = int(V("annee"))
PRIX_BAS = V("prix_bas")
N_REF = 1000.0  # véhicules simulés face à un prix exogène (le résultat est par véhicule)


def flotte(annee: int, vehicules: float, pilotee: bool) -> S.Flotte:
    return S.Flotte.tyndp(annee, vehicules=vehicules, fenetre_kwh=V("fenetre"), pilotee=pilotee)


# --------------------------------------------------------------------------- 1. preneur de prix


def preneur_de_prix(series: dict[str, np.ndarray], annee: int) -> tuple[pd.DataFrame, dict]:
    """Ce que coûte la recharge d'un véhicule, naturelle et pilotée, sous chaque série (``{étiquette: 8 760 prix}``).

    Les séries sont empilées dans une résolution (une année d'exploitation chacune) ; profils et flotte de ``annee``.
    """
    labels = dict(enumerate(series, start=1))
    p = {y: np.asarray(series[lab], float) for y, lab in labels.items()}
    fl = flotte(annee, N_REF, True)
    nat = S.recharge_naturelle(flotte(annee, N_REF, False), annee)
    m = S.price_taker_model("cas_B_prix", p, fl, annee)
    lp = solve_with_extra_constraints(m)
    imp = lp.solution["operation_net_import_import"].sel(area=S.ZONE, resource=S.ELEC)
    rows = []
    for y, lab in labels.items():
        x = imp.sel(year_op=y).values
        mwh = x.sum()
        c_nat, c_pil = float((p[y] * nat).sum()), float((p[y] * x).sum())
        rows.append({"serie": lab, "prix_moyen": float(p[y].mean()),
                     "cout_naturelle": c_nat / N_REF, "cout_pilotee": c_pil / N_REF,  # €/véhicule/an
                     "gain": (c_nat - c_pil) / N_REF,
                     "prix_paye_naturelle": c_nat / nat.sum(), "prix_paye_pilotee": c_pil / mwh,  # €/MWh
                     "kwh_vehicule": mwh / N_REF * 1000,
                     "part_heures_bas": float(x[p[y] < PRIX_BAS].sum() / mwh),
                     "heures_bas": int((p[y] < PRIX_BAS).sum())})
    return pd.DataFrame(rows), {**m.solve_times, "variables": int(lp.nvars), "contraintes": int(lp.ncons)}


# --------------------------------------------------------------------------- 2. la France de 2035


def _bilan_ve(model, lp, annees: dict, fl: S.Flotte | None, annee_profils: int) -> pd.DataFrame:
    """Bilan du système (:func:`pommes_cases.systeme_fr.bilan`) et, par année météo, ce que paie la flotte."""
    b = S.bilan(model, lp)
    prix = S.prix_horaires(lp)
    sol = lp.solution
    rows = []
    for y in annees:
        pr = prix[y]
        if fl is None or fl.vehicules == 0:
            x = np.zeros(S.N_HOURS)
        elif fl.pilotee:
            # électricité soutirée = puissance de la conversion (facteur −1 sur l'électricité)
            x = sol["operation_conversion_power"].sel(area=S.ZONE, conversion_tech="recharge_ve", year_op=y).values
        else:
            x = S.recharge_naturelle(fl, annee_profils)
        tri = np.sort(pr)
        rows.append({"recharge_twh": x.sum() / 1e6, "recharge_pointe_gw": x.max() / 1e3,
                     "prix_paye_ve": float((pr * x).sum() / x.sum()) if x.sum() else None,
                     "prix_1000h_moins_cheres": float(tri[:1000].mean()),
                     "heures_sous_20": int((pr < 20).sum()),
                     "pointe_totale_gw": float((annees[y].demande + x).max() / 1e3)})
    return pd.concat([b.reset_index(drop=True), pd.DataFrame(rows)], axis=1)


def _resoudre(annees: dict, annee_parc: int, ech: S.Echanges, fl: S.Flotte | None, annee_profils: int,
              capacites: dict | None = None, valeur_h2: float | None = S.VALEUR_H2_CALEE) -> tuple[pd.DataFrame, dict]:
    t0 = time.perf_counter()
    ve = (fl, annee_profils) if fl is not None and fl.vehicules > 0 else None
    m = S.france_model("cas_B", annees, annee_parc, echanges=ech, valeur_h2=valeur_h2, defaillance=V("defaillance"),
                       capacites=capacites, ve=ve)
    lp = solve_with_extra_constraints(m, S.hooks(S.exchange_hook(ech), S.lake_hook(annees)))
    df = _bilan_ve(m, lp, annees, fl, annee_profils)
    return df, {**m.solve_times, "variables": int(lp.nvars), "contraintes": int(lp.ncons), "total_s": time.perf_counter() - t0}


def france(millions: float, pilotee: bool, annee: int = ANNEE, pente: float = S.PENTE_CALEE) -> tuple[pd.DataFrame, dict]:
    """La France de ``annee`` (3 WS publiés, une année d'exploitation chacun) avec ``millions`` de VE.

    ``pente`` (€/MWh par GW échangé) : la profondeur des échanges ; plus elle est forte, plus les voisins réagissent
    peu aux flux français, et plus la flotte fait bouger le prix français.
    """
    ws = S.ws_publies(annee)
    annees = {i: S.systeme(annee, w) for i, w in enumerate(ws, start=1)}
    for i, w in enumerate(ws, start=1):
        annees[i].infos.update({"ws": w, "millions": millions, "pilotee": pilotee, "pente": pente})
    ech = S.Echanges.tyndp(annee, {i: S.prix_voisins(annee, w) for i, w in enumerate(ws, start=1)}, pente)
    return _resoudre(annees, annee, ech, flotte(annee, millions * 1e6, pilotee), annee)


# --------------------------------------------------------------------------- 3. le mix N03 de RTE


def capacites_n03() -> dict:
    """Le parc N03 de RTE en 2050 (Futurs énergétiques 2050, p. 204), aux clés de ``fr_parc``."""
    p40 = S.parc(2040)
    pv = V("n03_pv") * 1000
    part_sol = p40["capacite_pv"] / (p40["capacite_pv"] + p40["capacite_pv_toiture"])
    step = V("n03_step") * 1000
    return {
        "capacite_nucleaire": (V("n03_nucleaire_historique") + V("n03_nucleaire_nouveau")) * 1000,
        "capacite_pv": pv * part_sol, "capacite_pv_toiture": pv * (1 - part_sol),
        "capacite_eolien_terrestre": V("n03_eolien_terrestre") * 1000, "capacite_eolien_mer": V("n03_eolien_mer") * 1000,
        "capacite_step": step, "energie_step": p40["energie_step"] * step / p40["capacite_step"],
        "capacite_batterie": V("n03_batteries") * 1000, "capacite_batterie_gwh": V("n03_batteries") * 1000 * 2,
        "capacite_effacement": V("n03_effacements") * 1000,
        "capacite_ccgt": 0.0, "capacite_ocgt": 0.0, "capacite_fioul": 0.0,
    }


def demande_n03(annee_forme: int = 2040) -> dict[str, np.ndarray]:
    """Demande hors VE de N03 (MW) par WS publié de ``annee_forme`` : la forme du TYNDP, le niveau de RTE.

    Niveau : consommation intérieure de 2050 (645 TWh) moins les VE (35,9 millions × l'énergie par véhicule du
    TYNDP 2050) ; l'électrolyse (50 TWh) y reste, en ruban.
    """
    ve = V("n03_vehicules") * 1e6 * S.parc(2050)["ve_energie"] / S.parc(2050)["ve_nombre"] / 1e6  # MWh
    cible = V("n03_consommation") * 1e6 - ve
    out = {}
    for w in S.ws_publies(annee_forme):
        d = S.horaire(annee_forme, w)["demande_native"].to_numpy(float)
        ruban = V("n03_electrolyse") * 1e6 / S.N_HOURS
        out[w] = d * (cible - ruban * S.N_HOURS) / d.sum() + ruban
    return out


def n03(pilotee: bool, isolee: bool = False, annee_forme: int = 2040) -> tuple[pd.DataFrame, dict]:
    """N03 en 2050, flotte de RTE (35,9 millions), dans les 3 années météo publiées de ``annee_forme``."""
    dem = demande_n03(annee_forme)
    annees = {}
    for i, w in enumerate(dem, start=1):
        annees[i] = S.systeme(annee_forme, w, demande=dem[w])
        annees[i].infos.update({"ws": w, "pilotee": pilotee, "isolee": isolee})
    p = S.parc(2050)
    fl = S.Flotte(vehicules=V("n03_vehicules") * 1e6, energie_kwh=p["ve_energie"] * 1000 / p["ve_nombre"],
                  borne_kw=flotte(annee_forme, 1, True).borne_kw, fenetre_kwh=V("fenetre"), pilotee=pilotee)
    if isolee:
        ech = S.Echanges(prix=0.0, pente=0.0, ntc_import_gw=0.0, ntc_export_gw=0.0)
    else:
        ech = S.Echanges(prix={i: S.prix_voisins(annee_forme, w) for i, w in enumerate(dem, start=1)}, pente=S.PENTE_CALEE,
                         ntc_import_gw=V("n03_imports"), ntc_export_gw=V("n03_imports"))
    return _resoudre(annees, annee_forme, ech, fl, annee_forme, capacites=capacites_n03(), valeur_h2=None)


# --------------------------------------------------------------------------- séries de prix


def serie(jeu: str, scenario: str, annee: int, meteo: str | None) -> np.ndarray:
    return prices.load_prices(jeu, scenario, "FR", annee, meteo)["import_price"].to_numpy()


if __name__ == "__main__":  # un point de chaque famille
    import logging

    logging.disable(logging.WARNING)
    df, t = preneur_de_prix({"tyndp2026 2035": serie("tyndp2026", "NT+", 2035, None)}, 2035)
    print(df.round(1).to_string(index=False), {k: round(v, 1) for k, v in t.items()})
    for pil in (False, True):
        b, t = france(16.6, pil)
        print(b[["ws", "pilotee", "cout_systeme_meur", "prix_moyen", "heures_prix_bas", "prix_paye_ve", "pointe_totale_gw",
                 "defaillance_gwh"]].round(1).to_string(index=False), round(t["resolution_s"], 1))
