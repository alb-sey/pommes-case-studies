"""Contrôles du lecteur de prix : format, refus d'un fichier modifié, passage dans NetImport.

    python tests/test_prices.py          # ou : pytest tests/
"""

from __future__ import annotations

import shutil
import sys
import tempfile
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from pommes_cases import prices  # noqa: E402
from pommes_cases.prices import PriceIntegrityError, load_prices, net_import_prices  # noqa: E402


def test_format():
    p = load_prices("tyndp2026", "NT+", "FR", 2030)
    assert p.columns == ["hour", "year_op", "import_price", "export_price"]
    assert p.height == 8760 and p["hour"].to_list() == list(range(8760))
    assert (p["import_price"] == p["export_price"]).all()
    assert load_prices("tyndp2026", "NT+", "FR", 2030, year_op=2050)["year_op"].unique().to_list() == [2050]


def test_jeux_publies_ont_licence():
    """Chaque jeu de data/prix/ dit sa licence et l'attribution à reproduire ; le jeu du papier TYNDP se lit."""
    publies = prices.resources(prices.PRICE_DIRS[:1], "prix")
    assert "papier_tyndp" in publies
    for nom, res in publies.items():
        assert res.meta.get("licence") and res.meta.get("attribution"), nom
    assert publies["papier_tyndp"].meta["licence"] == "CC-BY-4.0"
    assert publies["papier_tyndp"].meta["telechargement"].startswith("https://")
    if publies["papier_tyndp"].path.exists():  # sinon, le premier appel le télécharge (réseau)
        p = load_prices("papier_tyndp", "base_gtyndp-d1000", "FR", 2035)  # WS037 par défaut
        assert p.height == 8760 and float(p["import_price"].min()) >= 0


def test_telechargement_au_premier_appel():
    """Une ressource absente est téléchargée depuis ``telechargement`` puis contrôlée ; une mauvaise est refusée."""
    import pandas as pd

    from pommes_cases._donnees import Resource, read_checked, sha256

    with tempfile.TemporaryDirectory() as tmp:
        source = Path(tmp) / "source.parquet"
        pd.DataFrame({"hour": range(24), "price": 1.5}).to_parquet(source, index=False)
        cible = Path(tmp) / "data" / "jeu.parquet"
        cible.parent.mkdir()
        res = Resource("jeu", cible, sha256(source), {"telechargement": source.as_uri()})
        assert len(read_checked(res, PriceIntegrityError)) == 24 and cible.exists()
        cible.unlink()
        faux = Resource("jeu", cible, "0" * 64, {"telechargement": source.as_uri()})
        try:
            read_checked(faux, PriceIntegrityError)
        except PriceIntegrityError:
            pass
        else:
            raise AssertionError("un fichier téléchargé d'empreinte fausse a été accepté")


def test_refuse_fichier_modifie():
    with tempfile.TemporaryDirectory() as tmp:
        dossier = Path(tmp) / "prix"
        shutil.copytree(prices.PRICE_DIRS[0], dossier)
        f = dossier / "fos_sur_mer.parquet"
        octets = bytearray(f.read_bytes())
        octets[len(octets) // 2] ^= 0xFF  # un seul octet changé
        f.write_bytes(bytes(octets))
        anciens = prices.PRICE_DIRS
        prices.PRICE_DIRS = (dossier,)
        try:
            load_prices("fos_sur_mer", "reference", "FR", 2030)
        except PriceIntegrityError as e:
            print("refusé comme attendu :", e)
        else:
            raise AssertionError("un fichier modifié a été accepté")
        finally:
            prices.PRICE_DIRS = anciens


def test_net_import():
    """Une demande plate de 1 MW servie par l'import coûte la somme des prix horaires."""
    import polars as pl
    from pommes_craft import EnergyModel
    from pommes_craft.components import (Area, Demand, EconomicHypothesis, LoadShedding, NetImport, Spillage,
                                         TimeStepManager)

    p = load_prices("fos_sur_mer", "reference", "FR", 2030)
    m = EnergyModel(name="test", hours=list(range(8760)), year_ops=[2030], year_invs=[2030], year_decs=[2060],
                    resources=["electricity"], solver_name="highs")
    with m.context():
        EconomicHypothesis("eco", discount_rate=0.0, year_ref=2030, planning_step=1)
        TimeStepManager("ts", time_step_duration=1, operation_year_duration=8760)
        a = Area("FR")
        a.add_component(Demand(name="d", resource="electricity",
                               demand=pl.DataFrame({"hour": range(8760), "year_op": 2030, "demand": 1.0})))
        a.add_component(LoadShedding(name="ls", resource="electricity", max_capacity=0.0))
        a.add_component(Spillage(name="sp", resource="electricity", max_capacity=0.0))
        a.add_component(NetImport(name="reseau", resource="electricity", **net_import_prices(p)))
    m.run(store_linopy_model=True)
    cout = float(m.linopy_model.objective.value)
    attendu = float(p["import_price"].sum())
    assert np.isclose(cout, attendu, rtol=1e-6), (cout, attendu)


def test_telecharger_historique_hors_reseau():
    """Le script des prix observés : doublons retirés, quarts d'heure moyennés, petit trou comblé, grand trou refusé."""
    import importlib

    import pandas as pd

    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "data"))
    T = importlib.import_module("telecharger_historique")

    class FauxClient:  # imite EntsoePandasClient.query_day_ahead_prices
        def query_day_ahead_prices(self, zone, start, end):
            h = pd.date_range(start, end, freq="1h", inclusive="left")
            s = pd.Series(range(len(h)), index=h, dtype=float)
            if start.year == 2025:  # pas de 15 min à partir du 1er octobre : 4 quarts d'heure = h, h, h+1, h+1
                q = pd.date_range(pd.Timestamp("2025-10-01", tz=T.TZ), end, freq="15min", inclusive="left")
                quarts = pd.Series([float(i // 4) + (0.5 if i % 4 >= 2 else -0.5) for i in range(len(q))], index=q)
                s = pd.concat([s[s.index < q[0]], quarts])
            s = s.drop(s.index[100:103])  # trou de 3 h
            return pd.concat([s, s.iloc[:10]])  # doublons

    with tempfile.TemporaryDirectory() as tmp:
        anciens = T.BRUT
        T.BRUT = Path(tmp) / "brut"
        try:
            T.construire(FauxClient(), [2024, 2025], ["FR", "ES"], Path(tmp) / "prix_locaux")
            d = pd.read_parquet(Path(tmp) / "prix_locaux" / "historique.parquet")
            assert len(d) == 2 * 2 * 8760 and set(d.zone) == {"FR", "ES"}
            fr24 = d[(d.zone == "FR") & (d.annee == 2024)].sort_values("hour").price.to_numpy()
            assert fr24[100] == 100 and fr24[102] == 102  # trou comblé par interpolation
            assert (fr24[1416:1440] == range(1440, 1464)).all()  # 29 février retiré
            fr25 = d[(d.zone == "FR") & (d.annee == 2025)].sort_values("hour").price.to_numpy()
            assert (fr25[6551:6599] == range(48)).all()  # 1er octobre 2025 (heure 6 551 : 23 h le jour du passage à l'heure d'été)
            assert not pd.isna(fr25).any()
            assert (T.BRUT / "day_ahead_FR_2024.parquet").exists()

            class GrandTrou(FauxClient):
                def query_day_ahead_prices(self, zone, start, end):
                    s = super().query_day_ahead_prices(zone, start, end)
                    return s.drop(s.index[200:210])

            T.BRUT = Path(tmp) / "brut2"
            try:
                T.construire(GrandTrou(), [2024], ["FR"], Path(tmp) / "autre")
            except ValueError as e:
                assert "trou de" in str(e)
            else:
                raise AssertionError("un trou de 10 h a été comblé")
        finally:
            T.BRUT = anciens


if __name__ == "__main__":
    for t in (test_format, test_jeux_publies_ont_licence, test_telechargement_au_premier_appel,
              test_telecharger_historique_hors_reseau, test_refuse_fichier_modifie, test_net_import):
        t()
        print(f"{t.__name__} : ok")
