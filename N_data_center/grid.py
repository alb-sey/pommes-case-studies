"""Cas N — la grille (29 résolutions) → ``results.json``.

    python N_data_center/grid.py            # ≈ 6 min sur un portable récent
    python N_data_center/grid.py --rapide   # 3 résolutions (un point de chaque table) → results_rapide.json

1. **L'ordre de mérite des flexibilités du site** : sur chacune des six séries de prix, le site rigide et onze
   configurations (chaque levier seul, le bridage à quatre coûts du calcul perdu, les groupes sous deux plafonds
   d'heures, tous les leviers existants, et avec la batterie dédiée) ; pour les séries qui ont des heures au plafond,
   les groupes et tous les leviers existants une seconde fois, sans ces heures. Une résolution par série.
2. **Le raccordement flexible** : sur la série centrale (tyndp2026 2035), le raccordement C de 80 à 60 % de P limité
   85, 177 ou 366 h/an avec les leviers existants, la couche « demander juste » (C = L pendant 366 h), le site à 50 %
   de facteur de charge ; en variante, à C = 80 et 60 % : groupes plafonnés à 50 h, sans groupes, avec la batterie
   dédiée (trois résolutions). Les leviers existants seulement (une résolution chacune) sur les séries tyndp2026 de
   2030 et 2040 et sur trois contextes POMMES de 2035 à la même année météo que la série centrale.
3. **Le système** : 0 à 10 GW de data centers en ruban dans la France de 2035 ; 2, 6 et 10 GW avec groupes, et avec
   une part de calcul flexible ; 0, 6 et 10 GW en ruban avec une capacité d'import réduite d'un quart. Une résolution par
   point (3 années météo).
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


def configs_merite(serie: M.Serie) -> list[M.Config]:
    us = M.V("groupes_heures_us")
    out = [M.Config("rigide"), M.Config("onduleurs", ["onduleurs"]), M.Config("batterie", ["batterie"]),
           M.Config("deplacable", ["deplacable"])]
    out += [M.Config(f"bridage_{int(c)}", ["bridage"], calcul_perdu=c) for c in M.H.value("calcul_perdu_variantes")]
    out += [M.Config("groupes_500", ["groupes"]), M.Config("groupes_50", ["groupes"], plafond_h=us),
            M.Config("existants", EXISTANTS), M.Config("existants_batterie", EXISTANTS + ("batterie",))]
    if (serie.prix() >= M.PLAFOND).any():
        out += [M.Config("groupes_500_sp", ["groupes"], sans_plafond=True),
                M.Config("existants_sp", EXISTANTS, sans_plafond=True)]
    return out


def configs_raccordement(lot: str) -> list[M.Config]:
    """Les configurations d'un lot : ``base`` (leviers existants, couche « demander juste », site à 50 %),
    ``groupes`` (groupes plafonnés à 50 h, sans groupes), ``batterie`` (avec la batterie dédiée)."""
    parts, heures, us = M.H.value("raccordement_parts"), M.H.value("limitation_heures"), M.V("groupes_heures_us")
    sans = tuple(x for x in EXISTANTS if x != "groupes")
    variantes = {"base": [("base", dict(leviers=EXISTANTS))],
                 "groupes": [("us", dict(leviers=EXISTANTS, plafond_h=us)), ("sans_groupes", dict(leviers=sans))],
                 "batterie": [("batterie", dict(leviers=EXISTANTS + ("batterie",)))]}[lot]
    out = []
    for v, kw in variantes:
        for c in parts:
            if v != "base" and c not in (1.0, 0.8, 0.6):
                continue
            for n in ([0] if c == 1.0 else heures):
                kw2 = dict(kw)
                lev = kw2.pop("leviers")
                out.append(M.Config(f"{v}_c{int(round(100 * c))}_n{n}", lev, raccordement=c, limitation_h=n, **kw2))
    if lot == "base":
        fc, juste = M.V("facteur_charge_bas"), M.V("facteur_charge")
        out += [M.Config(f"juste_c{int(round(100 * juste))}_n{heures[-1]}", EXISTANTS, raccordement=juste,
                         limitation_h=heures[-1]),
                M.Config("fc50_c100_n0", EXISTANTS, facteur_charge=fc),
                M.Config(f"fc50_c60_n{heures[-1]}", EXISTANTS, facteur_charge=fc, raccordement=0.6, limitation_h=heures[-1])]
    return out


def lots_raccordement(rapide: bool) -> list[tuple[M.Serie, str]]:
    if rapide:
        return [(M.CENTRALE, "base")]
    out = [(M.CENTRALE, lot) for lot in ("base", "groupes", "batterie")]
    out += [(s, "base") for s in M.SERIES if s.jeu == "tyndp2026" and s is not M.CENTRALE]
    out += [(s, "base") for s in M.SERIES_ETAGE1]
    return out


def points_systeme(rapide: bool) -> list[tuple[str, float, float]]:
    if rapide:
        return [("rigide", 4.0, 1.0)]
    out = [("rigide", float(g), 1.0) for g in [0, *M.H.value("tailles")]]
    out += [(c, float(g), 1.0) for c in ("groupes", "flexible") for g in M.H.value("tailles_flexibles")]
    out += [("rigide", float(g), M.V("import_part_reduit")) for g in M.H.value("tailles_import_reduit")]
    return out


def memoire_go() -> float:
    r = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    return r / 1e9 if sys.platform == "darwin" else r / 1e6  # octets sous macOS, ko sous Linux


def main(rapide: bool = False) -> None:
    logging.disable(logging.WARNING)  # pommes signale chaque paramètre laissé à sa valeur par défaut
    t0 = time.perf_counter()
    solves, merite, racc, systeme, memoire = [], [], [], [], {}

    for s in (M.SERIES[1:2] if rapide else M.SERIES):
        df, info = M.site(s, configs_merite(s))
        merite += df.to_dict("records")
        solves.append({"id": f"merite_{s.id}", **info})
        print(f"mérite {s.id} : {info['resolution_s']:.1f} s, {info['variables']} variables, {info['sites']} sites", flush=True)
    memoire["site_merite_go"] = memoire_go()

    for s, lot in lots_raccordement(rapide):  # une résolution par lot : chacune reste sous 4 Go de mémoire
        df, info = M.site(s, configs_raccordement(lot))
        racc += df.to_dict("records")
        solves.append({"id": f"raccordement_{lot}_{s.id}", **info})
        print(f"raccordement {lot} {s.id} : {info['resolution_s']:.1f} s, {info['variables']} variables, "
              f"{info['sites']} sites", flush=True)
    memoire["site_raccordement_go"] = memoire_go()

    for config, gw, imp in points_systeme(rapide):
        df, info = M.france(config, gw, import_part=imp)
        pid = f"{config}_{gw:g}" + (f"_imp{round(100 * imp)}" if imp != 1.0 else "")
        for r in df.to_dict("records"):
            systeme.append({"id": pid, "config": config, "gw": gw, "plafond_h": M.V("groupes_heures_ue"), **r})
        solves.append({"id": f"systeme_{pid}", **info})
        print(f"système {pid} : {info['resolution_s']:.1f} s, coût {df.cout_objectif_meur.sum():.0f} M€ (3 WS), "
              f"rareté {df.heures_rarete.tolist()} h, profondeur {[round(x, 2) for x in df.profondeur_max]}", flush=True)
    memoire["systeme_go"] = memoire_go()

    out = M.ICI / ("results_rapide.json" if rapide else "results.json")
    fichiers = ("N_data_center/model.py", "N_data_center/grid.py", "N_data_center/hypotheses.yaml",
                "pommes_cases/systeme_fr.py", "pommes_cases/blocks.py")
    write_results(out, {"merite": merite, "raccordement": racc, "systeme": systeme}, solves, solveur="HiGHS",
                  rapide=rapide, series=[s.id for s in M.SERIES], series_raccordement=[s.id for s, _ in lots_raccordement(rapide)],
                  memoire_max_go=memoire, cout_batterie_eur_an=M.cout_batterie_an(),
                  annuite_renforcement_eur_mw=M.annuite_renforcement(),
                  groupes_cout={s.id: s.groupes() for s in M.SERIES + M.SERIES_ETAGE1},
                  versions={"pommes": version("pommes"), "pommes_craft": version("pommes_craft"),
                            "linopy": version("linopy"), "highspy": version("highspy")},
                  empreintes={f: hashlib.sha256((M.REPO / f).read_bytes()).hexdigest()[:12] for f in fichiers})
    print(f"{out.name} : {len(solves)} résolutions, {time.perf_counter() - t0:.0f} s, mémoire max {memoire}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--rapide", action="store_true", help="un point de chaque table (contrôle d'installation)")
    main(ap.parse_args().rapide)
