"""Tests du cas H (pommes-industry réduit à la France) : extrait, prix, trajectoires du CO₂, empilement des
variantes, investissements imposés.

    python tests/test_cas_h.py          # ou : pytest tests/ ; ≈ 40 s (quatre petites résolutions HiGHS)
"""

from __future__ import annotations

import functools
import importlib.util
import logging
import math
import sys
from pathlib import Path

import numpy as np
import pandas as pd

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO))
logging.disable(logging.WARNING)


def proche(a: float, b: float, rel: float = 1e-9) -> bool:
    return math.isclose(a, b, rel_tol=rel, abs_tol=1e-9)


def _modele():
    spec = importlib.util.spec_from_file_location("model_H", REPO / "H_industrie_co2" / "model.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = mod  # les dataclasses du module le cherchent là
    spec.loader.exec_module(mod)
    return mod


M = _modele()


def test_extrait_france_et_empreintes():
    res = M.verifier_extrait()  # lève IntegrityError si un fichier a bougé
    assert len(res) == 22
    for r in res.values():
        if r.path.suffix == ".csv":
            df = pd.read_csv(r.path, sep=";", dtype=str, keep_default_na=False)
            if "area" in df:
                assert set(df.area) <= {"FR"}, r.path.name
    imp = pd.read_csv(M.DONNEES / "import_yearly.csv", sep=";")
    h2 = imp[imp.resource == "hydrogen"].max_yearly_energy_import
    assert (h2.fillna(0) == 0).all()  # plafonds d'une campagne non publiée : mis à zéro


def test_hypotheses_extrait_coherentes_avec_les_donnees():
    cb = pd.read_csv(M.DONNEES / "combined_factor.csv", sep=";")
    cf = pd.read_csv(M.DONNEES / "conversion_factor.csv", sep=";")
    f = lambda d, t, m, r: float(d[(d.combined_tech == t) & (d["mode"] == m) & (d.resource == r)].combined_factor.iloc[0])  # noqa: E731
    g = lambda t, r: float(cf[(cf.conversion_tech == t) & (cf.resource == r)].conversion_factor.iloc[0])  # noqa: E731
    assert proche(-f(cb, "DRI_EAF", "mode1", "hydrogen"), M.V("dri_h2"))
    assert proche(-f(cb, "DRI_EAF", "mode1", "electricity"), M.V("dri_elec"))
    assert proche(-f(cb, "DRI_EAF", "mode2", "methane"), M.V("dri_gaz"))
    assert proche(-f(cb, "electrolyser", "mode1", "electricity"), M.V("electrolyse_conso"))
    assert proche(-g("SMR", "methane"), M.V("smr_gaz"))
    assert proche(g("reference_plant_CCS", "CO2"), M.V("clinker_capte"))


def test_tarifs_et_prix_etales():
    t = M.tarifs_jeu("tyndp2026")
    assert (t["electricity"] >= t["electricity_50%_LF"]).all() and (t["electricity_50%_LF"] >= t["electricity_25%_LF"]).all()
    p24 = {"electricity": 100.0, "electricity_50%_LF": 80.0, "electricity_25%_LF": 60.0, "methane": 600.0}
    p = M.prix_variante(M.Variante("x"), p24)
    reseau = M.V("reseau")
    assert proche(p["electricity"][2030], t.loc[2030, "electricity"] + reseau)
    # 2025 : un sixième du chemin entre 2024 (100) et 2030
    assert proche(p["electricity"][2025], 100 + (t.loc[2030, "electricity"] + reseau - 100) / 6)
    assert proche(p["electricity"][2050], t.loc[2050, "electricity"] + reseau)
    assert proche(p["methane"][2040], M.V("gaz_tyndp2026_2040") * M.V("pci_methane"))
    # POMMES s'arrête en 2040 : valeur tenue ensuite
    q = M.prix_variante(M.Variante("y", jeu="etage1_tyndp2026", delta_elec=10), p24)
    assert proche(q["electricity"][2050], q["electricity"][2040])
    assert proche(q["electricity"][2040], M.tarifs_jeu("etage1_tyndp2026").loc[2040, "electricity"] + reseau + 10)


def test_trajectoires_du_co2():
    ext = {y: 5.0 * max(0, y - 2020) for y in M.ANNEES}
    c = M.Variante("c", co2=120).co2_trajectoire(ext)
    assert c[2025] == ext[2025] and c[2026] == 120 and c[2050] == 120
    m = M.Variante("m", co2={2026: 50, 2035: 200}).co2_trajectoire(ext)
    assert m[2025] == ext[2025] and m[2034] == 50 and m[2035] == 200 and m[2050] == 200
    s = M.Variante("s", jeu="tyndp2026", co2="scenario").co2_trajectoire(ext)
    assert proche(s[2030], M.V("co2_tyndp2026_2030")) and proche(s[2050], M.V("co2_tyndp2026_2050"))


@functools.cache
def seules_et_empilees():
    a, b = M.Variante("a", co2=0), M.Variante("b", co2=150, jeu="tyndp2024")
    ta, sa = M.resoudre([a])
    tb, sb = M.resoudre([b])
    tab, sab = M.resoudre([M.Variante("a", co2=0), M.Variante("b", co2=150, jeu="tyndp2024")])
    return ta, sa, tb, sb, tab, sab


def test_empiler_ne_change_rien():
    """Deux zones sans liaison : l'objectif empilé est la somme des deux, et chaque zone redonne ses émissions."""
    ta, sa, tb, sb, tab, sab = seules_et_empilees()
    assert proche(sab["objectif"], sa["objectif"] + sb["objectif"], 1e-7)
    e = lambda t, z: t["series"][(t["series"].grandeur == "emissions_t") & (t["series"].zone == z)].sort_values("annee").valeur.to_numpy()  # noqa: E731
    np.testing.assert_allclose(e(tab, "Z01"), e(ta, "Z01"), atol=1e3)
    np.testing.assert_allclose(e(tab, "Z02"), e(tb, "Z01"), atol=1e3)
    # le CO₂ coûte : à 150 €/t, moins d'émissions en 2040 qu'à 0
    assert e(tab, "Z02")[2040 - 2015] < 0.2 * e(tab, "Z01")[2040 - 2015]


def test_investissements_imposes_redonnent_la_solution():
    """Imposer à une variante ses propres investissements jusqu'en 2034 redonne son coût : le geste est neutre."""
    ta, sa, *_ = seules_et_empilees()
    fig = M.investissements(ta, "a", 2034)
    assert len(fig["conversion"]) + len(fig["combined"]) > 0
    _, s = M.resoudre([M.Variante("a", co2=0, figer=fig)])
    assert proche(s["objectif"], sa["objectif"], 1e-4)


def test_familles_et_secteurs():
    assert M.famille("DRI_EAF", "mode1") == "hydrogène" and M.famille("DRI_EAF", "mode2") == "fossile"
    assert M.famille("BF_BOF_CCS") == "captage" and M.famille("electrolyser", "mode2") == "électrique"
    assert M.secteur("SMR_MSR") == "methanol" and M.secteur("SMR") == "hydrogene" and M.secteur("oxyfuel_plant_CCS") == "ciment"


if __name__ == "__main__":
    for name, f in list(globals().items()):
        if name.startswith("test_"):
            f()
            print("ok", name)
