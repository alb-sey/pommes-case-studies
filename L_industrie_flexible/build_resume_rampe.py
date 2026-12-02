"""Cas L, mini-projet « rampe du nucléaire » — construit ``resume_rampe.html``, une page de synthèse des grilles
``results.json`` (sans rampe) et ``results_rampe<N>.json`` (``grid.py --rampe``, sans plancher).

Ne recalcule rien : lit les grilles, fait les moyennes sur les trois années météo (pente calée) et les embarque dans
``resume_rampe_modele.html``. Les grilles absentes sont laissées de côté.

    python L_industrie_flexible/build_resume_rampe.py      # → resume_rampe.html
"""

from __future__ import annotations

import json
from datetime import date

import pandas as pd

import model as M
from pommes_cases.results import read_results

RAMPES = (1.0, 0.75, 0.5, 0.25, 0.1, 0.05)
FL = list(M.FLEXIBLES)
TAILLES = (2.0, 4.0, 8.0, 12.0)
SYS = ("cout_objectif_meur", "prix_moyen", "heures_prix_bas", "prix_p10", "prix_p90", "heures_au_dessus_100",
       "nucleaire_twh", "import_twh", "export_twh", "defaillance_gwh", "ecretement_twh", "co2_total_mt")


def fichier(r: float):
    return M.ICI / ("results.json" if r >= 1 else f"results_rampe{r * 100:g}.json")


def grille(r: float) -> dict | None:
    f = fichier(r)
    if not f.exists():
        return None
    res = read_results(f)
    m = res["meta"]
    if m.get("rapide") or m.get("plancher_nucleaire"):
        return None
    F = pd.DataFrame(res["tables"]["france"])
    B = F[F.pente == M.PENTE]
    P = pd.DataFrame(res["tables"]["prix"])
    moy = lambda c, g, k: float(B[(B.config == c) & (B.gw == g)][k].mean())  # noqa: E731
    gain = B[(B.config != "rigide") & (B.gw > 0)].groupby(["config", "gw"]).gain_meur.mean()
    valeur = {}
    for c in FL:
        v = {"premier": float(P[P.jeu == "modele"][f"gain_eur_mwh_{c}"].mean())}
        v.update({f"{g:g}": moy(c, g, "gain_eur_mwh") for g in TAILLES})
        v["marg"] = float((gain[(c, 12.0)] - gain[(c, 8.0)]) * 1e6 / (4000 * M.N))
        v["cout"] = moy(c, 12.0, "cout_flex_eur_mwh")
        valeur[c] = v
    cas = [("rigide", 0.0)] + [(c, 12.0) for c in ["rigide", *FL]]
    systeme = {f"{c}|{g:g}": {k: moy(c, g, k) for k in SYS} for c, g in cas}
    mono = lambda c, g: [float(x) for x in pd.DataFrame(B[(B.config == c) & (B.gw == g)].monotone.tolist()).mean()]  # noqa: E731
    return {"rampe": r, "fichier": f.name, "date": m["date"], "n": len(res["resolutions"]), "valeur": valeur,
            "systeme": systeme, "mono0": mono("rigide", 0.0), "mono12": mono("electrolyse_reservoir", 12.0)}


def main() -> None:
    grilles = [g for g in (grille(r) for r in RAMPES) if g]
    for g in grilles:
        print(f"rampe {g['rampe']:.0%}/h : {g['fichier']} ({g['n']} résolutions, {g['date']})")
    data = {"grilles": grilles, "construit": date.today().isoformat(), "nuc_gw": M.S.parc(M.ANNEE)["capacite_nucleaire"] / 1e3}
    html = (M.ICI / "resume_rampe_modele.html").read_text(encoding="utf-8")
    html = html.replace("/*__DONNEES__*/null", json.dumps(data, ensure_ascii=False, allow_nan=False).replace("</", "<\\/"))
    out = M.ICI / "resume_rampe.html"
    out.write_text(html, encoding="utf-8")
    print(f"{out.name} : {len(html.encode()) / 1e3:.0f} ko")


if __name__ == "__main__":
    main()
