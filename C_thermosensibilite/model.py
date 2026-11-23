"""Cas C — Thermosensibilité : que coûte la pointe d'hiver, selon la météo ? Le modèle.

Un dispatch horaire de la France en 2035, parc fixé (TYNDP 2026 NT+, :mod:`pommes_cases.systeme_fr`), rejoué sur
les **30 années météo** (WS) du TYNDP 2026 : facteurs de charge et température de chaque WS (``data/meteo``).

**La demande de chaque WS.** Le TYNDP ne publie la demande que pour 3 WS. On la sépare en une part fixe et une part
thermosensible par une régression sur ces 3 WS (:func:`decomposition`) : calendrier (heure de la semaine, mois) +
chauffage (degrés-heures sous 15 °C d'une température lissée, avec un gradient par heure du jour, et deux pentes en
plus sous 5 °C et 0 °C) + climatisation (degrés-heures au-dessus de 20 °C). La demande d'un autre WS est la part
fixe plus la part thermosensible recalculée sur sa température (:func:`demande`). Les années de calage ne descendent
pas sous −4,1 °C (température lissée) : plus froid, la régression extrapole (:func:`validation_croisee` la contrôle,
un WS laissé de côté).

**Le levier : des pompes à chaleur à la place des chaudières au gaz et au fioul** (:func:`pac`). La chaleur que
fournissaient ces chaudières (énergie finale × rendement) est fournie par des PAC, au COP horaire du TYNDP 2026
(fonction de la température) ; elle suit le profil horaire des **degrés-heures** de la régression (la part chauffage
« de base », :meth:`Decomposition.chauffage_base`), sans les pentes sous 5 et 0 °C : celles-ci sont électriques (le
COP des PAC déjà dans la demande du TYNDP qui baisse, l'appoint résistif qui s'allume), les garder puis diviser par
COP(t) compterait deux fois la baisse du COP. ``part`` = la part du chauffage fossile de 2023 qui passe aux PAC.

**Le second levier : la thermosensibilité nationale d'hiver S** (GW/°C, :func:`thermosensibilite`, mesurée comme RTE :
pente de la demande journalière sur la température journalière, jours sous 15 °C). C'est le lien avec l'outil « parc
bâti » du parcours, qui donne S pour un scénario de parc (rénovation, sobriété, PAC, hybrides) : la part chauffage de
la demande native est multipliée par le facteur qui donne S en médiane des 30 années météo (:func:`facteur_chauffage`),
sans PAC ajoutées. La demande TYNDP 2035 telle quelle a S ≈ 2,2 GW/°C.

**Le reste de la demande** : la recharge des VE du TYNDP (telle qu'il l'a pilotée, moyenne des 3 WS) ; les
électrolyseurs consomment quand le prix est bas (valeur de l'hydrogène calée, :mod:`pommes_cases.systeme_fr`).

**Les voisins** (:class:`pommes_cases.systeme_fr.Echanges`) : prix horaire des six voisins du TYNDP 2026 NT+, moyenné
heure par heure sur les trois WS publiés — les voisins n'ont donc **pas** la météo du WS français, ils n'ont pas
froid en même temps que la France ; ou France isolée (aucun échange), la borne pessimiste.

**La puissance qui manque** (:func:`pommes_cases.systeme_fr.peak_hook`) : le délestage maximal de chaque année est
rendu unique par une variable ``z_y ≥ délestage(h, y)`` pénalisée de 0,01 €/MW ; sans elle, lacs et STEP déplacent le
délestage à coût égal et son maximum n'est pas défini. ``z_y`` est la capacité ferme qui manque pour ne rien délester.
"""

from __future__ import annotations

import sys
import time
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd

ICI = Path(__file__).resolve().parent
REPO = ICI.parent
sys.path.insert(0, str(REPO))
from pommes_cases import systeme_fr as S  # noqa: E402
from pommes_cases.hypotheses import load_hypotheses  # noqa: E402
from pommes_cases.meteo import load_meteo, meteos  # noqa: E402
from pommes_cases.solve import solve_with_extra_constraints  # noqa: E402

H = load_hypotheses(ICI / "hypotheses.yaml")
V = lambda k: float(H.value(k))  # noqa: E731
ANNEE = int(V("annee"))
N = 8760


# --------------------------------------------------------------------------- demande


def lisse(t: np.ndarray, tau: float) -> np.ndarray:
    """Température lissée (moyenne exponentielle, constante de temps ``tau`` heures) : l'inertie des bâtiments."""
    if tau <= 0:
        return np.asarray(t, float)
    a, out = 1 / tau, np.empty(len(t))
    out[0] = t[:168].mean()
    for i in range(1, len(t)):
        out[i] = out[i - 1] + a * (t[i] - out[i - 1])
    return out


def _regresseurs(t: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """(calendrier, chauffage, climatisation) : les colonnes de la régression pour une température horaire."""
    ts = lisse(t, V("tau"))
    hod = np.eye(24)[np.arange(N) % 24]
    cal = np.column_stack([np.eye(168)[np.arange(N) % 168], np.eye(12)[np.minimum(np.arange(N) // 730, 11)][:, 1:]])
    ch = np.column_stack([np.maximum(0, V("seuil_chauffage") - ts)[:, None] * hod,
                          np.maximum(0, V("seuil_pente_1") - ts), np.maximum(0, V("seuil_pente_2") - ts)])
    cl = np.maximum(0, ts - V("seuil_clim"))[:, None] * hod
    return cal, ch, cl


@dataclass
class Decomposition:
    base: np.ndarray            # part fixe (MW), 8 760 h
    coef_chauffage: np.ndarray
    coef_clim: np.ndarray
    r2: float
    rmse_mw: float

    def chauffage(self, t: np.ndarray) -> np.ndarray:
        """Part chauffage de la demande électrique (MW) : degrés-heures et pentes sous 5 et 0 °C."""
        return _regresseurs(t)[1] @ self.coef_chauffage

    def chauffage_base(self, t: np.ndarray) -> np.ndarray:
        """Les degrés-heures seuls (MW) : la part chauffage sans les pentes sous 5 et 0 °C, profil de la chaleur."""
        return _regresseurs(t)[1][:, :24] @ self.coef_chauffage[:24]

    def clim(self, t: np.ndarray) -> np.ndarray:
        return _regresseurs(t)[2] @ self.coef_clim

    def gradient(self, t: np.ndarray) -> float:
        """Gradient moyen du chauffage (MW/°C) sur les heures d'hiver (température lissée sous 15 °C)."""
        ts = lisse(t, V("tau"))
        h = ts < V("seuil_chauffage")
        return float(np.polyfit(ts[h], self.chauffage(t)[h], 1)[0])


def decomposition(annee: int = ANNEE, ws: list[str] | None = None) -> Decomposition:
    """Régression de la demande native du TYNDP (3 WS publiés, ou ``ws``) sur la température de chaque WS."""
    ws = ws or S.ws_publies(annee)
    d = [S.horaire(annee, w)["demande_native"].to_numpy(float) for w in ws]
    t = [temperature(annee, w) for w in ws]
    blocs = [_regresseurs(x) for x in t]
    a = np.vstack([np.column_stack(b) for b in blocs])
    y = np.concatenate(d)
    coef, *_ = np.linalg.lstsq(a, y, rcond=None)
    r = y - a @ coef
    n_cal, n_ch = blocs[0][0].shape[1], blocs[0][1].shape[1]
    c_ch, c_cl = coef[n_cal:n_cal + n_ch], coef[n_cal + n_ch:]
    base = np.mean([di - b[1] @ c_ch - b[2] @ c_cl for di, b in zip(d, blocs)], axis=0)
    return Decomposition(base=base, coef_chauffage=c_ch, coef_clim=c_cl, r2=float(1 - r.var() / y.var()),
                         rmse_mw=float(r.std()))


def validation_croisee(annee: int = ANNEE) -> list[dict]:
    """Un WS publié laissé de côté : régression sur les deux autres, R² et écart de la demande prédite sur celui-là."""
    ws, out = S.ws_publies(annee), []
    for w in ws:
        dec = decomposition(annee, [x for x in ws if x != w])
        t = temperature(annee, w)
        d, y = demande(dec, t), S.horaire(annee, w)["demande_native"].to_numpy(float)
        e2 = float(((y - d) ** 2).mean())
        out.append({"ws": w, "r2": 1 - e2 / float(y.var()), "rmse_gw": e2 ** 0.5 / 1e3,
                    "energie_gap_twh": float((d - y).sum() / 1e6), "pointe_gap_gw": float((d.max() - y.max()) / 1e3),
                    "t_lissee_min": float(lisse(t, V("tau")).min())})
    return out


def hiver(n: int = N) -> np.ndarray:
    """Les heures « d'hiver » d'une année simulée : janvier-février et décembre de la même année (voir hypotheses.yaml)."""
    return np.r_[0:59 * 24, 334 * 24:n]


def temperature(annee: int, ws: str) -> np.ndarray:
    return load_meteo("FR", annee, ws)["temperature"].to_numpy().astype(float)


def tous_les_ws(annee: int = ANNEE) -> list[str]:
    return meteos("FR", annee)


def demande(dec: Decomposition, t: np.ndarray) -> np.ndarray:
    """Demande native (hors VE, électrolyse et PAC ajoutées) d'une année météo de température ``t`` (MW)."""
    return dec.base + dec.chauffage(t) + dec.clim(t)


# --------------------------------------------------------------------------- thermosensibilité nationale


def thermosensibilite(d: np.ndarray, t: np.ndarray) -> float:
    """Thermosensibilité nationale d'hiver (GW/°C) d'une demande horaire ``d`` (MW), mesurée comme RTE et comme l'outil
    « parc bâti » du parcours : pente de la demande journalière sur la température journalière, jours sous 15 °C,
    sans correction de calendrier (comptée positive : les GW de plus par degré de moins)."""
    dj, tj = np.asarray(d, float).reshape(-1, 24).mean(1) / 1e3, np.asarray(t, float).reshape(-1, 24).mean(1)
    h = tj < V("seuil_chauffage")
    return -float(np.polyfit(tj[h], dj[h], 1)[0])


def facteur_chauffage(dec: Decomposition, s_cible: float, annee: int = ANNEE) -> float:
    """Le facteur k de la part chauffage de la demande native (:attr:`Decomposition.coef_chauffage`, pentes sous 5 et
    0 °C comprises) qui donne la thermosensibilité ``s_cible`` en médiane des 30 années météo.

    S d'une année est affine en k (la demande l'est) : S_i(k) = a_i + b_i·k ; la médiane se résout par dichotomie.
    """
    ab = []
    for w in tous_les_ws(annee):
        t = temperature(annee, w)
        s0 = thermosensibilite(dec.base + dec.clim(t), t)
        ab.append((s0, thermosensibilite(demande(dec, t), t) - s0))
    a, b = np.array(ab).T
    lo, hi = 0.0, 20.0
    for _ in range(60):
        k = (lo + hi) / 2
        lo, hi = (k, hi) if np.median(a + b * k) < s_cible else (lo, k)
    return (lo + hi) / 2


def a_l_echelle(dec: Decomposition, k: float) -> Decomposition:
    """La décomposition dont la part chauffage est multipliée par ``k`` (la climatisation ne bouge pas)."""
    return Decomposition(base=dec.base, coef_chauffage=dec.coef_chauffage * k, coef_clim=dec.coef_clim, r2=dec.r2,
                         rmse_mw=dec.rmse_mw)


# --------------------------------------------------------------------------- pompes à chaleur


def W(k: str, variante: dict | None = None) -> float:
    """La valeur ``k`` de ``hypotheses.yaml``, ou celle de la ``variante`` (sensibilité : ``{id: valeur}``)."""
    return float((variante or {}).get(k, V(k)))


def _t_cop_min(coef: list[float]) -> float:
    """La température sous laquelle la cubique du COP cesse de décroître (son minimum entre −40 et 0 °C, sinon −40)."""
    r = [x.real for x in np.roots(np.polyder(coef)) if abs(x.imag) < 1e-12 and -40 <= x.real <= 0
         and np.polyval(np.polyder(coef, 2), x.real) > 0]
    return max(r) if r else -40.0


def cop(t: np.ndarray, annee: int = ANNEE, variante: dict | None = None) -> np.ndarray:
    """COP horaire des PAC du TYNDP 2026 (France), cubique de la température pondérée population.

    Variante ``{"cop_m10": c}`` (sensibilité « PAC du parc existant par grand froid ») : le COP est multiplié par un
    facteur qui vaut 1 au-dessus de ``sens_cop_pivot`` (7 °C) et décroît linéairement jusqu'à ``c / COP(−10 °C)`` à
    −10 °C (prolongé en dessous).

    La cubique ajustée sur le TYNDP est presque une parabole, dont le minimum (2,50 vers −12 °C en 2035) tombe sous
    l'heure la plus froide des 30 WS (−10,6 °C) : plus froid, le COP est tenu à ce minimum au lieu de remonter.
    """
    p = S.parc(annee)
    coef = [p["cop_a3"], p["cop_a2"], p["cop_a1"], p["cop_a0"]]
    poly = lambda x: np.polyval(coef, np.maximum(x, _t_cop_min(coef)))  # noqa: E731
    c = poly(np.asarray(t, float))
    if variante and "cop_m10" in variante:
        t0, c10 = V("sens_cop_pivot"), float(poly(-10.0))
        c = c * (1 - (1 - variante["cop_m10"] / c10) * np.clip((t0 - np.asarray(t, float)) / (t0 + 10), 0, None))
    return c


def chaleur_fossile_twh(variante: dict | None = None) -> float:
    """Chaleur que fournissaient les chaudières au gaz et au fioul en 2023 (TWh_th) : énergie finale × rendement."""
    return (W("fossile_residentiel", variante) + W("fossile_tertiaire", variante)) * W("rendement_chaudiere", variante)


@dataclass
class Normalisation:
    """Chauffage annuel moyen sur les 30 WS : la chaleur des PAC vaut ``chaleur`` pour une année météo moyenne."""

    chauffage_moyen_mwh: float


def normalisation(dec: Decomposition, annee: int = ANNEE) -> Normalisation:
    return Normalisation(float(np.mean([dec.chauffage_base(temperature(annee, w)).clip(0).sum()
                                        for w in tous_les_ws(annee)])))


def pac(dec: Decomposition, norm: Normalisation, t: np.ndarray, part: float, annee: int = ANNEE,
        variante: dict | None = None) -> np.ndarray:
    """Électricité des PAC qui remplacent ``part`` du chauffage fossile (MW, 8 760 h), pour la température ``t``."""
    if part == 0:
        return np.zeros(N)
    return chaleur(dec, norm, t, part, variante) / cop(t, annee, variante)


def chaleur(dec: Decomposition, norm: Normalisation, t: np.ndarray, part: float,
            variante: dict | None = None) -> np.ndarray:
    """Chaleur fournie par les PAC (MW_th, 8 760 h) : ``part`` de la chaleur fossile, au profil des degrés-heures."""
    return part * chaleur_fossile_twh(variante) * 1e6 * dec.chauffage_base(t).clip(0) / norm.chauffage_moyen_mwh


def combustible_evite_meur(part: float, annee: int = ANNEE, variante: dict | None = None) -> tuple[float, float]:
    """(TWh, M€/an) : le gaz et le fioul que les chaudières ne brûlent plus, au gaz et au CO₂ du TYNDP de l'année."""
    p = S.parc(annee)
    twh = part * (W("fossile_residentiel", variante) + W("fossile_tertiaire", variante))
    return twh, twh * (p["prix_gaz"] + p["co2_ccgt"] * p["prix_co2"])


def cout_tac() -> float:
    """Coût annuel d'un MW de turbine à combustion (k€/MW/an) : annuité de l'investissement + coût fixe."""
    t, n = V("tac_taux"), V("tac_duree")
    return (t / (1 - (1 + t) ** -n) * V("tac_invest") + V("tac_fixe")) / 1000


def cout_variable_tac(annee: int = ANNEE) -> float:
    """Coût variable d'une TAC au gaz (€/MWh) : gaz et CO₂ du TYNDP 2026 de l'année, rendement d'une OCGT neuve."""
    p = S.parc(annee)
    return (p["prix_gaz"] + p["co2_ocgt"] * p["prix_co2"]) / p["rendement_ocgt"] + p["variable_ocgt"]


# --------------------------------------------------------------------------- résolution


def echanges(voisins: str) -> S.Echanges:
    if voisins == "isolee":
        return S.Echanges(prix=0.0, pente=0.0, ntc_import_gw=0.0, ntc_export_gw=0.0)
    return S.Echanges.tyndp(ANNEE, None, V("echanges_pente"))


def prime_echanges(lp, ech: S.Echanges, y: int) -> float:
    """Prime des paliers d'échange de l'année ``y`` (€) : dans l'objectif du solveur, hors du coût d'exploitation."""
    tot = 0.0
    for nom, ntc in (("import", ech.ntc_import_gw), ("export", ech.ntc_export_gw)):
        if ntc <= 0:
            continue
        w = ntc * 1000 / ech.paliers
        prime = ech.pente / 1000 * w * (np.arange(ech.paliers) + 0.5)
        tot += float((lp.solution[f"palier_{nom}"].sel(year_op=y).sum("hour").values * prime).sum())
    return tot


def resoudre(ws_list: list[str], part: float, voisins: str = "moyens", dec: Decomposition | None = None,
             norm: Normalisation | None = None, extraits: tuple[str, ...] = (),
             pointe: str = "minmax", variante: dict | None = None, s_cible: float | None = None
             ) -> tuple[pd.DataFrame, dict, dict]:
    """Les années météo ``ws_list`` (une année d'exploitation chacune) dans une résolution.

    ``pointe`` : ``"minmax"`` (défaut, délestage maximal unique, :func:`pommes_cases.systeme_fr.peak_hook`), ``"tac"``
    (une TAC à investir dans chaque année, :func:`pommes_cases.systeme_fr.tac_hook` : la capacité choisie est
    ``tac_gw``) ou ``"aucune"`` (le programme d'avant : délestage maximal non unique). ``variante`` : des valeurs
    d'hypothèses remplacées (sensibilités : ``rendement_chaudiere``, ``fossile_tertiaire``, ``cop_m10``). ``s_cible``
    : la thermosensibilité nationale d'hiver (GW/°C, :func:`thermosensibilite`) que donne la part chauffage de la
    demande native, mise à l'échelle par :func:`facteur_chauffage` ; à prendre avec ``part = 0`` (S contient déjà
    toute l'électrification du chauffage). La normalisation reste celle de ``dec`` avant la mise à l'échelle : avec
    ``part > 0``, la chaleur des PAC suit le facteur, comme une rénovation.
    Renvoie (bilan par WS, temps et taille de la résolution, extraits horaires des WS de ``extraits`` : deux semaines
    autour de l'heure la plus froide).
    """
    dec = dec or decomposition()
    norm = norm or normalisation(dec)
    k = 1.0 if s_cible is None else facteur_chauffage(dec, s_cible)
    dec = a_l_echelle(dec, k) if s_cible is not None else dec
    annees, pacs, ve = {}, {}, S.ve_tyndp(ANNEE)
    for i, w in enumerate(ws_list, start=1):
        t = temperature(ANNEE, w)
        pacs[i] = pac(dec, norm, t, part, variante=variante)
        annees[i] = S.systeme(ANNEE, w, demande=demande(dec, t) + ve + pacs[i])
        annees[i].infos.update({"ws": w, "part": part, "voisins": voisins})
    ech = echanges(voisins)
    if voisins != "isolee":
        pv = S.prix_voisins_moyen(ANNEE)
        ech = S.Echanges(prix={y: pv for y in annees}, pente=ech.pente, ntc_import_gw=ech.ntc_import_gw,
                         ntc_export_gw=ech.ntc_export_gw)
    t0 = time.perf_counter()
    m = S.france_model("cas_C", annees, ANNEE, echanges=ech, valeur_h2=V("valeur_h2"), defaillance=V("defaillance"))
    crochet = {"minmax": S.peak_hook(V("epsilon_pointe")),
               "tac": S.tac_hook(cout_tac() * 1000, cout_variable_tac(), V("defaillance")), "aucune": None}[pointe]
    lp = solve_with_extra_constraints(m, S.hooks(S.exchange_hook(ech), S.lake_hook(annees), crochet))
    b = S.bilan(m, lp).drop(columns=["annee", "meteo"])
    prix = S.prix_horaires(lp)
    rows = []
    for y, an in annees.items():
        t = an.temperature
        p = pacs[y]
        hv = hiver()
        ev_twh, ev_meur = combustible_evite_meur(part, variante=variante)
        rows.append({"s_cible": s_cible, "k_chauffage": k,
                     "thermosensibilite": thermosensibilite(demande(dec, t) + p, t),
                     "pac_twh": p.sum() / 1e6, "pac_pointe_gw": p.max() / 1e3,
                     "combustible_evite_twh": ev_twh, "combustible_evite_meur": ev_meur,
                     "prix_pac": float((prix[y] * p).sum() / p.sum()) if p.sum() else None,
                     "prix_hiver": float(prix[y][hv].mean()),
                     "t_min": float(t.min()), "t_hiver": float(t[hv].mean()), "h_sous_m5": int((t < -5).sum()),
                     "t_lissee_min": float(lisse(t, V("tau")).min()),
                     "eolien_hiver": float(an.cf["eolien_terrestre"][hv].mean())})
        rows[-1]["prime_echanges_meur"] = prime_echanges(lp, ech, y) / 1e6
        if pointe == "tac":
            rows[-1]["tac_gw"] = float(lp.solution["tac_capacite"].sel(year_op=y)) / 1e3
            rows[-1]["tac_twh"] = float(lp.solution["tac_production"].sel(year_op=y).sum()) / 1e6
    b = pd.concat([b.reset_index(drop=True), pd.DataFrame(rows)], axis=1)
    ext = {}
    sol = lp.solution
    for y, an in annees.items():
        w = an.infos["ws"]
        if w not in extraits:
            continue
        k = int(np.argmin(lisse(an.temperature, 24)))
        sl = slice(max(0, k - 168), min(N, k + 168))
        g = sol["operation_conversion_power"].sel(area=S.ZONE, year_op=y)
        ext[w] = {"debut": sl.start, "temperature": an.temperature[sl].round(1).tolist(),
                  "demande": ((an.demande - pacs[y])[sl] / 1e3).round(2).tolist(),  # VE compris
                  "pac": (pacs[y][sl] / 1e3).round(2).tolist(),
                  "defaillance": (sol["operation_load_shedding_power"].sel(area=S.ZONE, resource=S.ELEC, year_op=y).values[sl] / 1e3).round(2).tolist(),
                  "import": (sol["operation_net_import_import"].sel(area=S.ZONE, resource=S.ELEC, year_op=y).values[sl] / 1e3).round(2).tolist(),
                  "nucleaire": (g.sel(conversion_tech="nucleaire").values[sl] / 1e3).round(2).tolist(),
                  "gaz": (sum(g.sel(conversion_tech=c).values for c in ("ccgt", "ocgt", "fioul"))[sl] / 1e3).round(2).tolist(),
                  "prix": np.minimum(prix[y][sl], 3000).round(1).tolist()}
    info = {**m.solve_times, "variables": int(lp.nvars), "contraintes": int(lp.ncons), "annees": len(annees),
            "total_s": time.perf_counter() - t0}
    return b, info, ext


if __name__ == "__main__":  # un point : WS037 et le WS le plus froid, sans et avec PAC, voisins moyens
    import logging

    logging.disable(logging.WARNING)
    dec = decomposition()
    print(f"régression : R² = {dec.r2:.3f}, écart-type des résidus {dec.rmse_mw / 1e3:.2f} GW, "
          f"gradient {dec.gradient(temperature(ANNEE, 'WS037')) / 1e3:.2f} GW/°C (WS037)")
    print(f"chaleur fossile 2023 : {chaleur_fossile_twh():.0f} TWh_th")
    for part in (0.0, 1.0):
        b, info, _ = resoudre(["WS037", "WS060"], part, dec=dec)
        print(b[["ws", "part", "pac_twh", "pac_pointe_gw", "pointe_demande_gw", "defaillance_gwh", "cout_systeme_meur",
                 "prix_moyen", "prix_hiver"]].round(1).to_string(index=False))
        print({k: round(v, 1) if isinstance(v, float) else v for k, v in info.items()})
