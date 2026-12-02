"""Cas L, variante « rampe du nucléaire » — calcule les grilles qui manquent, puis construit ``page_nucleaire.html`` :
la page « jouer » de ``build_page.py``, plus un bouton « rampe du nucléaire » dans la section 1 (prix classés et
tableau des indicateurs).

Rampes : ``RAMPES`` (part de la capacité du nucléaire dont il peut varier d'une heure à l'autre). Pour chacune, la
grille ``results_rampe<N>.json`` (``grid.py --rampe``, sans plancher) ; celles qui manquent sont calculées d'abord
(environ 10 min chacune). Une rampe de 100 %/h ne contraint jamais le nucléaire (sa plus forte variation horaire est
d'environ 72 % de sa capacité) : elle reprend ``results.json``, la grille de référence, sans rien recalculer.

Toutes les autres sections lisent ``results.json``, comme ``page.html``.

    python L_industrie_flexible/build_page_nucleaire.py               # grilles manquantes une à une, puis la page
    python L_industrie_flexible/build_page_nucleaire.py --parallele 2 # deux grilles à la fois (surveiller la RAM)
    python L_industrie_flexible/build_page_nucleaire.py --sans-calcul # la page avec les grilles déjà là
    python L_industrie_flexible/build_page_nucleaire.py --force       # recalcule toutes les grilles de rampe
"""

from __future__ import annotations

import argparse
import contextlib
import io
import subprocess
import sys
import time

import build_page as BP
import grid as G
import model as M
from pommes_cases.page import render_page
from pommes_cases.results import read_results

RAMPES = (1.0, 0.75, 0.5, 0.25, 0.1, 0.05)   # de la plus lâche à la plus forte ; 1.0 = la référence, results.json

CLES = ("config", "gw", "pente", "ws", "monotone", "prix_moyen", "heures_prix_bas", "heures_sous_20",
        "heures_au_dessus_100", "prix_p10", "prix_p90", "prix_ecart_type", "ecretement_twh", "defaillance_gwh",
        "pointe_totale_gw", "ind_pointe_gw", "prix_paye_ind", "export_twh", "import_twh", "electrolyse_twh",
        "gaz_chaudiere_twh", "co2_total_mt")


def fichier(rampe: float):
    """La grille d'une rampe : ``results.json`` pour 100 %/h, sinon le nom que lui donne ``grid.py``."""
    return M.ICI / ("results.json" if rampe >= 1 else G.nom_sortie(False, 0.0, rampe))


def valide(rampe: float) -> bool:
    """La grille existe, est complète (pas ``--rapide``), sans plancher, et calculée avec cette rampe."""
    f = fichier(rampe)
    if not f.exists():
        return False
    m = read_results(f)["meta"]
    r = m.get("rampe_nucleaire")
    return not m.get("rapide") and not m.get("plancher_nucleaire") and (
        r is None if rampe >= 1 else r is not None and abs(float(r) - rampe) < 1e-9)


def calculer(rampes, parallele: int = 1) -> None:
    """Lance ``grid.py --rampe r`` pour chaque rampe de ``rampes``, ``parallele`` à la fois (des processus séparés)."""
    attente, en_cours, echecs = list(rampes), [], []
    t0 = time.perf_counter()
    while attente or en_cours:
        while attente and len(en_cours) < parallele:
            r = attente.pop(0)
            print(f"lancement : grille rampe {r:.0%}/h -> {fichier(r).name} (environ 10 min)", flush=True)
            journal = open(M.ICI / f"{fichier(r).stem}.log", "w", encoding="utf-8")
            p = subprocess.Popen([sys.executable, str(M.ICI / "grid.py"), "--rampe", str(r)],
                                 stdout=journal, stderr=subprocess.STDOUT)
            en_cours.append((r, p, journal))
        time.sleep(5)
        for x in [x for x in en_cours if x[1].poll() is not None]:
            r, p, journal = x
            journal.close()
            en_cours.remove(x)
            ok = p.returncode == 0 and valide(r)
            print(f"{'fini' if ok else 'ECHEC'} : rampe {r:.0%}/h ({time.perf_counter() - t0:.0f} s depuis le début)"
                  + ("" if ok else f" : échec, voir {fichier(r).stem}.log"), flush=True)
            if not ok:
                echecs.append(r)
    if echecs:
        raise SystemExit(f"grilles en échec : {', '.join(f'{r:.0%}' for r in echecs)}")


def grilles_rampe() -> list[dict]:
    """Les grilles de ``RAMPES`` présentes et valides, de la plus lâche à la plus forte."""
    out = []
    for r in RAMPES:
        if not valide(r):
            print(f"rampe {r:.0%}/h : {fichier(r).name} absente ou non valide, laissée de côté", file=sys.stderr)
            continue
        m = read_results(fichier(r))
        out.append({"rampe": r, "fichier": fichier(r).name, "n_resolutions": m["meta"]["n_resolutions"],
                    "france": [{k: x.get(k) for k in CLES} for x in m["tables"]["france"]]})
    return out


def main(sans_calcul: bool = False, force: bool = False, parallele: int = 1) -> None:
    if not valide(1.0):
        raise SystemExit("results.json (la référence, sans rampe) manque ou n'est pas valide : lancer grid.py")
    if not sans_calcul:
        a_faire = [r for r in RAMPES if r < 1 and (force or not valide(r))]
        if a_faire:
            calculer(a_faire, parallele)
        else:
            print("toutes les grilles de rampe sont déjà là")
    rampes = grilles_rampe()
    for r in rampes:
        print(f"rampe {r['rampe']:.0%}/h : {r['fichier']} ({r['n_resolutions']} résolutions)")
    # même construction que page.html, puis les grilles de rampe en plus
    captured = {}
    BP.render_page = lambda template, data, out: captured.update(data=data) or 0   # page.html n'est pas réécrite
    with contextlib.redirect_stdout(io.StringIO()):
        BP.main()
    data = captured["data"] | {"rampes": rampes}
    out = M.ICI / "page_nucleaire.html"
    size = render_page(M.ICI / "page_modele_nucleaire.html", data, out)
    print(f"{out.name} : {size / 1e3:.0f} ko")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--sans-calcul", action="store_true", help="ne lance aucune grille : la page avec celles déjà là")
    ap.add_argument("--force", action="store_true", help="recalcule les grilles de rampe même si elles existent")
    ap.add_argument("--parallele", type=int, default=1, help="nombre de grilles calculées à la fois (défaut : 1)")
    a = ap.parse_args()
    main(a.sans_calcul, a.force, max(1, a.parallele))
