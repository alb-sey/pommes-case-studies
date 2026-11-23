"""La grille du cas 2 : 30 résolutions, l'une après l'autre, dans un seul processus.

    python 02_resoudre/grid.py            # ≈ 25 min (durée mesurée : meta.duree_grille_s de results.json) ; reprend
                                          # où elle s'était arrêtée
    python 02_resoudre/grid.py --essai    # contrôle de la chaîne : une année météo, quelques travaux (≈ 2 min) ; n'écrit rien
    python 02_resoudre/grid.py --tables   # refait les tables depuis .grid_brut.json, sans rien résoudre
    python 02_resoudre/grid.py --neuf     # recommence tout, sans relire les résolutions déjà faites

Écrit ``results.json`` (tables, trace de chaque résolution, et dans ``meta`` les versions des bibliothèques,
l'empreinte sha256 des fichiers dont dépendent les résultats et la licence des données), ``results.csv`` (une ligne par
résolution) et ``residu_3_annees.csv`` (la demande résiduelle des trois années publiées, pour la méthode graphique sous
Excel) ; les deux CSV ont le point-virgule pour séparateur et la virgule décimale, pour un tableur réglé en français.
Les ``annees_coeur`` premières années de :func:`model.annees_meteo` (les trois publiées du TYNDP 2026 : WS032, WS037,
WS059) font le cœur ; 10 et 30 années, la taille. Les réglages (écart toléré de Benders, tailles des blocs, décalage,
points de la bande) sont lus dans ``hypotheses.yaml``.

**Rejouer une décision.** Chaque décision du cœur (monolithe compris) est rejouée au pas horaire, turbine et batteries
imposées, année par année (:func:`model.cout_decision`). Pour le monolithe, le rejeu doit redonner l'optimum : c'est le
contrôle de la façon de rejouer. Pour Benders, il doit redonner sa borne supérieure. Les blocs de 2 h sont aussi
décalés d'une heure (``decalage_blocs``) sous les deux futurs : leur décision dépend du calage des blocs sur les
pointes. La décision du cœur (monolithe, futur A, lacs en budget annuel) est enfin rejouée avec le budget hebdomadaire
des lacs, pour juger cette simplification avec le critère du cas : sa décision reste-t-elle dans la bande ?

**Reprise.** Après chaque résolution, ``.grid_brut.json`` (hors git) garde ce qui est fait et le commit du code. Une
relance sur le même commit, sans fichier suivi du cas modifié, relit ces résolutions et ne calcule que les manquantes ;
sinon elle recommence tout. ``.grid_brut.json`` est retiré le temps d'écrire ``results.json``, dont le commit est celui
de l'arbre au moment de l'écriture (:func:`pommes_cases.results.write_results`), puis remis : ``--tables`` s'en sert.

**Mémoire.** Chaque résolution donne le pic de mémoire du processus pendant qu'elle tourne (``memoire_go``, relevé
toutes les 20 ms par :class:`model.PicMemoire` ; sur macOS, l'empreinte physique, celle du Moniteur d'activité), dont
ce que le processus occupait déjà au départ (``memoire_depart_go``). Les résolutions de la taille (10 et 30 années)
viennent en dernier, la plus grosse à la fin. Une seule résolution lourde à la fois : pas de parallélisme.
"""

from __future__ import annotations

import csv
import hashlib
import json
import logging
import os
import subprocess
import sys
import time
from importlib.metadata import version
from pathlib import Path

ICI = Path(__file__).resolve().parent
sys.path[:0] = [str(ICI), str(ICI.parent)]
from pommes_cases.hypotheses import load_hypotheses  # noqa: E402

H = load_hypotheses(ICI / "hypotheses.yaml")
BRUT = ICI / ".grid_brut.json"
BANDE = {"A": tuple(H.value("bande_a")), "B": tuple(H.value("bande_b"))}  # turbines imposées (GW)
BLOCS = tuple(H.value("blocs"))
TOL = float(H.value("tol_fine"))  # l'écart toléré de Benders et de la multi-fidélité dans la grille
K = int(H.value("annees_coeur"))  # le nombre d'années météo du cœur
DECALAGE = int(H.value("decalage_blocs"))  # h : contrôle du calage des plus petits blocs
REJEU_LIBRE = (2, 3)  # blocs dont la turbine est aussi rejouée seule, batteries réoptimisées
# Ce dont dépendent les résultats (empreintes sha256 dans results.json), comme les cas C et 3
FICHIERS = ("02_resoudre/model.py", "02_resoudre/grid.py", "02_resoudre/hypotheses.yaml", "pommes_cases/systeme_fr.py",
            "pommes_cases/meteo.py", "C_thermosensibilite/model.py")


def travaux() -> list[dict]:
    """Les 30 travaux de la grille, dans l'ordre où ils tournent."""
    t = []
    for f in ("A", "B"):
        t.append({"type": "resoudre", "futur": f, "methode": "monolithe", "lancers": 3 if f == "A" else 1})
        t.append({"type": "resoudre", "futur": f, "methode": "benders", "tol": TOL, "lancers": 3 if f == "A" else 1})
        t.append({"type": "resoudre", "futur": f, "methode": "multi_fidelite", "tol": TOL})
        t += [{"type": "blocs", "futur": f, "bloc": b} for b in BLOCS]
        t += [{"type": "bande", "futur": f, "turbine_gw": x} for x in BANDE[f]]
    # après le monolithe du futur A, dont la décision y est rejouée avec le budget hebdomadaire des lacs
    t.append({"type": "resoudre", "futur": "A", "methode": "monolithe", "lacs": "semaine"})
    t += [{"type": "blocs", "futur": f, "bloc": min(BLOCS), "decaler_h": DECALAGE} for f in ("A", "B")]
    # la taille, le plus gros en dernier : la mémoire qu'une résolution garde ne compte pas dans celles qui la suivent
    t.append({"type": "resoudre", "futur": "A", "methode": "benders", "tol": TOL, "annees": 10})
    t.append({"type": "resoudre", "futur": "A", "methode": "benders", "tol": TOL, "annees": 30})
    t.append({"type": "resoudre", "futur": "A", "methode": "monolithe", "annees": 10})
    return t


def decision_du_coeur(faits: list[dict], futur: str, annees: int) -> dict:
    """La décision du monolithe (lacs en budget annuel, blocs non décalés) parmi les résolutions déjà faites."""
    for r in faits:
        if (r["type"], r["futur"], r.get("methode"), r.get("lacs", "annee"), r.get("annees")) == \
                ("resoudre", futur, "monolithe", "annee", annees):
            return {k: r[k] for k in ("turbine_gw", "batteries_gw", "batteries_gwh")}
    raise RuntimeError(f"le monolithe du futur {futur} sur {annees} années doit passer avant les lacs à la semaine")


def faire(job: dict, faits: list[dict]) -> dict:
    """Un travail de la grille : la résolution, puis le rejeu de sa décision au pas horaire s'il y a lieu. ``faits`` :
    les résolutions déjà faites (le monolithe du cœur, pour les lacs à la semaine)."""
    import model as M
    ws = M.annees_meteo(job.get("annees", K))
    t0 = time.perf_counter()
    with M.PicMemoire() as mem:
        if job["type"] == "resoudre":
            r = M.resoudre(ws, job["futur"], job["methode"], tol=job.get("tol"), lacs=job.get("lacs", "annee"),
                           lancers=job.get("lancers", 1))
            if len(ws) <= K and job.get("lacs", "annee") == "annee":
                r.update(M.cout_decision(ws, job["futur"], r["turbine_gw"], (r["batteries_gw"], r["batteries_gwh"])))
            elif job.get("lacs") == "semaine":  # la décision du cœur, prise avec un budget annuel, jugée à la semaine
                d = decision_du_coeur(faits, job["futur"], len(ws))
                c = M.cout_decision(ws, job["futur"], d["turbine_gw"], (d["batteries_gw"], d["batteries_gwh"]),
                                    lacs="semaine")
                r.update({"decision_coeur": d, "cout_coeur_rejoue_hebdo_meur": c["cout_rejoue_meur"],
                          "cout_coeur_rejoue_hebdo_par_annee_meur": c["cout_rejoue_par_annee_meur"]})
        elif job["type"] == "bande":
            r = M.point_bande(ws, job["futur"], job["turbine_gw"])
        else:
            r = M.resoudre(ws, job["futur"], "blocs", bloc=job["bloc"], decaler_h=job.get("decaler_h", 0))
            r.update(M.cout_decision(ws, job["futur"], r["turbine_gw"], (r["batteries_gw"], r["batteries_gwh"])))
            if job["bloc"] in REJEU_LIBRE and not job.get("decaler_h"):
                b = M.point_bande(ws, job["futur"], r["turbine_gw"])
                r.update({"cout_rejoue_batteries_libres_meur": b["cout_meur"], "batteries_reoptimisees_gw": b["batteries_gw"],
                          "batteries_reoptimisees_gwh": b["batteries_gwh"]})
    return {**job, **r, "travail": job, "duree_travail_s": time.perf_counter() - t0, "memoire_travail_go": mem.pic}


# --------------------------------------------------------------------------- reprise


def commit_du_code() -> str | None:
    """Le commit du code du cas, ou ``None`` hors git ou si un fichier suivi du dossier du cas a changé : seule une
    relance sur un code identique peut reprendre des résolutions déjà faites."""
    def git(*a):
        return subprocess.run(["git", "-C", str(ICI), *a], capture_output=True, text=True).stdout.strip()
    sha = git("rev-parse", "HEAD")
    if not sha or git("status", "--porcelain", "--untracked-files=no", "--", "."):
        return None
    return sha


def cle(job: dict) -> str:
    return json.dumps(job, sort_keys=True)


def lire_brut(path: Path = BRUT) -> dict:
    """``{"code": commit ou None, "resultats": [...]}`` ; ``{}`` s'il n'y a rien (l'ancien format, une liste sans
    commit, n'est jamais repris)."""
    if not path.exists():
        return {}
    d = json.loads(path.read_text(encoding="utf-8"))
    return {"code": None, "resultats": d} if isinstance(d, list) else d


def a_reprendre(jobs: list[dict], brut: dict, code: str | None) -> dict[str, dict]:
    """Les résolutions de ``brut`` qu'on peut relire : même commit du code (arbre propre), même travail."""
    if code is None or brut.get("code") != code:
        return {}
    faits = {cle(r["travail"]): r for r in brut.get("resultats", []) if "travail" in r}
    return {cle(j): faits[cle(j)] for j in jobs if cle(j) in faits}


def ecrire_brut(code: str | None, res: list[dict], path: Path = BRUT) -> None:
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps({"code": code, "resultats": res}, default=str), encoding="utf-8")
    os.replace(tmp, path)  # jamais un fichier à moitié écrit, même si le calcul est tué


# --------------------------------------------------------------------------- tables


def tables(res: list[dict], k: int = K) -> dict:
    import numpy as np

    import model as M
    seuil = M.V("seuil_bande")
    coeur = [r for r in res if r.get("annees", K) == k and r.get("lacs", "annee") == "annee" and not r.get("decaler_h")]
    mono = {f: next(r for r in coeur if r["futur"] == f and r["methode"] == "monolithe") for f in M.FUTURS}
    opt = {f: mono[f]["cout_meur"] for f in M.FUTURS}

    def surcout(f, c):
        return None if c is None else (c / opt[f] - 1) * 100

    def duree(gw, gwh):
        return gwh / gw if gw > 1e-3 else None

    t_coeur, t_bande, t_duales, t_revenu, t_annees = [], [], [], [], []
    for f in M.FUTURS:
        for r in coeur:
            if r["futur"] != f or r["type"] == "bande":
                continue
            c = r.get("cout_rejoue_meur")
            s = surcout(f, c)
            t_coeur.append({
                "futur": f, "methode": r["methode"], "bloc_h": r.get("bloc_h"), "tol": r.get("tol"),
                "temps_s": r["temps_s"], "memoire_go": r["memoire_go"], "memoire_depart_go": r.get("memoire_depart_go"),
                "variables": r.get("variables"), "iterations": r.get("iterations"), "gap": r.get("gap"),
                "cout_meur": r["cout_meur"], "cout_modele_pct": surcout(f, r["cout_meur"]),
                "borne_inf_meur": r.get("borne_inf_meur"), "turbine_gw": r["turbine_gw"],
                "batteries_gw": r["batteries_gw"], "batteries_gwh": r["batteries_gwh"],
                "duree_batteries_h": duree(r["batteries_gw"], r["batteries_gwh"]), "cout_decision_meur": c,
                "surcout_pct": s, "dans_la_bande": None if s is None else s <= seuil * 100,
                "ecart_rejeu_pct": None if c is None else (c / r["cout_meur"] - 1) * 100,
                # sans le monolithe, ce que garantissent les blocs seuls : coût rejoué / leur borne inférieure − 1
                "ecart_garanti_pct": (c / r["cout_meur"] - 1) * 100 if r["methode"] == "blocs" and c else None,
                "surcout_batteries_libres_pct": surcout(f, r.get("cout_rejoue_batteries_libres_meur")),
                "batteries_reoptimisees_gw": r.get("batteries_reoptimisees_gw"),
                "batteries_reoptimisees_gwh": r.get("batteries_reoptimisees_gwh")})
            ref = mono[f].get("cout_rejoue_par_annee_meur") or {}
            for w, v in (r.get("cout_rejoue_par_annee_meur") or {}).items():
                t_annees.append({"futur": f, "methode": r["methode"], "bloc_h": r.get("bloc_h"), "tol": r.get("tol"),
                                 "ws": w, "cout_rejoue_meur": v, "ecart_a_l_optimum_meur": v - ref[w] if w in ref else None})
        pts = [(r["turbine_imposee_gw"], r["cout_meur"], r["batteries_gw"], r["batteries_gwh"])
               for r in res if r["type"] == "bande" and r["futur"] == f and r.get("annees", K) == k]
        m = mono[f]
        pts = sorted(pts + [(m["turbine_gw"], m["cout_meur"], m["batteries_gw"], m["batteries_gwh"])])
        for x, c, bp, be in pts:
            t_bande.append({"futur": f, "turbine_gw": x, "cout_meur": c, "surcout_pct": surcout(f, c),
                            "batteries_gw": bp, "batteries_gwh": be, "optimum": x == m["turbine_gw"]})
        # bornes de la bande, par les cordes entre points (la vraie bande est un peu plus large : le coût est convexe)
        xs, ss = np.array([p[0] for p in pts]), np.array([surcout(f, p[1]) for p in pts])
        i0 = int(np.argmin(ss))
        lim = seuil * 100

        def bord(rng):
            for i, j in rng:
                if (ss[i] - lim) * (ss[j] - lim) <= 0 and ss[i] != ss[j]:
                    return float(xs[i] + (lim - ss[i]) * (xs[j] - xs[i]) / (ss[j] - ss[i]))
            return None
        t_bande.append({"futur": f, "bande_min_gw": bord([(i - 1, i) for i in range(i0, 0, -1)]),
                        "bande_max_gw": bord([(i, i + 1) for i in range(i0, len(xs) - 1)]), "seuil_pct": lim})
        d = m["duales_turbine"]
        tot = sum(d.values())
        for w, v in d.items():
            t_duales.append({"futur": f, "ws": w, "valeur_eur_mw": v, "part_pct": v / tot * 100})
        t_duales.append({"futur": f, "ws": "somme", "valeur_eur_mw": tot, "cout_annuel_x_annees": M.cout_turbine() * len(d),
                         "ecart_relatif": tot / (M.cout_turbine() * len(d)) - 1})
        t_revenu.append({"futur": f, **m["revenu_turbine"]})
    taille = [{"methode": r["methode"], "annees": r.get("annees", 3), "tol": r.get("tol"), "temps_s": r["temps_s"],
               "temps_lancers_s": r.get("temps_lancers_s"), "memoire_go": r["memoire_go"],
               "memoire_depart_go": r.get("memoire_depart_go"), "variables": r.get("variables"),
               "iterations": r.get("iterations"), "gap": r.get("gap"), "cout_meur": r["cout_meur"],
               "turbine_gw": r["turbine_gw"], "batteries_gw": r["batteries_gw"], "batteries_gwh": r["batteries_gwh"]}
              for r in res if r["futur"] == "A" and r["methode"] in ("monolithe", "benders") and r.get("tol") in (None, TOL)
              and r.get("lacs", "annee") == "annee" and r["type"] == "resoudre"]
    def regret(r):  # la décision du cœur, rejouée à la semaine, face à l'optimum à la semaine
        c = r.get("cout_coeur_rejoue_hebdo_meur")
        return None if c is None else (c / r["cout_meur"] - 1) * 100

    # lacs : « surcout_pct » compare des niveaux de coût (deux modèles) ; « regret_pct » juge la décision du cœur
    lacs = [{"lacs": r.get("lacs", "annee"), "cout_meur": r["cout_meur"], "surcout_pct": surcout("A", r["cout_meur"]),
             "turbine_gw": r["turbine_gw"], "batteries_gw": r["batteries_gw"], "batteries_gwh": r["batteries_gwh"],
             "delestage_gwh_an": r["delestage_gwh_an"], "temps_s": r["temps_s"],
             "cout_decision_coeur_meur": r.get("cout_coeur_rejoue_hebdo_meur"), "regret_pct": regret(r),
             "dans_la_bande": None if regret(r) is None else regret(r) <= seuil * 100,
             "cout_decision_coeur_par_annee_meur": r.get("cout_coeur_rejoue_hebdo_par_annee_meur")}
            for r in res if r["futur"] == "A" and r["methode"] == "monolithe" and r.get("annees", K) == k]
    alignement = [{"futur": r["futur"], "decaler_h": r.get("decaler_h", 0), "turbine_gw": r["turbine_gw"],
                   "batteries_gw": r["batteries_gw"], "batteries_gwh": r["batteries_gwh"],
                   "duree_batteries_h": duree(r["batteries_gw"], r["batteries_gwh"]),
                   "cout_relache_meur": r["cout_meur"], "cout_rejoue_meur": r["cout_rejoue_meur"],
                   "surcout_pct": surcout(r["futur"], r["cout_rejoue_meur"]),
                   "dans_la_bande": surcout(r["futur"], r["cout_rejoue_meur"]) <= seuil * 100,
                   "ecart_garanti_pct": (r["cout_rejoue_meur"] / r["cout_meur"] - 1) * 100,
                   "cout_rejoue_par_annee_meur": r.get("cout_rejoue_par_annee_meur")}
                  for f in M.FUTURS for r in res if r["futur"] == f and r["methode"] == "blocs"
                  and r.get("bloc_h") == min(BLOCS) and r.get("annees", K) == k]
    return {"coeur": t_coeur, "par_annee": t_annees, "bande": t_bande, "duales": t_duales, "revenu": t_revenu,
            "taille": taille, "lacs": lacs, "alignement": alignement}


def residu_csv(path: Path) -> list[float]:
    """Écrit la demande résiduelle des années du cœur (MW, au dixième ; séparateur ``;``, virgule décimale, comme
    ``results.csv`` : un Excel réglé en français l'ouvre tel quel) ; renvoie la monotone (les K × 8 760 heures, triées
    de la plus forte à la plus faible, non arrondies)."""
    import numpy as np

    import model as M

    def fr(x: float) -> str:
        return f"{x:.1f}".replace(".", ",")
    lignes, tout = [], []
    for w in M.annees_meteo(K):
        d, r = M.residu(w)
        tout.append(r)
        lignes += [(w, h, fr(float(d[h])), fr(float(r[h]))) for h in range(len(r))]
    with path.open("w", newline="", encoding="utf-8") as fh:
        wr = csv.writer(fh, delimiter=";")
        wr.writerow(["annee_meteo", "heure", "demande_mw", "residu_mw"])
        wr.writerows(lignes)
    return sorted(np.concatenate(tout).tolist(), reverse=True)


def graphique(monotone: list[float], annees: int = K) -> list[dict]:
    """La méthode graphique sur la monotone des ``annees`` années : un MW de turbine se paie s'il sert au moins
    seuil = coût annuel / (coût de coupure − coût variable) heures par an. On lit la monotone au rang seuil × années
    (le résidu qu'on dépasse seuil heures par an), puis on retire les flexibilités comptées à la pointe. Même lecture
    que la feuille « lecture » de ``methode_graphique.xlsx``."""
    import model as M
    out, flex = [], M.flexibilites_mw()
    for f, v in M.FUTURS.items():
        seuil = M.cout_turbine() / (v - M.cout_variable_turbine())
        rang = max(1, int(round(seuil * annees)))
        for compte, F in (("lacs, STEP et effacements à leur puissance", sum(flex.values())),
                          ("effacements seuls", flex["effacements"])):
            out.append({"futur": f, "seuil_h_an": seuil, "rang": rang, "residu_au_rang_gw": monotone[rang - 1] / 1e3,
                        "flexibilites_comptees": compte, "flexibilites_mw": flex,
                        "turbine_gw": max(monotone[rang - 1] - F, 0.0) / 1e3, "pointe_residuelle_gw": monotone[0] / 1e3})
    return out


# --------------------------------------------------------------------------- provenance


def provenance() -> dict:
    """Ce que ``results.json`` garde pour qu'on sache d'où viennent ses nombres : les versions des bibliothèques de
    calcul, l'empreinte sha256 (12 premiers caractères) des fichiers de :data:`FICHIERS`, et pour chaque jeu de données
    lu (``data/systeme``, ``data/meteo``) son titre, sa licence, son attribution et son empreinte."""
    from pommes_cases import systeme_fr as S
    from pommes_cases._donnees import resources
    from pommes_cases.meteo import meteo_sets
    jeux = {**resources(S.DIRS, "systeme"), "pecd2026": meteo_sets()["pecd2026"]}
    return {"solveur": "HiGHS",
            "versions": {b: version(b) for b in ("pommes", "pommes_craft", "linopy", "highspy")},
            "empreintes": {f: hashlib.sha256((ICI.parent / f).read_bytes()).hexdigest()[:12] for f in FICHIERS},
            "donnees": {n: {"titre": j.meta.get("titre"), "licence": j.meta.get("licence"),
                            "attribution": j.meta.get("attribution"), "sha256": j.sha256[:12]} for n, j in jeux.items()}}


# --------------------------------------------------------------------------- la grille


def main(argv: list[str]) -> None:
    logging.disable(logging.WARNING)  # pommes signale chaque paramètre laissé à sa valeur par défaut
    import pandas as pd

    import model as M
    from pommes_cases.results import write_results
    essai, seules, neuf = "--essai" in argv, "--tables" in argv, "--neuf" in argv
    jobs = travaux()
    if essai:  # contrôle rapide de la chaîne : une année, quelques travaux, un lancer
        jobs = [j | {"annees": 1} for j in jobs if j["type"] != "bande" and j.get("annees", K) == K
                and j.get("methode") != "multi_fidelite" and j.get("bloc", 3) in (2, 3)] + \
               [{"type": "bande", "futur": f, "turbine_gw": x, "annees": 1} for f in "AB" for x in (0.0, 2.0)]
        jobs = [j | {"lancers": 1} for j in jobs]
    code = commit_du_code()
    brut = {} if (neuf or essai) else lire_brut()
    if seules:
        res, code, repris = brut["resultats"], brut.get("code"), len(brut["resultats"])
    else:
        deja = a_reprendre(jobs, brut, code)
        if code is None:
            print("attention : un fichier suivi du cas a changé (ou hors git) ; aucune reprise, et results.json "
                  "portera « + modifs »", flush=True)
        elif brut and not deja:
            print("rien à reprendre (autre commit) : la grille recommence", flush=True)
        res, repris = [], 0
        for i, job in enumerate(jobs, 1):
            r = deja.get(cle(job))
            etat = " (repris)" if r is not None else ""
            if r is None:
                r = faire(job, res)
            repris += bool(etat)
            res.append(r)
            if not essai:
                ecrire_brut(code, res)
            print(f"[{i:2d}/{len(jobs)}] {r['type']:8s} {r['futur']} {r.get('methode', ''):14s} "
                  f"{r.get('bloc_h') or '':>2} années {r.get('annees', K):2d} : {r['temps_s']:7.1f} s, "
                  f"{r['memoire_go']:.1f} Go, turbine {r['turbine_gw']:.2f} GW{etat}", flush=True)
    t = tables(res, k=1 if essai else K)
    t["methode_graphique"] = graphique(residu_csv(ICI / "residu_3_annees.csv"))
    solves = [{k: v for k, v in r.items() if k not in ("duales_turbine", "revenu_turbine", "cout_rejoue_par_annee_meur",
                                                        "cout_coeur_rejoue_hebdo_par_annee_meur", "travail")}
              | {"resolution_s": r["temps_s"]} for r in res]
    if essai:
        print(json.dumps(t, default=str)[:3000])
        return
    BRUT.unlink(missing_ok=True)  # le commit de results.json est lu sur l'arbre au moment d'écrire
    try:
        write_results(ICI / "results.json", t, solves, annee=M.ANNEE, futurs=M.FUTURS,
                      cout_turbine_eur_mw_an=M.cout_turbine(), cout_variable_turbine=M.cout_variable_turbine(),
                      couts_batteries=M.couts_batteries(), seuil_bande=M.V("seuil_bande"), resolutions_reprises=repris,
                      duree_grille_s=round(sum(r.get("duree_travail_s", 0.0) for r in res)), **provenance())
    finally:
        ecrire_brut(code, res)
    champs = ["type", "futur", "methode", "annees", "bloc_h", "tol", "lacs", "decaler_h", "turbine_imposee_gw",
              "temps_s", "memoire_go", "memoire_depart_go", "duree_travail_s", "variables", "iterations", "gap",
              "cout_meur", "borne_inf_meur", "cout_rejoue_meur", "cout_coeur_rejoue_hebdo_meur", "turbine_gw",
              "batteries_gw", "batteries_gwh", "delestage_gwh_an"]
    plat = pd.DataFrame(res).reindex(columns=champs)
    for col in ("annees", "bloc_h", "decaler_h", "variables", "iterations"):
        plat[col] = plat[col].astype("Int64")  # des entiers, pas « 184020,0000 »
    plat.to_csv(ICI / "results.csv", sep=";", decimal=",", index=False, float_format="%.4f")
    print(f"{len(res)} résolutions ({repris} reprises), "
          f"{sum(r.get('duree_travail_s', 0.0) for r in res):.0f} s de calcul → results.json, results.csv, "
          "residu_3_annees.csv")


if __name__ == "__main__":
    main(sys.argv[1:])
