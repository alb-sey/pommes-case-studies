"""Cas C — Thermosensibilité : que coûte la pointe d'hiver, selon la météo ? Le modèle.

Un dispatch horaire de la France en 2035, parc fixé (TYNDP 2026 NT+, :mod:`pommes_cases.systeme_fr`), rejoué sur
les **30 années météo** (WS) du TYNDP 2026 : facteurs de charge et température de chaque WS (``data/meteo``).

**La demande de chaque WS.** Le TYNDP ne publie la demande que pour 3 WS. On la sépare en une part fixe et une part
thermosensible par une régression sur ces 3 WS (:func:`decomposition`) : calendrier (heure de la semaine, mois) +
chauffage (degrés-heures sous 15 °C d'une température lissée, avec un gradient par heure du jour, et deux pentes en
plus sous 5 °C et 0 °C) + climatisation (degrés-heures au-dessus de 20 °C). La demande d'un autre WS est la part
fixe plus la part thermosensible recalculée sur sa température (:func:`demande`).

**Le levier : des pompes à chaleur à la place des chaudières au gaz et au fioul** (:func:`pac`). La chaleur que
fournissaient ces chaudières (énergie finale × rendement) est fournie par des PAC, au COP horaire du TYNDP 2026
(fonction de la température) ; elle suit le profil horaire du chauffage de la régression. ``part`` = la part du
chauffage fossile de 2023 qui passe aux PAC.

**Le reste de la demande** : la recharge des VE du TYNDP (telle qu'il l'a pilotée, moyenne des 3 WS) ; les
électrolyseurs consomment quand le prix est bas (valeur de l'hydrogène calée, :mod:`pommes_cases.systeme_fr`).

**Les voisins** (:class:`pommes_cases.systeme_fr.Echanges`) : prix horaire des six voisins du TYNDP 2026 NT+, moyenné
heure par heure sur les trois WS publiés — les voisins n'ont donc **pas** la météo du WS français, ils n'ont pas
froid en même temps que la France ; ou France isolée (aucun échange), la borne pessimiste.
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
                          np.maximum(0, 5 - ts), np.maximum(0, 0 - ts)])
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
        return _regresseurs(t)[1] @ self.coef_chauffage

    def clim(self, t: np.ndarray) -> np.ndarray:
        return _regresseurs(t)[2] @ self.coef_clim

    def gradient(self, t: np.ndarray) -> float:
        """Gradient moyen du chauffage (MW/°C) sur les heures d'hiver (température lissée sous 15 °C)."""
        ts = lisse(t, V("tau"))
        h = ts < V("seuil_chauffage")
        return float(np.polyfit(ts[h], self.chauffage(t)[h], 1)[0])


def decomposition(annee: int = ANNEE) -> Decomposition:
    """Régression de la demande native du TYNDP (3 WS publiés) sur la température de chaque WS."""
    ws = S.ws_publies(annee)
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


def temperature(annee: int, ws: str) -> np.ndarray:
    return load_meteo("FR", annee, ws)["temperature"].to_numpy().astype(float)


def tous_les_ws(annee: int = ANNEE) -> list[str]:
    return meteos("FR", annee)


def demande(dec: Decomposition, t: np.ndarray) -> np.ndarray:
    """Demande native (hors VE, électrolyse et PAC ajoutées) d'une année météo de température ``t`` (MW)."""
    return dec.base + dec.chauffage(t) + dec.clim(t)


# --------------------------------------------------------------------------- pompes à chaleur


def cop(t: np.ndarray, annee: int = ANNEE) -> np.ndarray:
    """COP horaire des PAC du TYNDP 2026 (France), cubique de la température pondérée population."""
    p = S.parc(annee)
    return np.polyval([p["cop_a3"], p["cop_a2"], p["cop_a1"], p["cop_a0"]], t)


def chaleur_fossile_twh() -> float:
    """Chaleur que fournissaient les chaudières au gaz et au fioul en 2023 (TWh_th) : énergie finale × rendement."""
    return (V("fossile_residentiel") + V("fossile_tertiaire")) * V("rendement_chaudiere")


@dataclass
class Normalisation:
    """Chauffage annuel moyen sur les 30 WS : la chaleur des PAC vaut ``chaleur`` pour une année météo moyenne."""

    chauffage_moyen_mwh: float


def normalisation(dec: Decomposition, annee: int = ANNEE) -> Normalisation:
    return Normalisation(float(np.mean([dec.chauffage(temperature(annee, w)).clip(0).sum() for w in tous_les_ws(annee)])))


def pac(dec: Decomposition, norm: Normalisation, t: np.ndarray, part: float, annee: int = ANNEE) -> np.ndarray:
    """Électricité des PAC qui remplacent ``part`` du chauffage fossile (MW, 8 760 h), pour la température ``t``."""
    if part == 0:
        return np.zeros(N)
    chaleur = part * chaleur_fossile_twh() * 1e6 * dec.chauffage(t).clip(0) / norm.chauffage_moyen_mwh
    return chaleur / cop(t, annee)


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
    return S.Echanges.tyndp(ANNEE, None, S.PENTE_CALEE)


def resoudre(ws_list: list[str], part: float, voisins: str = "moyens", dec: Decomposition | None = None,
             norm: Normalisation | None = None, extraits: tuple[str, ...] = ()) -> tuple[pd.DataFrame, dict, dict]:
    """Les années météo ``ws_list`` (une année d'exploitation chacune) dans une résolution.

    Renvoie (bilan par WS, temps et taille de la résolution, extraits horaires des WS de ``extraits`` : deux semaines
    autour de l'heure la plus froide).
    """
    dec = dec or decomposition()
    norm = norm or normalisation(dec)
    annees, pacs, ve = {}, {}, S.ve_tyndp(ANNEE)
    for i, w in enumerate(ws_list, start=1):
        t = temperature(ANNEE, w)
        pacs[i] = pac(dec, norm, t, part)
        annees[i] = S.systeme(ANNEE, w, demande=demande(dec, t) + ve + pacs[i])
        annees[i].infos.update({"ws": w, "part": part, "voisins": voisins})
    ech = echanges(voisins)
    if voisins != "isolee":
        pv = S.prix_voisins_moyen(ANNEE)
        ech = S.Echanges(prix={y: pv for y in annees}, pente=ech.pente, ntc_import_gw=ech.ntc_import_gw,
                         ntc_export_gw=ech.ntc_export_gw)
    t0 = time.perf_counter()
    m = S.france_model("cas_C", annees, ANNEE, echanges=ech, valeur_h2=S.VALEUR_H2_CALEE, defaillance=V("defaillance"))
    lp = solve_with_extra_constraints(m, S.hooks(S.exchange_hook(ech), S.lake_hook(annees)))
    b = S.bilan(m, lp).drop(columns=["annee", "meteo"])
    prix = S.prix_horaires(lp)
    rows = []
    for y, an in annees.items():
        t = an.temperature
        p = pacs[y]
        hiver = np.r_[0:59 * 24, 334 * 24:N]
        rows.append({"pac_twh": p.sum() / 1e6, "pac_pointe_gw": p.max() / 1e3,
                     "prix_pac": float((prix[y] * p).sum() / p.sum()) if p.sum() else None,
                     "prix_hiver": float(prix[y][hiver].mean()),
                     "t_min": float(t.min()), "t_hiver": float(t[hiver].mean()), "h_sous_m5": int((t < -5).sum()),
                     "eolien_hiver": float(an.cf["eolien_terrestre"][hiver].mean())})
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
