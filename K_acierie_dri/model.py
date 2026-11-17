"""Cas K — Une aciérie DRI qui choisit son gaz heure par heure : que vaut sa flexibilité, que lui retire une rampe ?

Une aciérie archétype à réduction directe et four à arc (DRI-EAF) produit 2 Mt d'acier par an, en ruban. Son four de
réduction a trois modes, décrits par tonne d'acier dans ``hypotheses.yaml`` :

=================  ==========================================================================
``four_h2``        hydrogène (80 kg/t) + électricité ; aucune émission directe
``four_gaz``       gaz naturel + électricité ; 0,60 tCO₂/t
``four_captage``   gaz naturel + un peu plus d'électricité ; 0,25 tCO₂/t émises, 0,40 captées
=================  ==========================================================================

Chaque mode est une technologie de conversion pommes qui produit de l'acier ; leur somme est la production, plate. Le
four choisit donc son mélange heure par heure, et une **rampe** borne la vitesse à laquelle il en change : à chaque
heure, la production de chaque mode ne varie pas de plus de ``r`` fois la production (``r = 1/168, 1/24, 1/6`` par
heure ; ``r = 0`` : mélange figé toute l'année ; sans rampe : libre). pommes n'écrit pas cette rampe sur un mélange :
:func:`crochet_rampe` l'ajoute avant le solve. L'hydrogène vient d'un électrolyseur du site, de taille fixée (de quoi
tout faire à l'hydrogène en ruban) ou choisie par pommes, et, en option, d'un réservoir tampon.

Électricité au prix horaire d'une série française d'un jeu de prix ; gaz du scénario qui a produit cette série
(:func:`pommes_cases.combustibles.gaz_et_co2`) ; CO₂ du scénario, ou une valeur imposée. Le CO₂ (et le transport et
stockage du CO₂ capté) est un coût variable de chaque mode, puisque les modes n'émettent pas la même chose pour un MWh
de gaz. Chaque configuration est un site pommes indépendant (:func:`pommes_cases.blocks.site_model`) : une résolution
en contient plusieurs.

**La valeur de la flexibilité** d'une configuration est ce qu'elle épargne, par tonne d'acier, par rapport au four
figé sans réservoir, à électrolyseur, série de prix et CO₂ égaux (:func:`valeur_flexibilite`).
"""

from __future__ import annotations

import sys
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
import pandas as pd

ICI = Path(__file__).resolve().parent
REPO = ICI.parent
sys.path.insert(0, str(REPO))
from pommes_cases import prices  # noqa: E402
from pommes_cases.blocks import N_HOURS, site_costs, site_model  # noqa: E402
from pommes_cases.combustibles import gaz_et_co2  # noqa: E402
from pommes_cases.hypotheses import load_hypotheses  # noqa: E402
from pommes_cases.solve import solve_with_extra_constraints  # noqa: E402
from pommes_craft import ConversionTechnology, StorageTechnology  # noqa: E402

H = load_hypotheses(ICI / "hypotheses.yaml")
V = lambda k: float(H.value(k))  # noqa: E731
ACIER, H2 = "acier", "hydrogen"
MODES = ("four_h2", "four_gaz", "four_captage")
_ELEC, _RES = "electrolyseur", "reservoir"
FENETRE = 14 * 24  # heures du profil gardé pour la page
#: rampes du cas, de la plus rigide à la plus souple : « fige » (r = 0), heures pour basculer, « libre » (sans rampe)
RAMPES = ("fige", *(int(h) for h in H.value("rampes_h")), "libre")


def production_horaire() -> float:
    """Production d'acier, t/h (en ruban)."""
    return V("production") * 1e6 / N_HOURS


def taux_rampe(rampe) -> float | None:
    """Fraction de la production dont chaque mode peut varier en une heure ; ``None`` : sans rampe."""
    return 0.0 if rampe == "fige" else None if rampe == "libre" else 1.0 / float(rampe)


def conso(annee: int) -> float:
    """MWh d'électricité par MWh d'hydrogène pour un électrolyseur mis en service en ``annee``."""
    return V(f"elec_conso_{annee}")


def taille_fixe() -> float:
    """Taille fixée de l'électrolyseur, MW_H2 : le besoin du tout-hydrogène en ruban, × ``elec_taille_fixe``."""
    return V("elec_taille_fixe") * production_horaire() * V("h2_par_t")


def couts_modes(gaz: float, co2: float, p: float | np.ndarray, annee: int) -> dict[str, float | np.ndarray]:
    """Coût d'une tonne d'acier dans chaque mode au prix d'électricité ``p`` (€/t), hors investissement.

    Le mode hydrogène compte l'électricité de l'électrolyseur : c'est son coût **marginal** quand l'électrolyseur
    existe. Sert à lire le prix de l'électricité sous lequel l'hydrogène bat le gaz (:func:`seuil_hydrogene`).
    """
    return {
        "four_h2": (V("h2_par_t") * conso(annee) + V("elec_four")) * p,
        "four_gaz": V("gaz_par_t") * gaz + V("co2_mode_gaz") * co2 + V("elec_four") * p,
        "four_captage": V("gaz_par_t_captage") * gaz + V("co2_mode_captage") * co2
        + V("co2_capte") * V("co2_transport_stockage") + V("elec_four_captage") * p,
    }


def seuil_hydrogene(gaz: float, co2: float, annee: int) -> float:
    """Prix de l'électricité (€/MWh) sous lequel le mode hydrogène bat le meilleur mode au gaz, électrolyseur existant."""
    a_gaz = V("gaz_par_t") * gaz + V("co2_mode_gaz") * co2
    a_cap = V("gaz_par_t_captage") * gaz + V("co2_mode_captage") * co2 + V("co2_capte") * V("co2_transport_stockage")
    k = V("h2_par_t") * conso(annee)  # MWh d'électricité d'électrolyse par tonne
    # four_h2 − four_gaz = k·p − a_gaz ; four_h2 − four_captage = k·p − a_cap − 0,04·p
    return min(a_gaz / k, a_cap / (k - (V("elec_four_captage") - V("elec_four"))))


# --------------------------------------------------------------------------- données


@dataclass(frozen=True)
class Serie:
    """Une série de prix français d'un jeu : ``jeu, scenario, annee, meteo`` (comme ``load_prices``)."""

    jeu: str
    scenario: str
    annee: int
    meteo: str | None = None

    @property
    def label(self) -> str:
        return f"{self.jeu}|{self.scenario}|{self.annee}|{self.meteo}"

    def prix(self) -> np.ndarray:
        return prices.load_prices(self.jeu, self.scenario, "FR", self.annee, self.meteo)["import_price"].to_numpy()


def central(jeu: str, annee: int) -> Serie:
    """La série centrale d'un jeu (``prices.CENTRAL``), avec son année météo."""
    c = prices.CENTRAL[jeu]
    sc, meteo = c[annee] if isinstance(c, dict) else c
    meteo = meteo or prices.price_sets()[jeu].default_meteo(annee)
    if meteo is None:  # jeu à une seule année météo (fos-sur-mer : « inconnue »)
        df = prices.read_set(jeu)
        meteo = df[(df.scenario == sc) & (df.zone == "FR") & (df.annee == annee)].meteo.iloc[0]
    return Serie(jeu, sc, annee, meteo)


# --------------------------------------------------------------------------- modèle


@dataclass
class Site:
    """Un site d'une résolution : un four (rampe), un électrolyseur, un réservoir ou non, face à une série de prix."""

    nom: str
    serie: Serie
    rampe: object = "libre"  # « fige », 168, 24, 6 (heures pour basculer) ou « libre »
    reservoir: bool = False
    electrolyseur: str = "fixe"  # « fixe » (taille_fixe()) ou « optimise » (pommes la choisit)
    co2: float | None = None  # €/t ; None : celui du scénario de la série
    trace: int | None = None  # première heure de la fenêtre de 14 jours dont on garde le profil horaire (page)
    infos: dict = field(default_factory=dict)  # recopié dans la ligne de résultats

    @property
    def config(self) -> str:
        return f"{self.electrolyseur}|{self.rampe}|{'reservoir' if self.reservoir else 'sans'}"


def _composants(s: Site, gaz: float, co2: float) -> list:
    a, d = s.serie.annee, production_horaire()
    mode = dict(invest_cost=0.0, life_span=int(V("elec_duree")), power_capacity_investment_max=d)
    out = [
        ConversionTechnology(name="four_h2", factor={ACIER: 1.0, H2: -V("h2_par_t"), "electricity": -V("elec_four")},
                             **mode),
        ConversionTechnology(name="four_gaz", factor={ACIER: 1.0, "methane": -V("gaz_par_t"),
                                                      "electricity": -V("elec_four")},
                             variable_cost=V("co2_mode_gaz") * co2, **mode),
        ConversionTechnology(name="four_captage", factor={ACIER: 1.0, "methane": -V("gaz_par_t_captage"),
                                                          "electricity": -V("elec_four_captage")},
                             variable_cost=V("co2_mode_captage") * co2 + V("co2_capte") * V("co2_transport_stockage"),
                             **mode),
    ]
    taille = {} if s.electrolyseur == "optimise" else dict(
        power_capacity_investment_min=taille_fixe(), power_capacity_investment_max=taille_fixe())
    out.append(ConversionTechnology(
        name=_ELEC, factor={H2: 1.0, "electricity": -conso(a)}, invest_cost=V(f"elec_invest_{a}"),
        fixed_cost=V("elec_fixe"), life_span=int(V("elec_duree")), finance_rate=V("taux"), **taille))
    if s.reservoir:
        out.append(StorageTechnology(
            name=_RES, factor_in={H2: -V("sto_pertes"), "electricity": -V("res_compression")}, factor_out={H2: 1.0},
            factor_keep={H2: 0.0}, invest_cost_energy=V("res_energie"), invest_cost_power=V("res_puissance"),
            fixed_cost_energy=V("res_fixe_energie"), fixed_cost_power=V("res_fixe_puissance"),
            life_span=int(V("res_duree")), finance_rate=V("taux")))
    return out


def crochet_rampe(rampes: dict[str, float]):
    """Crochet de :func:`pommes_cases.solve.solve_with_extra_constraints` : la rampe du mélange, site par site.

    ``rampes`` : ``{site: r}``. Pour chaque mode ``m`` du four et chaque heure ``t`` (l'heure 0 suit la dernière) :
    ``|P_m(t) − P_m(t−1)| ≤ r × D``, où ``D`` est la production horaire. Avec ``r = 0``, le mélange est constant
    toute l'année. Les sites absents de ``rampes`` n'ont pas de rampe.
    """

    def hook(lp, params):
        pw = lp.variables["operation_conversion_power"]
        d = production_horaire()
        for i, (site, r) in enumerate(rampes.items()):
            for m in MODES:
                # drop=True : sans quoi chaque terme garde sa coordonnée conversion_tech (conflit en linopy 0.10)
                P = pw.sel(area=site, conversion_tech=m, drop=True)
                dP = P - P.roll(hour=1)
                lp.add_constraints(dP <= r * d, name=f"rampe_haut_{i}_{m}")
                lp.add_constraints(dP >= -r * d, name=f"rampe_bas_{i}_{m}")

    return hook


def resoudre(sites: list[Site], quiet: bool = True) -> tuple[pd.DataFrame, dict]:
    """Résout tous les ``sites`` dans une seule résolution (même année cible) ; une ligne de résultats par site."""
    annees = {s.serie.annee for s in sites}
    if len(annees) != 1:
        raise ValueError(f"une seule année cible par résolution, pas {sorted(annees)}")
    annee = annees.pop()
    d = np.full(N_HOURS, production_horaire())
    cache, specs, rampes, combustibles = {}, {}, {}, {}
    for s in sites:
        if s.serie.label not in cache:
            cache[s.serie.label] = s.serie.prix()
        gaz, co2 = gaz_et_co2(H, s.serie.jeu, s.serie.scenario, annee)
        co2 = co2 if s.co2 is None else float(s.co2)
        combustibles[s.nom] = (gaz, co2)
        s.infos.update(gaz=gaz, co2=co2, seuil_h2=seuil_hydrogene(gaz, co2, annee))
        specs[s.nom] = {"electricite": cache[s.serie.label], "achats": {"methane": gaz}, "demande": (ACIER, d)}
        r = taux_rampe(s.rampe)
        if r is not None:
            rampes[s.nom] = r
    durees = (int(V("elec_duree")), int(V("res_duree")))
    model, areas = site_model("cas_K", specs, resources=["electricity", "methane", H2, ACIER], year=annee,
                              life_spans=durees)
    with model.context():
        for s in sites:
            for c in _composants(s, *combustibles[s.nom]):
                areas[s.nom].add_component(c)
    lp = solve_with_extra_constraints(model, crochet_rampe(rampes) if rampes else None, quiet=quiet)
    return _lire(lp, sites, d, cache, annee), {**model.solve_times, "variables": int(lp.nvars),
                                              "contraintes": int(lp.ncons)}


def _par_site(sol, var: str, dim: str, nom: str) -> pd.Series:
    if var not in sol or nom not in sol[var].coords[dim]:
        return pd.Series(dtype=float)
    da = sol[var].sel({dim: nom})
    return da.sum([x for x in da.dims if x != "area"]).to_pandas()


def profil(sol, site: str, tech: str) -> np.ndarray:
    """Production horaire d'une technologie de conversion d'un site (8 760 valeurs)."""
    return sol["operation_conversion_power"].sel(area=site, conversion_tech=tech).values.ravel()


def fenetre(p: np.ndarray) -> int:
    """Première heure (à minuit) des 14 jours où le prix varie le plus (écart-type) : la fenêtre de la page."""
    debuts = range(0, N_HOURS - FENETRE + 1, 24)
    return max(debuts, key=lambda h: float(np.std(p[h:h + FENETRE])))


def par_decile(p: np.ndarray, x: np.ndarray) -> list[float]:
    """Moyenne de ``x`` dans chaque décile du prix ``p`` (du moins cher au plus cher)."""
    rang = np.argsort(np.argsort(p, kind="stable"), kind="stable")
    dec = rang * 10 // len(p)
    return [float(x[dec == k].mean()) for k in range(10)]


def _lire(lp, sites, d, cache, annee) -> pd.DataFrame:
    sol = lp.solution
    couts = site_costs(lp)
    t_an = d.sum()
    get = lambda var, dim, n: _par_site(sol, var, dim, n)  # noqa: E731
    cap_e = get("planning_conversion_power_capacity", "conversion_tech", _ELEC)
    cap_r = get("planning_storage_energy_capacity", "storage_tech", _RES)
    rows = []
    for s in sites:
        c = couts.loc[s.nom]
        p = cache[s.serie.label]
        part = {m: profil(sol, s.nom, m) / d for m in MODES}
        e = profil(sol, s.nom, _ELEC)
        e_mw = float(cap_e.get(s.nom, 0.0))
        ch = np.abs(np.diff(np.r_[part["four_h2"][-1], part["four_h2"]]))
        gaz_mwh = float((part["four_gaz"] * V("gaz_par_t") + part["four_captage"] * V("gaz_par_t_captage")) @ d)
        emis = float((part["four_gaz"] * V("co2_mode_gaz") + part["four_captage"] * V("co2_mode_captage")) @ d)
        row = {
            "site": s.nom, "config": s.config, "electrolyseur": s.electrolyseur, "rampe": str(s.rampe),
            "reservoir": s.reservoir, "jeu": s.serie.jeu, "scenario": s.serie.scenario, "annee": annee,
            "meteo": s.serie.meteo, **s.infos,
            "cout_t": float(c["total"]) / t_an,  # €/t d'acier, tout compris (annuités, énergie, CO₂)
            **{f"{k}_t": float(v) / t_an for k, v in c.items() if k != "total"},
            "electrolyseur_mw_h2": e_mw, "electrolyseur_mw_e": e_mw * conso(annee),
            "reservoir_mwh": float(cap_r.get(s.nom, 0.0)),
            "reservoir_h": float(cap_r.get(s.nom, 0.0)) / (production_horaire() * V("h2_par_t")),
            **{f"part_{m[5:]}": float(part[m].mean()) for m in MODES},
            "facteur_charge": float(e.mean() / e_mw) if e_mw > 1e-6 else 0.0,
            "prix_paye_h2": float((p * e).sum() / e.sum()) if e.sum() > 1e-6 else None,
            "prix_moyen": float(p.mean()),
            "heures_tout_h2": int((part["four_h2"] > 0.99).sum()),
            "heures_sans_h2": int((part["four_h2"] < 0.01).sum()),
            "heures_mixtes": int(((part["four_h2"] >= 0.01) & (part["four_h2"] <= 0.99)).sum()),
            "heures_sous_seuil": int((p < s.infos["seuil_h2"]).sum()),
            "bascules": float(ch.sum() / 2),  # nombre équivalent d'allers (0 → 1) du mode hydrogène
            "emissions_t": emis / t_an, "gaz_mwh_t": gaz_mwh / t_an,
            "h2_par_decile": par_decile(p, part["four_h2"]),
        }
        if s.trace is not None:
            w = slice(s.trace, s.trace + FENETRE)
            row.update(fenetre_debut=s.trace, fenetre_prix=p[w].round(1).tolist(),
                       fenetre_h2=part["four_h2"][w].round(3).tolist(),
                       fenetre_captage=part["four_captage"][w].round(3).tolist(),
                       fenetre_electrolyseur=(e[w] / max(e_mw, 1e-9)).round(3).tolist())
        rows.append(row)
    return pd.DataFrame(rows)


def valeur_flexibilite(df: pd.DataFrame) -> pd.Series:
    """€/t épargnés par rapport au four figé sans réservoir, même série, même CO₂, même électrolyseur.

    ``df`` : lignes de :func:`resoudre` (ou de ``results.json``) ; NaN si la référence n'est pas dans ``df``.
    """
    cle = ["jeu", "scenario", "annee", "meteo", "co2", "electrolyseur"]
    ref = df[(df.rampe == "fige") & (~df.reservoir.astype(bool))].set_index(cle).cout_t
    ref = ref[~ref.index.duplicated()]
    idx = pd.MultiIndex.from_frame(df[cle])
    return pd.Series(ref.reindex(idx).to_numpy() - df.cout_t.to_numpy(), index=df.index)


def sites_rampes(serie: Serie, prefixe: str = "", rampes=RAMPES, reservoir=(False,), electrolyseur="fixe",
                 famille: str | None = None, **kw) -> list[Site]:
    """Un site par rampe (et par choix de réservoir) face à une même série."""
    return [Site(f"{prefixe}{electrolyseur}|{r}|{'reservoir' if res else 'sans'}", serie, rampe=r, reservoir=res,
                 electrolyseur=electrolyseur, infos={"famille": famille} if famille else {}, **kw)
            for res in reservoir for r in rampes]


if __name__ == "__main__":  # un point : TYNDP 2026 NT+, 2030, électrolyseur fixé, les cinq rampes, avec et sans réservoir
    import logging

    logging.disable(logging.WARNING)
    df, t = resoudre(sites_rampes(central("tyndp2026", 2030), reservoir=(False, True)))
    df["valeur_flex"] = valeur_flexibilite(df)
    print(df[["config", "cout_t", "valeur_flex", "part_h2", "part_gaz", "part_captage", "reservoir_h", "facteur_charge",
              "prix_paye_h2", "heures_mixtes", "bascules", "emissions_t", "seuil_h2"]].round(3).to_string(index=False))
    print({k: round(v, 1) if isinstance(v, float) else v for k, v in t.items()})
