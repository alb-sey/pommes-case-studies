"""Cas N — la grille (28 résolutions) → ``results.json``.

    python N_data_center/grid.py            # ≈ 5 min sur un portable récent
    python N_data_center/grid.py --rapide   # 5 résolutions (un point de chaque table) → results_rapide.json

1. **L'ordre de mérite des flexibilités du site** : sur chacune des six séries de prix, le site rigide et dix
   configurations (chaque levier seul, le bridage à trois coûts du calcul perdu, les groupes sous deux plafonds
   d'heures, tous les leviers existants, et avec la batterie dédiée), une résolution par série.
2. **Le raccordement flexible** : sur les séries tyndp2026 de 2030, 2035 et 2040 (dont l'année météo donne les heures
   de plus forte demande résiduelle), le raccordement C de 100 à 60 % de P limité 85, 177 ou 366 h/an, avec les leviers
   existants ; en variante, à C = 80 et 60 % : groupes plafonnés à 50 h, sans groupes, avec la batterie dédiée ; et
   le site à facteur de charge de 50 %. Trois résolutions par série.
3. **Le système** : 0 à 10 GW de data centers en ruban dans la France de 2035 ; 2, 6 et 10 GW avec groupes, et avec
   une part de calcul flexible ; 10 GW avec groupes plafonnés à 50 h. Une résolution par point (3 années météo).
"""

from __future__ import annotations

import argparse
import hashlib
import logging
import resource
import sys
import time
from importlib.metadata import version

import model as M
from pommes_cases.results import write_results

EXISTANTS = ("groupes", "onduleurs", "deplacable", "bridage", "arret")


def configs_merite() -> list[M.Config]:
    us = M.V("groupes_heures_us")
    out = [M.Config("rigide"), M.Config("onduleurs", ["onduleurs"]), M.Config("batterie", ["batterie"]),
           M.Config("deplacable", ["deplacable"])]
    out += [M.Config(f"bridage_{int(c)}", ["bridage"], calcul_perdu=c) for c in M.H.value("calcul_perdu_variantes")]
    out += [M.Config("groupes_500", ["groupes"]), M.Config("groupes_50", ["groupes"], plafond_h=us),
            M.Config("existants", EXISTANTS), M.Config("existants_batterie", EXISTANTS + ("batterie",))]
    return out


def configs_raccordement() -> list[M.Config]:
    parts, heures, us = M.H.value("raccordement_parts"), M.H.value("limitation_heures"), M.V("groupes_heures_us")
    sans = tuple(x for x in EXISTANTS if x != "groupes")
    variantes = {"base": dict(leviers=EXISTANTS), "us": dict(leviers=EXISTANTS, plafond_h=us),
                 "sans_groupes": dict(leviers=sans), "batterie": dict(leviers=EXISTANTS + ("batterie",))}
    out = []
    for v, kw in variantes.items():
        for c in parts:
            if v != "base" and c not in (1.0, 0.8, 0.6):
                continue
            for n in ([0] if c == 1.0 else heures):
                kw2 = dict(kw)
                lev = kw2.pop("leviers")
                out.append(M.Config(f"{v}_c{int(round(100 * c))}_n{n}", lev, raccordement=c, limitation_h=n, **kw2))
    fc = M.V("facteur_charge_bas")
    out += [M.Config("fc50_c100_n0", EXISTANTS, facteur_charge=fc),
            M.Config(f"fc50_c60_n{heures[-1]}", EXISTANTS, facteur_charge=fc, raccordement=0.6, limitation_h=heures[-1])]
    return out


def points_systeme(rapide: bool) -> list[tuple[str, float, float | None]]:
    if rapide:
        return [("rigide", 4.0, None)]
    out = [("rigide", float(g), None) for g in [0, *M.H.value("tailles")]]
    out += [(c, float(g), None) for c in ("groupes", "flexible") for g in M.H.value("tailles_flexibles")]
    out.append(("groupes", 10.0, M.V("groupes_heures_us")))
    return out


def memoire_go() -> float:
    r = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    return r / 1e9 if sys.platform == "darwin" else r / 1e6  # octets sous macOS, ko sous Linux


def main(rapide: bool = False) -> None:
    logging.disable(logging.WARNING)  # pommes signale chaque paramètre laissé à sa valeur par défaut
    t0 = time.perf_counter()
    solves, merite, racc, systeme, memoire = [], [], [], [], {}

    for s in (M.SERIES[1:2] if rapide else M.SERIES):
        df, info = M.site(s, configs_merite())
        merite += df.to_dict("records")
        solves.append({"id": f"merite_{s.id}", **info})
        print(f"mérite {s.id} : {info['resolution_s']:.1f} s, {info['variables']} variables", flush=True)
    memoire["site_merite_go"] = memoire_go()

    cr = configs_raccordement()
    lots = {"base": [c for c in cr if c.nom.startswith(("base_", "fc50_"))],
            "groupes": [c for c in cr if c.nom.startswith(("us_", "sans_groupes_"))],
            "batterie": [c for c in cr if c.nom.startswith("batterie_")]}
    for s in ([M.CENTRALE] if rapide else [x for x in M.SERIES if x.jeu == "tyndp2026"]):
        for lot, cs in lots.items():  # trois résolutions par série : chacune reste sous 4 Go de mémoire
            df, info = M.site(s, cs)
            racc += df.to_dict("records")
            solves.append({"id": f"raccordement_{lot}_{s.id}", **info})
            print(f"raccordement {lot} {s.id} : {info['resolution_s']:.1f} s, {info['variables']} variables, "
                  f"{info['sites']} sites", flush=True)
    memoire["site_raccordement_go"] = memoire_go()

    for config, gw, plafond in points_systeme(rapide):
        df, info = M.france(config, gw, plafond)
        pid = f"{config}_{gw:g}" + (f"_plafond{plafond:g}" if plafond else "")
        for r in df.to_dict("records"):
            systeme.append({"id": pid, "config": config, "gw": gw, "plafond_h": plafond or M.V("groupes_heures_ue"), **r})
        solves.append({"id": f"systeme_{pid}", **info})
        print(f"système {pid} : {info['resolution_s']:.1f} s, coût {df.cout_objectif_meur.sum():.0f} M€ (3 WS), "
              f"rareté {df.heures_rarete.tolist()} h, baisse ≥ 90 % {df.heures_baisse_90.tolist()} h", flush=True)
    memoire["systeme_go"] = memoire_go()

    out = M.ICI / ("results_rapide.json" if rapide else "results.json")
    fichiers = ("N_data_center/model.py", "N_data_center/grid.py", "N_data_center/hypotheses.yaml",
                "pommes_cases/systeme_fr.py", "pommes_cases/blocks.py")
    write_results(out, {"merite": merite, "raccordement": racc, "systeme": systeme}, solves, solveur="HiGHS",
                  rapide=rapide, series=[s.id for s in M.SERIES], memoire_max_go=memoire,
                  cout_batterie_eur_an=M.cout_batterie_an(),
                  versions={"pommes": version("pommes"), "pommes_craft": version("pommes_craft"),
                            "linopy": version("linopy"), "highspy": version("highspy")},
                  empreintes={f: hashlib.sha256((M.REPO / f).read_bytes()).hexdigest()[:12] for f in fichiers})
    print(f"{out.name} : {len(solves)} résolutions, {time.perf_counter() - t0:.0f} s, mémoire max {memoire}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--rapide", action="store_true", help="un point de chaque table (contrôle d'installation)")
    main(ap.parse_args().rapide)
