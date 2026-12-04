"""Cas L — Quand l'industrie électrifiée module sa consommation, que deviennent les prix, et que vaut le n-ième GW
flexible ? Le modèle.

La France de 2035 (:mod:`pommes_cases.systeme_fr` : parc, demande, VE et trois années météo du TYNDP 2026 NT+, voisins
au prix horaire, comme les cas B et C), à laquelle on ajoute de 0 à 12 GW moyens d'industrie électrifiée. Cinq
configurations, de même service (même hydrogène ou même vapeur sur l'année) :

=========================  ==========================================================================================
``rigide``                 un ruban : l'électrolyse ou la chaudière consomme la même puissance toute l'année (les deux
                           sont la même demande d'électricité : une seule résolution les représente)
``electrolyse_reservoir``  électrolyseur ``surdimensionnement`` × le ruban, réservoir de ``reservoir_heures`` h de
                           demande d'hydrogène, demande d'hydrogène en ruban
``electrolyse_annuelle``   le même électrolyseur, demande d'hydrogène seulement annuelle (un réseau ou une cavité font
                           le tampon) : la borne haute de la flexibilité
``chaudiere_hybride``      chaudière électrique du ruban doublée d'une chaudière à gaz : à chaque heure, la moins chère
``chaudiere_stockage``     chaudière électrique ``surdimensionnement`` × le ruban, stockage de chaleur de
                           ``stockage_heures`` h, demande de vapeur en ruban
=========================  ==========================================================================================

Le parc français et les capacités industrielles sont fixés : la résolution est un dispatch horaire. Valeur de la
flexibilité d'une configuration : coût du système (objectif complet, primes d'échange comprises) avec le ruban, moins
coût avec la configuration, même année météo, même taille. Le coût des équipements de la flexibilité
(surdimensionnement, réservoir, stockage, chaudière à gaz) est compté à part, en annuités (:func:`cout_flexibilite`),
pour dire si elle se paie. Deux usages :

- :func:`france` — une configuration et une taille dans la France de 2035 (trois années météo empilées) ;
- :func:`preneur_de_prix` — les blocs flexibles face à un prix horaire donné, sans le faire bouger : la valeur du
  premier MW, à comparer à celle du n-ième.

Sources et statuts : ``hypotheses.yaml``.
"""

from __future__ import annotations

import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd
import xarray as xr

ICI =Path(__file__).resolve().parent
REPO = ICI.parent
sys.path.insert(0, str(REPO))
from pommes_cases import systeme_fr as S  # noqa: E402
from pommes_cases.hypotheses import load_hypotheses  # noqa: E402
from pommes_cases.solve import solve_with_extra_constraints  # noqa: E402
from pommes_craft import (Area, ConversionTechnology, Demand, LoadShedding, NetImport, Spillage,  # noqa: E402
                          StorageTechnology)

H = load_hypotheses(ICI / "hypotheses.yaml")
V = lambda k: float(H.value(k))  # noqa: E731
ANNEE = int(V("annee"))
PENTE = V("pente")
PENTE_FORTE = V("pente_forte")
PRIX_BAS = V("prix_bas")
K = V("surdimensionnement")
N = S.N_HOURS
H2I, VAP = "h2_industrie", "vapeur"
CONFIGS = ("rigide", "electrolyse_reservoir", "electrolyse_annuelle", "chaudiere_hybride", "chaudiere_stockage")
FLEXIBLES = CONFIGS[1:]
ELECTRIQUES = {"electrolyse_reservoir": "electrolyse_ind", "electrolyse_annuelle": "electrolyse_ind",
               "chaudiere_hybride": "chaudiere_elec", "chaudiere_stockage": "chaudiere_elec"}


def cout_vapeur_gaz() -> float:
    """Coût variable d'un MWh de vapeur de la chaudière à gaz (€/MWh) : gaz et CO₂ du parc du TYNDP 2026 (mêmes prix que
    les centrales), rendement, coût variable d'exploitation."""
    p = S.parc(ANNEE)
    return (p["prix_gaz"] + V("facteur_co2_gaz") * p["prix_co2"]) / V("gaz_rendement") + V("gaz_variable")


def puissance_electrique(config: str, gw: float) -> float:
    """Puissance électrique installée du bloc (MW) : le ruban, ou ``surdimensionnement`` × le ruban."""
    if config in ("rigide", "chaudiere_hybride"):
        return gw * 1000
    return K * gw * 1000


TURPE = tuple(float(x) for x in H.value("turpe_puissance"))   # €/kW/an : courte, longue utilisation


def cout_reseau(config: str, gw: float, pointe_mw: float | None = None, tarif: float = TURPE[0]) -> float:
    """Part puissance du tarif de réseau que la flexibilité ajoute (M€/an) : la puissance soutirée en plus du ruban
    × ``tarif`` (€/kW/an). ``pointe_mw`` : la pointe de soutirage de la solution (compression du réservoir comprise) ;
    par défaut, la puissance installée (:func:`puissance_electrique`). Hors de l'objectif : les puissances sont imposées,
    ce coût ne change pas le dispatch, il se compare à la valeur comme ``cout_flexibilite``."""
    pointe = puissance_electrique(config, gw) if pointe_mw is None else pointe_mw
    return max(pointe - gw * 1000, 0.0) * 1000 * tarif / 1e6


def ressources(config: str) -> tuple[str, ...]:
    return () if config == "rigide" else ((H2I,) if config.startswith("electrolyse") else (VAP,))


def ajouter_industrie(area: Area, year_ops: list[int], config: str, gw: float) -> None:
    """Pose dans ``area`` le bloc flexible ``config`` de ``gw`` GW moyens (dans ``with model.context():``).

    Le ruban (``rigide``) n'a pas de composant : c'est une demande d'électricité fixe (:func:`ruban`). Chaque ressource
    ajoutée a son ``NetImport`` borné à zéro et un délestage interdit (piège de pommes : sans eux, elle s'importerait ou
    se délesterait gratuitement). Capacités imposées, sans coût dans l'objectif (:func:`cout_flexibilite` les chiffre).
    """
    moy = gw * 1000                    # MW électriques du ruban
    fixe = lambda nom, mw, **kw: ConversionTechnology(  # noqa: E731
        name=nom, life_span=1000, power_capacity_investment_min=mw, power_capacity_investment_max=mw, **kw)
    r = ressources(config)[0]
    area.add_component(NetImport(name=f"import_{r}", resource=r, max_yearly_energy_import=0.0, max_yearly_energy_export=0.0))
    area.add_component(LoadShedding(name=f"delestage_{r}", resource=r, max_capacity=0.0))
    ruban_r = lambda d: Demand(name=f"demande_{r}", resource=r, demand=S._frame(year_ops, np.full(N, d), "demand"))  # noqa: E731
    if config.startswith("electrolyse"):
        d = moy / V("elec_conso")      # MW d'hydrogène (PCI)
        area.add_component(fixe("electrolyse_ind", K * moy, factor={S.ELEC: -1.0, H2I: 1 / V("elec_conso")}))
        if config == "electrolyse_reservoir":
            area.add_component(ruban_r(d))
            area.add_component(Spillage(name=f"ecretement_{r}", resource=r, max_capacity=0.0))
            area.add_component(StorageTechnology(
                name="reservoir", factor_in={H2I: -V("sto_pertes"), S.ELEC: -V("res_compression")}, factor_out={H2I: 1.0},
                factor_keep={H2I: 0.0}, dissipation=0.0, life_span=1000,
                power_capacity_investment_min=max(K - 1, 1) * d, power_capacity_investment_max=max(K - 1, 1) * d,
                energy_capacity_investment_min=V("reservoir_heures") * d,
                energy_capacity_investment_max=V("reservoir_heures") * d))
        else:  # demande annuelle : l'hydrogène produit sort quand il est produit ; crochet_annuel fixe l'énergie
            area.add_component(Demand(name=f"demande_{r}", resource=r, demand=0.0))
            area.add_component(Spillage(name=f"ecretement_{r}", resource=r, cost=0.0, max_capacity=1.01 * K * d))
        return
    d = moy * V("chaud_rendement")     # MW de vapeur
    area.add_component(ruban_r(d))
    area.add_component(Spillage(name=f"ecretement_{r}", resource=r, max_capacity=0.0))
    if config == "chaudiere_hybride":
        area.add_component(fixe("chaudiere_elec", moy, factor={S.ELEC: -1.0, VAP: V("chaud_rendement")}))
        area.add_component(fixe("chaudiere_gaz", d, factor={VAP: 1.0}, variable_cost=cout_vapeur_gaz()))
    elif config == "chaudiere_stockage":
        area.add_component(fixe("chaudiere_elec", K * moy, factor={S.ELEC: -1.0, VAP: V("chaud_rendement")}))
        area.add_component(StorageTechnology(
            name="stockage_chaleur", factor_in={VAP: -1 / V("sto_rendement")}, factor_out={VAP: 1.0}, factor_keep={VAP: 0.0},
            dissipation=0.0, life_span=1000,
            power_capacity_investment_min=max(K - 1, 1) * d, power_capacity_investment_max=max(K - 1, 1) * d,
            energy_capacity_investment_min=V("stockage_heures") * d, energy_capacity_investment_max=V("stockage_heures") * d))
    else:
        raise ValueError(f"configuration inconnue : {config!r}")


def ruban(gw: float) -> np.ndarray:
    return np.full(N, gw * 1000.0)


def crochet_annuel(gw: float, zone: str | None = None):
    """Configuration « demande annuelle » : l'électrolyseur consomme dans l'année l'énergie du ruban, ni plus ni moins."""
    zone = zone or S.ZONE

    def hook(lp, params):
        x = lp.variables["operation_conversion_power"].sel(area=zone, conversion_tech="electrolyse_ind")
        lp.add_constraints(x.sum("hour") == gw * 1000 * N, name=f"electrolyse_annuelle_{zone}")

    return hook


def crochet_nucleaire(an: dict[int, S.Annee], cap: float, plancher: float = 0.0, rampe: float | None = None):
    """Production minimale (``plancher`` × capacité × disponibilité) et rampe (``rampe`` × capacité par heure) du
    nucléaire. ``plancher = 0`` et ``rampe = None`` : rien n'est ajouté (le programme linéaire d'origine).
    Repris de ``03_simplifications/model.py``."""
    if plancher <= 0 and rampe is None:
        return None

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


# --------------------------------------------------------------------------- lecture de la solution


def consommation(lp, config: str, gw: float, y: int, zone: str | None = None) -> dict[str, np.ndarray]:
    """Séries horaires du bloc (MW) : ``elec`` (électricité soutirée, compression comprise), ``gaz`` (vapeur de la
    chaudière à gaz), ``niveau`` (réservoir ou stockage), ``cumul`` (hydrogène produit moins le ruban, demande annuelle)."""
    zone = zone or S.ZONE
    if config == "rigide":
        return {"elec": ruban(gw)}
    sol = lp.solution
    conv = sol["operation_conversion_power"].sel(area=zone, year_op=y)
    out = {"elec": conv.sel(conversion_tech=ELECTRIQUES[config]).values.astype(float)}
    if config == "electrolyse_reservoir":
        out["elec"] = out["elec"] + V("res_compression") * sol["operation_storage_power_in"].sel(
            area=zone, year_op=y, storage_tech="reservoir").values
    if config == "chaudiere_hybride":
        out["gaz"] = conv.sel(conversion_tech="chaudiere_gaz").values.astype(float)
    sto = {"electrolyse_reservoir": "reservoir", "chaudiere_stockage": "stockage_chaleur"}.get(config)
    if sto:
        out["niveau"] = sol["operation_storage_level"].sel(area=zone, year_op=y, storage_tech=sto).values.astype(float)
    if config == "electrolyse_annuelle":
        out["cumul"] = np.cumsum((out["elec"] - gw * 1000) / V("elec_conso"))
    return out


# --------------------------------------------------------------------------- coût de la flexibilité


def annuite(capex: float, duree: float, taux: float | None = None) -> float:
    taux = V("taux") if taux is None else taux
    return capex * taux / (1 - (1 + taux) ** -duree)


def cout_flexibilite(config: str, gw: float, tampon_mwh_h2: float = 0.0, stockage: str = "central") -> dict[str, float]:
    """Ce que coûtent par an les équipements que la configuration ajoute au ruban (M€/an), annuités et coûts fixes.

    ``electrolyse_*`` : la part surdimensionnée de l'électrolyseur ; ``electrolyse_reservoir`` : le réservoir ;
    ``electrolyse_annuelle`` : une cavité saline de ``tampon_mwh_h2`` (le tampon que la solution demande) ;
    ``chaudiere_stockage`` : la part surdimensionnée de la chaudière et le stockage ; ``chaudiere_hybride`` : la
    chaudière à gaz ; ``stockage="bas"`` : le stockage de chaleur au coût de la variante basse (``sto_invest_bas``,
    coût fixe au même 1 %). Le ruban garde ses propres équipements (électrolyseur ou chaudière du ruban), non comptés.
    """
    moy = gw * 1000
    out = {}
    if config.startswith("electrolyse"):
        d = moy / V("elec_conso")
        out["electrolyseur"] = (K - 1) * d * (annuite(V("elec_invest"), V("elec_duree")) + V("elec_fixe"))
        if config == "electrolyse_reservoir":
            e, p = V("reservoir_heures") * d, max(K - 1, 1) * d
            out["reservoir"] = e * (annuite(V("res_energie"), V("res_duree")) + V("res_fixe_energie")) + \
                p * (annuite(V("res_puissance"), V("res_duree")) + V("res_fixe_puissance"))
        else:
            p = max(K - 1, 1) * d
            out["cavite"] = tampon_mwh_h2 * (annuite(V("cav_energie"), V("cav_duree")) + V("cav_fixe_energie")) + \
                p * (annuite(V("cav_puissance"), V("cav_duree")) + V("cav_fixe_puissance"))
    elif config == "chaudiere_stockage":
        d = moy * V("chaud_rendement")
        out["chaudiere"] = (K - 1) * d * (annuite(V("chaud_invest"), V("chaud_duree")) + V("chaud_fixe"))
        inv = V("sto_invest") if stockage == "central" else V("sto_invest_bas")
        out["stockage"] = V("stockage_heures") * d * (annuite(inv, V("sto_duree")) + V("sto_fixe") * inv / V("sto_invest"))
    elif config == "chaudiere_hybride":
        d = moy * V("chaud_rendement")
        out["chaudiere_gaz"] = d * (annuite(V("gaz_invest"), V("gaz_duree")) + V("gaz_fixe"))
    out = {k: v / 1e6 for k, v in out.items()}
    return {**out, "total": sum(out.values())}


# --------------------------------------------------------------------------- 1. la France de 2035


def annees(pente: float = PENTE) -> tuple[dict[int, S.Annee], dict[int, np.ndarray]]:
    """Les trois années météo publiées de 2035 (une année d'exploitation chacune) et le prix horaire des voisins."""
    ve = S.ve_tyndp(ANNEE)
    an, pv = {}, {}
    for i, w in enumerate(S.ws_publies(ANNEE), start=1):
        d = S.horaire(ANNEE, w)["demande_native"].to_numpy(float) + ve
        an[i] = S.systeme(ANNEE, w, demande=d)
        an[i].infos.update({"ws": w, "pente": pente})
        pv[i] = S.prix_voisins(ANNEE, w)
    return an, pv


def france(config: str, gw: float, pente: float = PENTE, horaires: bool = False,
           plancher: float = 0.0, rampe: float | None = None):
    """``gw`` GW moyens d'industrie en configuration ``config`` dans la France de 2035 (trois années météo empilées).

    ``plancher`` (part de la puissance disponible) et ``rampe`` (part de la capacité par heure) : contraintes du
    nucléaire (:func:`crochet_nucleaire`) ; par défaut, aucune (le modèle d'origine).

    Renvoie (bilan par année météo, temps et taille de la résolution) ; ``horaires=True`` : aussi les séries horaires
    (prix, consommation du bloc) de chaque année météo.
    """
    t0 = time.perf_counter()
    an, pv = annees(pente)
    for a in an.values():
        a.infos.update({"config": config, "gw": gw})
    ech = S.Echanges.tyndp(ANNEE, pv, pente)
    flex = config != "rigide" and gw > 0
    fixe = {y: ruban(gw) for y in an} if config == "rigide" and gw > 0 else None
    ajouts = (lambda area, yo: ajouter_industrie(area, yo, config, gw)) if flex else None
    m = S.france_model("cas_L", an, ANNEE, echanges=ech, valeur_h2=V("valeur_h2"), defaillance=V("defaillance"),
                       recharge_fixe=fixe, rendement_step=V("rendement_step"), rendement_batterie=V("rendement_batterie"),
                       ajouts=ajouts, ressources=ressources(config) if flex else ())
    crochet = S.hooks(S.exchange_hook(ech), S.lake_hook(an),
                      crochet_annuel(gw) if flex and config == "electrolyse_annuelle" else None,
                      crochet_nucleaire(an, S.parc(ANNEE)["capacite_nucleaire"], plancher, rampe))
    lp = solve_with_extra_constraints(m, crochet)
    b = S.bilan(m, lp)
    ecart = b.cout_objectif_meur.sum() * 1e6 - float(lp.objective.value)
    if abs(ecart) > 1e-6 * abs(float(lp.objective.value)):
        raise RuntimeError(f"coût des années ≠ objectif du solveur ({ecart:.0f} €)")
    prix = S.prix_horaires(lp)
    rows, series = [], {}
    for y, a in an.items():
        pr = prix[y]
        c = consommation(lp, config, gw, y) if gw > 0 else {"elec": np.zeros(N)}
        x = c["elec"]
        gaz = c.get("gaz", np.zeros(N))
        co2_ch = gaz.sum() / V("gaz_rendement") * V("facteur_co2_gaz") / 1e6
        tri = np.sort(pr)
        tampon = float(c["cumul"].max() - c["cumul"].min()) if "cumul" in c else 0.0
        rows.append({
            "ind_twh": x.sum() / 1e6, "ind_pointe_gw": x.max() / 1e3,
            "prix_paye_ind": float((pr * x).sum() / x.sum()) if x.sum() > 0 else None,
            "heures_ind_arret": int((x < 1).sum()) if gw > 0 else None,
            "gaz_chaudiere_twh": gaz.sum() / 1e6, "co2_chaudiere_mt": co2_ch,
            "pointe_totale_gw": float((a.demande + x).max() / 1e3),
            "tampon_gwh_h2": tampon / 1e3,
            "prix_p10": float(np.percentile(pr, 10)), "prix_p50": float(np.percentile(pr, 50)),
            "prix_p90": float(np.percentile(pr, 90)), "prix_ecart_type": float(pr.std()),
            "prix_1000h_moins_cheres": float(tri[:1000].mean()), "heures_sous_20": int((pr < 20).sum()),
            "heures_au_dessus_100": int((pr >= 100).sum()),
            "monotone": [float(v) for v in tri[::-1][np.linspace(0, N - 1, 49).astype(int)]],
        })
        if horaires:
            series[y] = {"prix": pr, **c}
    df = pd.concat([b.reset_index(drop=True), pd.DataFrame(rows)], axis=1)
    df["co2_total_mt"] = df.co2_mt + df.co2_chaudiere_mt
    t = {**m.solve_times, "variables": int(lp.nvars), "contraintes": int(lp.ncons), "total_s": time.perf_counter() - t0}
    return (df, t, series) if horaires else (df, t)


# --------------------------------------------------------------------------- 2. preneur de prix


def preneur_de_prix(prix: dict[str, np.ndarray], gw: float = 1.0, configs=FLEXIBLES) -> tuple[pd.DataFrame, dict]:
    """Les blocs flexibles de ``gw`` GW moyens face aux prix ``{étiquette: 8 760 prix}``, sans les faire bouger.

    Une zone pommes par configuration, une année d'exploitation par série, une seule résolution. Le ruban se chiffre
    sans résolution (Σ prix × ruban). Gain = coût du ruban − coût de la configuration (électricité, plus le gaz et le
    CO₂ de la chaudière hybride) ; c'est la valeur du premier MW flexible sous ce prix.
    """
    labels = dict(enumerate(prix, start=1))
    p = {y: np.asarray(prix[lab], float) for y, lab in labels.items()}
    year_ops = sorted(p)
    res = [S.ELEC] + sorted({ressources(c)[0] for c in configs})
    m = S._modele("cas_L_prix", year_ops, res, None)
    with m.context():
        for c in configs:
            a = Area(c)
            a.add_component(Demand(name="demande", resource=S.ELEC, demand=0.0))
            a.add_component(LoadShedding(name="delestage_elec", resource=S.ELEC, max_capacity=0.0))
            a.add_component(Spillage(name="ecretement_elec", resource=S.ELEC, max_capacity=0.0))
            a.add_component(NetImport(name="marche", resource=S.ELEC, import_price=S._frame(year_ops, p, "import_price"),
                                      max_yearly_energy_export=0.0))
            for r in res[1:]:
                if r not in ressources(c):  # ressource d'une autre configuration : absente de cette zone
                    a.add_component(NetImport(name=f"import_{r}", resource=r, max_yearly_energy_import=0.0,
                                              max_yearly_energy_export=0.0))
                    a.add_component(LoadShedding(name=f"delestage_{r}", resource=r, max_capacity=0.0))
                    a.add_component(Spillage(name=f"ecretement_{r}", resource=r, max_capacity=0.0))
            ajouter_industrie(a, year_ops, c, gw)
    crochet = crochet_annuel(gw, "electrolyse_annuelle") if "electrolyse_annuelle" in configs else None
    lp = solve_with_extra_constraints(m, crochet)
    cout_gaz = cout_vapeur_gaz()
    rows = []
    for y, lab in labels.items():
        c_rub = float((p[y] * ruban(gw)).sum())
        row = {"serie": lab, "prix_moyen": float(p[y].mean()), "heures_bas": int((p[y] < PRIX_BAS).sum())}
        for c in configs:
            s = consommation(lp, c, gw, y, zone=c)
            cout = float((p[y] * s["elec"]).sum()) + cout_gaz * s.get("gaz", np.zeros(N)).sum()
            tampon = float(s["cumul"].max() - s["cumul"].min()) if "cumul" in s else 0.0
            row |= {f"gain_eur_mwh_{c}": (c_rub - cout) / (gw * 1000 * N),
                    f"prix_paye_{c}": float((p[y] * s["elec"]).sum() / s["elec"].sum()),
                    f"cout_flex_eur_mwh_{c}": cout_flexibilite(c, gw, tampon)["total"] * 1e6 / (gw * 1000 * N)}
        rows.append(row)
    return pd.DataFrame(rows), {**m.solve_times, "variables": int(lp.nvars), "contraintes": int(lp.ncons)}


if __name__ == "__main__":  # un point
    import logging

    logging.disable(logging.WARNING)
    for cfg in ("rigide", "electrolyse_reservoir"):
        b, t = france(cfg, 8.0)
        print(cfg, b[["ws", "cout_objectif_meur", "prix_moyen", "heures_prix_bas", "ind_twh", "prix_paye_ind",
                      "ecretement_twh", "co2_total_mt"]].round(2).to_string(index=False), round(t["resolution_s"], 1))
