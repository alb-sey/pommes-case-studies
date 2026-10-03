"""Construit `page.html`, la page « jouer » du cas : un fichier autonome (JS pur, données embarquées, FR/EN par
`?lang=en`), qui s'ouvre hors ligne.

Les curseurs ne recalculent rien : ils lisent les grilles du modèle réduit (`grille.py`), une valeur par année
climatique, et interpolent linéairement en CAPEX entre les points de la grille.
Usage : `python build_page.py` → `page.html`.
"""
from __future__ import annotations

import json
import subprocess
from datetime import date

import yaml

import analyse
import fos_case as fc
import grille as gr


def donnees_stockage() -> dict:
    G = analyse.grille("stockage")
    v = {}
    for (g, d, vol), s in G.groupby(["gaz", "demande_kt", "volume_max_gwh"]):
        lignes = []
        for c in gr.CAPEX_BALAYAGE:
            t = s[s.capex == c].set_index("annee").reindex(list(fc.ANNEES))
            lignes.append({"kg": t.valeur_eur_par_kg.round(4).tolist(), "part": t.part_cout.round(4).tolist(),
                           "sans": t.cout_sans_eur_par_kg.round(3).tolist()})
        v[f"{g}|{d:g}|{vol:g}"] = lignes
    return {"capex": list(gr.CAPEX_BALAYAGE), "demandes": list(gr.DEMANDES_KT), "volumes": list(gr.VOLUMES_GWH),
            "gaz": list(fc.GAZ), "v": v}


def donnees_hybride() -> dict:
    G = analyse.obligation_reduit()
    h = {}
    for (n, g, cav), s in G.groupby(["niveau_capex", "gaz", "avec_cavite"]):
        lignes = []
        for f in gr.PARTS:
            t = s[s.obligation == f].set_index("annee").reindex(list(fc.ANNEES))
            lignes.append({"ht": t.surcout_hors_taxe_meur_an.round(2).tolist(),
                           "ev": t.evite_kt.round(2).tolist()})
        h[f"{n}|{g}|{int(cav)}"] = lignes
    return {"niveaux": [[n, *fc.NIVEAUX[n]] for n in fc.NIVEAUX], "parts": list(gr.PARTS), "gaz": list(fc.GAZ),
            "h": h, "sans_reformeur": gr.SANS_REFORMEUR}


def hypotheses() -> list[dict]:
    H = yaml.safe_load((fc.ICI / "hypotheses.yaml").read_text())
    out = []
    for bloc in ("demande", "electricite", "electrolyseur", "cavite_manosque", "secours", "gaz_et_carbone"):
        for h in H[bloc]:
            out.append({k: str(h.get(k, "")) for k in ("nom", "valeur", "unite", "source", "statut")})
    return out


def main() -> None:
    paquet = json.loads((fc.DATA / "datapackage.json").read_text())
    meta = {"date": date.today().isoformat(), "regles": paquet.get("regles_parametriques_etiquette", paquet["regles_parametriques_commit"]),
            "sha_prix": paquet["resources"][0]["sha256"][:12],
            "commit": subprocess.run(["git", "-C", str(fc.ICI), "rev-parse", "--short", "HEAD"], capture_output=True,
                                     text=True).stdout.strip() or "hors git"}
    data = {"S": donnees_stockage(), "H": donnees_hybride(), "hyp": hypotheses(), "meta": meta,
            "annees": [a[2:] for a in fc.ANNEES]}
    page = (fc.ICI / "page_modele.html").read_text().replace("/*__DONNEES__*/null",
                                                             json.dumps(data, ensure_ascii=False, separators=(",", ":")))
    (fc.ICI / "page.html").write_text(page)
    print(f"page.html : {len(page) / 1e3:.0f} ko")


if __name__ == "__main__":
    main()
