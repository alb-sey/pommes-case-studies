"""Cas F — le verdict sous plusieurs prix du gaz → ``combustibles.json``.

La grille tourne au gaz et au CO₂ du TYNDP 2026 NT+ 2035 (hypotheses.yaml : ``prix_gaz``, ``prix_co2``). Ici, sur
l'année météo de plus grand poids (WS037), +1 et +6 GW sur FR-ES sous trois prix du gaz (``gaz_variantes`` et celui du
TYNDP), CO₂ inchangé, avec trois modèles :

- le multi-nœuds (``europe``) : référence, +1, +6 GW, et le partage du gain (rente, consommateurs, producteurs) ;
- la France seule, voisins au prix du multi-nœuds de référence **au même gaz** (``france_miroir``) : l'effet en retour ;
- la France seule, voisins aux prix publiés du jeu POMMES / TYNDP 2026 au même gaz (``france_pommes``, scénarios
  ``tyndp_g15``, ``tyndp_g30``, ``tyndp_g65``) : ce qu'on ferait sans modèle des voisins, au bon gaz.

18 résolutions (6 à sept zones, ≈ 30 s chacune ; 12 France seule, ≈ 5 s), hors des 30 de la grille.

    python F_interconnexion/combustibles.py      # ≈ 5 min
"""

from __future__ import annotations

import json
import logging
import time
from importlib.metadata import version

import model as M
from pommes_cases import europe as E
from pommes_cases.page import git_commit
from pommes_cases.prices import load_prices

WS = "WS037"
DELTAS = (1.0, 6.0)
POMMES = {15.0: "tyndp_g15-d1000", 30.0: "tyndp_g30-d1000", 65.0: "tyndp_g65-d1000"}  # gaz du scénario → scénario


def prix_pommes(gaz: float) -> tuple[str, dict]:
    """Les voisins au prix du jeu POMMES / TYNDP 2026 dont le gaz est le plus proche de ``gaz``."""
    g = min(POMMES, key=lambda k: abs(k - gaz))
    sc = POMMES[g]
    return sc, {z: {1: load_prices("etage1_tyndp2026", sc, z, M.ANNEE, WS)["import_price"].to_numpy().astype(float)}
                for z in E.ZONES if z != "FR"}


def main() -> None:
    logging.disable(logging.WARNING)
    t0 = time.perf_counter()
    lignes = []
    for gaz in sorted((*M.GAZ_VARIANTES, M.V("prix_gaz"))):
        sc, pp = prix_pommes(gaz)
        ref = None
        for config in ("europe", "france_miroir", "france_pommes"):
            kw = {"france_miroir": {"prix_miroir": ref}, "france_pommes": {"prix_miroir": pp}}.get(config, {})
            b = M.resoudre(config, ws=[WS], prix_gaz=gaz, garder_prix=config == "europe", **kw)
            if config == "europe":
                ref = b.pop("prix")
                b.pop("poids"), b.pop("bilan")
            for d in DELTAS:
                r = M.resoudre(config, "ES", d, ws=[WS], prix_gaz=gaz, **kw)
                r["gain"] = b["cout_pondere"] - r["cout_pondere"]
                r["premier_ordre"] = d * 1000 * b["rente_mw_FRES"]
                if config == "europe":
                    r["delta_rente_totale"] = r["rente_totale"] - b["rente_totale"]
                    r["gain_consommateurs"] = sum(b[k] - r[k] for k in r if k.startswith("conso_"))
                    r["gain_producteurs"] = r["gain"] - r["delta_rente_totale"] - r["gain_consommateurs"]
                lignes.append({"gaz": gaz, "scenario_voisins": sc if config == "france_pommes" else "",
                               "ref_prix_FR": b["prix_FR"], "ref_prix_ES": b["prix_ES"],
                               "ref_rente_mw_FRES": b["rente_mw_FRES"],
                               **{k: v for k, v in r.items() if k != "temps"}, "resolution_s": r["temps"]["resolution_s"]})
                print(f"gaz {gaz:g} {config} +{d:g} GW : gain {r['gain'] / 1e6:.0f} M€/an "
                      f"(premier ordre {r['premier_ordre'] / 1e6:.0f}) ; {r['temps']['resolution_s']:.0f} s", flush=True)
    out = {"date": time.strftime("%Y-%m-%d"), "commit": git_commit(M.ICI), "ws": WS, "prix_co2": M.V("prix_co2"),
           "versions": {"pommes": version("pommes"), "pommes_craft": version("pommes_craft"),
                        "highspy": version("highspy")},
           "temps_total_s": round(time.perf_counter() - t0), "lignes": lignes}
    (M.ICI / "combustibles.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"combustibles.json : {len(lignes)} lignes, {out['temps_total_s']} s")


if __name__ == "__main__":
    main()
