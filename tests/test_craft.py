"""Contrôles de l'assistant %%craft, sans serveur de modèle : le contrôle des défauts qui pèsent, les vérifications
avant la pose (nombres, A_RENSEIGNER, syntaxe), la collecte des cellules, et la commande dans un InteractiveShell.

    python tests/test_craft.py          # ou : pytest tests/test_craft.py
"""

from __future__ import annotations

import logging
import os
import sys
from pathlib import Path

import polars as pl

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))
logging.disable(logging.WARNING)

import pommes_cases.craft as C  # noqa: E402
from pommes_cases.craft.controle import controler, inventaire  # noqa: E402
from pommes_craft import (Area, ConversionTechnology, Demand, EconomicHypothesis, EnergyModel,  # noqa: E402
                          LoadShedding, NetImport, Spillage, StorageTechnology, TimeStepManager)

H = 24


def _base(nom, delestage=True, prix=50.0, ressources=("electricity",)):
    m = EnergyModel(name=nom, hours=list(range(H)), year_ops=[2030], year_invs=[2030], year_decs=[2055],
                    modes=[], resources=list(ressources), solver_name="highs", solver_options={"output_flag": False})
    with m.context():
        EconomicHypothesis("eco", discount_rate=0.0, year_ref=2030, planning_step=1)
        TimeStepManager("pas", time_step_duration=1.0, operation_year_duration=8760.0)
        zone = Area("FR")
        zone.add_component(Demand(name="demande", resource="electricity",
                                  demand=pl.DataFrame({"hour": range(H), "year_op": 2030, "demand": 1.0})))
        if delestage:
            zone.add_component(LoadShedding(name="delestage", resource="electricity", max_capacity=0.0))
        zone.add_component(Spillage(name="ecretement", resource="electricity", max_capacity=0.0))
        zone.add_component(NetImport(name="reseau", resource="electricity", max_yearly_energy_export=0.0,
                                     import_price=pl.DataFrame({"hour": range(H), "year_op": 2030,
                                                                "import_price": prix})))
    return m, zone


def _pv(**kw):
    args = dict(name="pv", factor={"electricity": 1.0}, invest_cost=376_200.0, fixed_cost=9_405.0, life_span=25)
    args.update(kw)
    return ConversionTechnology(**args)


def test_finance_rate_a_zero_est_signale():
    m, zone = _base("a")
    with m.context():
        zone.add_component(_pv())
    avis = controler(m)
    assert any("finance_rate" in a and "pv" in a for a in avis), avis
    assert not any("durée de vie" in a for a in avis)                    # 25 ans n'est pas le défaut


def test_finance_rate_renseigne_et_turbine_existante_ne_sont_pas_signales():
    m, zone = _base("b")
    with m.context():
        zone.add_component(_pv(finance_rate=0.04))
        zone.add_component(ConversionTechnology(name="turbine", factor={"electricity": 1.0}, variable_cost=110.0,
                                                invest_cost=0.0, life_span=25,
                                                power_capacity_investment_min=1.0, power_capacity_investment_max=1.0))
    assert controler(m) == []


def test_defauts_qui_pesent():
    m, zone = _base("c")
    with m.context():
        zone.add_component(_pv(finance_rate=0.04, life_span=5))               # durée de vie du défaut
        zone.add_component(ConversionTechnology(name="gratuite", factor={"electricity": 1.0}))
        zone.add_component(ConversionTechnology(name="sans_puissance", factor={"electricity": 1.0},
                                                variable_cost=80.0, invest_cost=0.0, life_span=25))
        zone.add_component(StorageTechnology(name="bat", factor_in={"electricity": -1.0},
                                             factor_out={"electricity": 0.91}, factor_keep={"electricity": 1.0},
                                             invest_cost_power=192_000.0, life_span=25, finance_rate=0.04))
    avis = "\n".join(controler(m))
    assert "« pv » a une durée de vie de 5 ans" in avis
    assert "« gratuite » n'a aucun coût" in avis
    assert "« sans_puissance »" in avis and "puissance imposée" in avis
    assert "factor_keep=1" in avis
    assert "énergie gratuite" in avis                                       # invest_cost_energy 0 sans ratio


def test_delestage_absent_import_gratuit_et_cout_nul():
    m, zone = _base("d", delestage=False, prix=0.0)
    m.run(store_linopy_model=True)
    avis = "\n".join(controler(m))
    assert "Aucun délestage" in avis
    assert "vend « electricity » à 0 €/MWh" in avis
    assert "coût total vaut 0 €" in avis
    m2, zone2 = _base("e", ressources=("electricity", "gaz"))
    with m2.context():
        zone2.add_component(LoadShedding(name="coupure", resource="gaz", cost=0.0))
        zone2.add_component(ConversionTechnology(name="chaudiere", factor={"gaz": -2.0, "electricity": 1.0},
                                                 variable_cost=1.0, invest_cost=0.0, life_span=25,
                                                 power_capacity_investment_min=1.0, power_capacity_investment_max=1.0))
    avis2 = "\n".join(controler(m2))
    assert "« coupure » coûte 0 €/MWh sans plafond" in avis2
    assert "« gaz » n'a pas de NetImport" in avis2
    m3, zone3 = _base("f")                                     # un prix d'export, mais un plafond d'export à 0
    zone3.components["reseau"].export_price = pl.DataFrame({"hour": range(H), "year_op": 2030, "export_price": 40.0})
    assert any("ne rachète rien" in a for a in controler(m3))
    assert not any("ne rachète rien" in a for a in controler(_base("g")[0]))


def test_inventaire():
    m, zone = _base("f")
    with m.context():
        zone.add_component(_pv(finance_rate=0.04))
    inv = inventaire({"m": m, "_cache": m, "x": 3})
    assert list(inv) == ["m"] and inv["m"]["resolu"] is False
    assert inv["m"]["composants"]["pv"]["invest_cost"] == 376_200.0
    assert inv["m"]["composants"]["pv"]["classe"] == "ConversionTechnology"
    lignes = C.inventaire_variables({"m": m, "zone": zone, "p": pl.DataFrame({"a": [1]}), "n": 3, "_x": 1,
                                     "In": [], "f": lambda: 0})
    assert lignes[0].startswith("m : EnergyModel « f », non résolu, composants demande")
    assert any(l.startswith("zone : Area « FR »") for l in lignes)
    assert any("DataFrame polars 1 × 1" in l for l in lignes) and "n = 3" in lignes


def test_nombres_non_sources():
    systeme = C.aide_systeme()
    cellules = ["m = EnergyModel(hours=list(range(8760)), year_decs=[2055])"]
    demande = "ajoute une batterie de 2 h"
    sources = "\n".join([systeme, demande, *cellules])
    strictes = "\n".join([C.sources_strictes(systeme), demande, *cellules])
    code = ("zone.add_component(ConversionTechnology(name='pv', invest_cost=376_200.0, fixed_cost=9405, life_span=25,\n"
            "    finance_rate=0.04, power_capacity_investment_max=1000.0))\n"
            "bat = StorageTechnology(energy_to_power_ratio=2.0, invest_cost_power=192000.0,\n"
            "    factor_out={'electricity': 0.91}, factor_keep={'electricity': 0.0})\n"
            "fig, ax = plt.subplots(figsize=(12, 5)); x = prod[4000:4336]; pct = 100 * a / b")
    inconnus = C.nombres_non_sources(code, sources, strictes)
    assert inconnus == ["1000 (power_capacity_investment_max, ligne 2)"], inconnus
    assert C.nombres_non_sources("x = 1e9\ny = 12345\nz = [i for i in range(0, 5000)]", sources, strictes) \
        == ["1e+09 (ligne 1)", "12345 (ligne 2)"]
    # le plafond de l'exemple « revendre » (2 000 MWh) n'est pas une valeur sourcée : recopié, il est signalé
    demande = "permets à la zone de vendre son surplus au réseau"
    assert C.nombres_non_sources("m, z = modele_avec_revente('r', plafond_mwh=2000.0)",
                                 "\n".join([systeme, demande]), "\n".join([C.sources_strictes(systeme), demande])) \
        == ["2000 (plafond_mwh, ligne 1)"]


def test_verifier_a_renseigner_et_proposer_sans_serveur():
    code, avis = C.verifier("eol = ConversionTechnology(name='e', invest_cost=A_RENSEIGNER)", "", "")
    assert code.startswith("A_RENSEIGNER = None") and "A_RENSEIGNER" in avis[0]
    code2, avis2 = C.verifier("A_RENSEIGNER = None\nx = A_RENSEIGNER", "", "")
    assert code2.startswith("A_RENSEIGNER = None") and not avis2

    appels = []

    def faux(systeme, messages):
        appels.append(messages)
        if len(messages) == 1:
            return "```python\nprint(\n```", {"modele": "faux"}        # ne compile pas : une relance
        return "Voici.\n```python\nprint(2)\n```\nUne phrase.", {"modele": "faux"}

    prop = C.proposer("test", ["import polars as pl"], ["m : EnergyModel"], erreur="NameError: x",
                      appel=faux, systeme="# aide")
    assert prop.code == "print(2)" and prop.phrase == "Voici.\nUne phrase." and prop.mesures["essais"] == 2
    premier = appels[0][0]["content"]
    assert "Variables définies" in premier and "cellule 1" in premier and "a échoué : NameError: x" in premier
    assert "ne compile pas" in appels[1][-1]["content"]
    sans_code = C.proposer("t", [], appel=lambda s, m: ("rien", {}), systeme="# aide")
    assert sans_code.code is None and sans_code.avertissements

    coupes = []

    def coupe(systeme, messages):                   # réponse coupée par max_tokens : la relance demande plus court
        coupes.append(messages)
        if len(messages) == 1:
            return "Voici.\n```python\nx = 1\n", {"modele": "faux", "arret": "max_tokens"}
        return "```python\nx = 1\n```", {"modele": "faux", "arret": "end_turn"}

    assert C.proposer("t", [], appel=coupe, systeme="# aide").code == "x = 1"
    assert "coupée" in coupes[1][-1]["content"]
    # coupée deux fois : pas le texte brut, mais le conseil de découper la demande
    toujours = C.proposer("t", [], systeme="# aide", appel=lambda s, m: (
        "```python\nx = 1\n", {"arret": "max_tokens", "jetons_ecrits": 16000}))
    assert toujours.code is None and "Découpez la demande" in toujours.phrase and "```" not in toujours.phrase


def test_ollama_en_panne_n_est_pas_rappele():
    r = {**C.reglages(), "hote": "http://127.0.0.1:9", "cle": "cle-factice", "sans_ollama": False, "delai": 0.1}
    C._SANTE[r["hote"]] = (C.time.time(), True)      # Ollama annoncé joignable, mais il ne répond pas
    ancien = C._anthropic
    C._anthropic = lambda s, m, r: ("```python\nx = 1\n```", {"modele": "secours"})
    try:
        assert C.appeler("# aide", [{"role": "user", "content": "t"}], r)[1]["modele"] == "secours"
        assert C._SANTE[r["hote"]][1] is False       # la demande suivante va droit au secours
    finally:
        C._anthropic = ancien
        C._SANTE.pop(r["hote"], None)


def _refus(code, retry_after=None):
    import anthropic
    import httpx

    entetes = {"retry-after": retry_after} if retry_after else {}
    reponse = httpx.Response(code, headers=entetes, request=httpx.Request("POST", "https://api.anthropic.com"))
    classe = {401: anthropic.AuthenticationError, 429: anthropic.RateLimitError}.get(code, anthropic.InternalServerError)
    return classe("refus", response=reponse, body=None)


class _FauxClient:
    """Un client Anthropic qui lève les erreurs données, puis répond."""

    def __init__(self, erreurs):
        self.erreurs, self.appels, self.messages = list(erreurs), 0, self

    def create(self, **kw):
        from types import SimpleNamespace as N

        self.appels += 1
        if self.erreurs:
            raise self.erreurs.pop(0)
        usage = N(input_tokens=500, output_tokens=40, cache_read_input_tokens=7000, cache_creation_input_tokens=0)
        return N(content=[N(type="text", text="```python\nx = 1\n```")], usage=usage, model="faux",
                 stop_reason="end_turn")


def test_api_saturee_attend_puis_le_dit():
    r = {**C.reglages(), "cle": "cle-factice"}
    anciens, attentes = (C._client_anthropic, C._dormir), []
    C._dormir = attentes.append
    try:
        client = _FauxClient([_refus(429, "20"), _refus(529)])
        C._client_anthropic = lambda cle: client
        texte, mesures = C._anthropic("# aide", [{"role": "user", "content": "t"}], r)
        assert client.appels == 3 and "x = 1" in texte
        assert 20 <= attentes[0] <= 30 and 15 <= attentes[1] <= 22.5     # retry-after respecté, puis l'attente prévue
        assert mesures["cache_lu"] == 7000 and mesures["attente_api_s"] == sum(attentes)

        client = _FauxClient([_refus(429)] * 10)
        try:
            C._anthropic("# aide", [{"role": "user", "content": "t"}], r)
            raise AssertionError("ApiSaturee attendue")
        except C.ApiSaturee as e:
            assert client.appels == len(C.ATTENTES_API_S) + 1 and "relancez" in str(e)

        client = _FauxClient([_refus(401)])                             # clé expirée : pas de nouvel essai
        try:
            C._anthropic("# aide", [{"role": "user", "content": "t"}], r)
            raise AssertionError("ServeurInjoignable attendue")
        except C.ServeurInjoignable as e:
            assert client.appels == 1 and "refusée" in str(e)
    finally:
        C._client_anthropic, C._dormir = anciens


def test_cle_lue_dans_un_fichier(tmp_path=None):
    import tempfile

    dossier = Path(tmp_path or tempfile.mkdtemp())
    variables = {v: os.environ.pop(v, None) for v in ("POMMES_CRAFT_CLE", "ANTHROPIC_API_KEY")}
    ancien = C.FICHIER_CLE
    try:
        C.FICHIER_CLE = dossier / "absent"
        assert C.reglages()["cle"] == ""                         # ni variable ni fichier : pas de clé
        C.FICHIER_CLE = dossier / "cle"
        C.FICHIER_CLE.write_text("sk-essai-fichier\n")
        assert C.reglages()["cle"] == "sk-essai-fichier"         # le fichier, sans son retour à la ligne
        os.environ["ANTHROPIC_API_KEY"] = "sk-essai-anthropic"
        assert C.reglages()["cle"] == "sk-essai-anthropic"       # une variable passe avant le fichier
        os.environ["POMMES_CRAFT_CLE"] = "sk-essai-craft"
        assert C.reglages()["cle"] == "sk-essai-craft"
    finally:
        C.FICHIER_CLE = ancien
        for v, val in variables.items():
            os.environ.pop(v, None)
            if val is not None:
                os.environ[v] = val


def test_collecter_et_reduire_cellules():
    entrees = ["", "%matplotlib inline\nimport x", "%%craft\nfoo", "a = 1", "a = 1", "b = 2", "%load_ext pommes_cases.craft"]
    assert C.collecter_cellules(entrees, {5}) == ["import x", "a = 1"]
    longues = ["def f():\n    return 1", "x" * 15_000, "y" * 15_000, "z = 3"]
    assert C.reduire_cellules(longues, budget=21_000) == [longues[0], longues[2], longues[3]]


def test_commande_dans_un_shell():
    from IPython.core.interactiveshell import InteractiveShell

    ip = InteractiveShell.instance()
    try:
        C.load_ipython_extension(ip)
        ip.run_cell("a = 1")
        ip.run_cell("b = a + ")                                 # une cellule en erreur
        assert C.ETAT.derniere_erreur and C.ETAT.echecs
        poses = []
        ip.set_next_input = lambda code, replace=False: poses.append(code)
        ancien = C.appeler
        C.appeler = lambda systeme, messages: ("```python\nc = a + 1\n```\nUne addition.", {"modele": "faux"})
        try:
            prop = C.craft(ip, "ajoute un")
        finally:
            C.appeler = ancien
        assert prop.code == "c = a + 1" and poses == ["# %%craft : ajoute un\nc = a + 1"]
        # le contrôle tourne après la cellule qui résout un modèle
        ip.run_cell("import tests.test_craft as T\nm, zone = T._base('g')\n"
                    "with m.context():\n    zone.add_component(T._pv())\nm.run(store_linopy_model=True)")
        assert id(ip.user_ns["m"]) in C.ETAT.controles
    finally:
        InteractiveShell.clear_instance()


if __name__ == "__main__":
    noms = [n for n in dir() if n.startswith("test_")]
    for n in noms:
        globals()[n]()
        print("ok", n)
    print(f"{len(noms)} tests ok")
