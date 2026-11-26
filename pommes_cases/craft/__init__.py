"""``%%craft`` : un assistant qui écrit une cellule pommes_craft dans le notebook de l'élève.

Dans un notebook du dépôt, après ``%load_ext pommes_cases.craft`` ::

    %%craft
    rajoute-moi une centrale PV

La commande envoie à un modèle de langage une aide fixe (l'API utile de pommes_craft, les règles, les données du dépôt,
les valeurs sourcées et des exemples), le code des cellules déjà exécutées sans erreur, l'inventaire des variables du
noyau et la demande. Elle **pose** la cellule proposée dans une nouvelle cellule, sous la demande, sans l'exécuter :
l'élève la lit, la corrige s'il veut, et la lance lui-même. Si elle échoue, il relance ``%%craft`` (« corrige ») : la
commande joint d'elle-même l'erreur de la dernière cellule.

Avant de poser la cellule, trois vérifications sans exécution : la syntaxe (une relance avec l'erreur si elle ne
compile pas), ``A_RENSEIGNER`` employé sans être défini (la ligne ``A_RENSEIGNER = None`` est ajoutée en tête), et les
nombres qui ne viennent ni de la demande, ni des cellules, ni du tableau sourcé de l'aide (signalés, pas bloqués).
Après chaque cellule exécutée, le contrôle de ``controle.py`` lit les modèles résolus et dit ce qui pèse (par exemple
un ``finance_rate`` laissé à 0 avec un investissement).

Le modèle : Ollama (``gemma4:26b``) d'abord ; en secours, l'API Anthropic si une clé est réglée. Réglages par
variables d'environnement, ou ``pommes_cases.craft.regler(...)`` :

- ``POMMES_CRAFT_HOTE`` (sinon ``OLLAMA_HOST``, sinon ``http://localhost:11434``) et ``POMMES_CRAFT_MODELE``
  (``gemma4:26b``) ;
- ``POMMES_CRAFT_CLE`` (sinon ``ANTHROPIC_API_KEY``, sinon la première ligne du fichier ``~/.config/pommes_craft/cle``)
  et ``POMMES_CRAFT_SECOURS_MODELE`` (``claude-haiku-5-5``) ;
- ``POMMES_CRAFT_DELAI`` : secondes d'attente d'Ollama avant le secours (60).

``proposer()`` est la fonction que la commande et le banc d'essai (``tests/banc_craft.py``) appellent tous deux.
"""

from __future__ import annotations

import ast
import json
import os
import random
import re
import socket
import time
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable

import yaml

import pommes_cases  # noqa: F401  (tait les avertissements de linopy)
from pommes_cases.craft.controle import controler, est_modele, inventaire  # noqa: F401

ICI = Path(__file__).parent
AIDE = ICI / "aide.md"
EXEMPLES = ICI / "exemples.yaml"
MODELE_OLLAMA = "gemma4:26b"
MODELE_SECOURS = "claude-haiku-5-5"
#: budget de caractères pour les cellules envoyées (≈ 6 000 jetons)
BUDGET_CELLULES = 21_000
MOT_A_RENSEIGNER = "A_RENSEIGNER"
#: la clé de secours, sur une ligne, quand ni POMMES_CRAFT_CLE ni ANTHROPIC_API_KEY ne sont réglées
FICHIER_CLE = Path.home() / ".config" / "pommes_craft" / "cle"
#: attentes avant chaque nouvel essai quand l'API de secours refuse (429 trop de demandes, 529 surchargée, 5xx,
#: réseau) : une salle qui bascule d'un coup sur l'API se répartit sur une minute au lieu d'échouer d'un bloc
ATTENTES_API_S = (5.0, 15.0, 40.0)
#: plafond de sortie de l'API de secours. Il compte aussi la réflexion du modèle, invisible dans la réponse : à
#: 4 096, Haiku 5.5 a coupé deux fois la cellule « batterie + figure » de Théo (26/11) avant la fin du bloc
MAX_JETONS_API = 16_000


class ServeurInjoignable(RuntimeError):
    """Aucun modèle de langage ne répond : ni Ollama, ni l'API de secours."""


class ApiSaturee(ServeurInjoignable):
    """L'API de secours refuse encore après les attentes de ``ATTENTES_API_S`` (limite de débit, surcharge)."""


# ----------------------------------------------------------------------------------------------- réglages


def _cle_du_fichier() -> str:
    """La clé écrite dans ``FICHIER_CLE`` (première ligne), ou rien si le fichier manque."""
    try:
        lignes = FICHIER_CLE.read_text(encoding="utf-8").split()
    except OSError:
        return ""
    return lignes[0] if lignes else ""


def reglages() -> dict[str, Any]:
    """Les réglages courants, lus dans l'environnement (et la clé, à défaut, dans ``FICHIER_CLE``)."""
    hote = os.environ.get("POMMES_CRAFT_HOTE") or os.environ.get("OLLAMA_HOST") or "http://localhost:11434"
    if not hote.startswith("http"):
        hote = "http://" + hote
    return {"hote": hote.rstrip("/"),
            "modele": os.environ.get("POMMES_CRAFT_MODELE", MODELE_OLLAMA),
            "cle": os.environ.get("POMMES_CRAFT_CLE") or os.environ.get("ANTHROPIC_API_KEY") or _cle_du_fichier(),
            "secours_modele": os.environ.get("POMMES_CRAFT_SECOURS_MODELE", MODELE_SECOURS),
            "delai": float(os.environ.get("POMMES_CRAFT_DELAI", "60")),
            "num_ctx": int(os.environ.get("POMMES_CRAFT_NUM_CTX", "16384")),
            "num_predict": int(os.environ.get("POMMES_CRAFT_NUM_PREDICT", "700")),
            "sans_ollama": os.environ.get("POMMES_CRAFT_SANS_OLLAMA", "") not in ("", "0")}


def regler(hote: str | None = None, modele: str | None = None, cle: str | None = None,
           secours_modele: str | None = None, delai: float | None = None) -> dict[str, Any]:
    """Change les réglages pour la session (écrit les variables d'environnement) et les renvoie."""
    for var, val in (("POMMES_CRAFT_HOTE", hote), ("POMMES_CRAFT_MODELE", modele), ("POMMES_CRAFT_CLE", cle),
                     ("POMMES_CRAFT_SECOURS_MODELE", secours_modele), ("POMMES_CRAFT_DELAI", delai)):
        if val is not None:
            os.environ[var] = str(val)
    _SANTE.clear()
    return reglages()


# ----------------------------------------------------------------------------------------------- l'aide


def exemples(seulement_fixes: bool = False) -> list[dict[str, str]]:
    """La bibliothèque d'exemples (demande, cellule, phrase, fixe)."""
    data = yaml.safe_load(EXEMPLES.read_text(encoding="utf-8")) or {}
    out = [e for e in data.get("exemples", []) if e.get("demande") and e.get("cellule")]
    return [e for e in out if e.get("fixe")] if seulement_fixes else out


def _rendre_exemples(liste: list[dict[str, str]]) -> str:
    blocs = []
    for e in liste:
        blocs.append(f"Demande : {e['demande'].strip()}\n\n```python\n{e['cellule'].rstrip()}\n```\n\n"
                     f"{e.get('phrase', '').strip()}")
    return "\n\n".join(blocs)


def aide_systeme() -> str:
    """Le message système : l'aide fixe, puis le bloc d'exemples fixes (Tranché du 24/11 : bloc fixe d'abord)."""
    texte = AIDE.read_text(encoding="utf-8").rstrip()
    fixes = exemples(seulement_fixes=True)
    if fixes:
        texte += ("\n\n# Exemples\n\nDes demandes typiques et la cellule attendue, dans le notebook `premier_modele` "
                  "(où `modele_de_base`, `p`, `prix`, `pv_dispo` et `pv()` existent déjà). Adapte-les aux cellules "
                  "qu'on te donne.\n\n" + _rendre_exemples(fixes))
    return texte + "\n"


# ----------------------------------------------------------------------------------------------- le message


def message_utilisateur(demande: str, cellules: list[str], variables: list[str] = (),
                        erreur: str | None = None) -> str:
    parts = []
    if variables:
        parts.append("Variables définies dans le noyau :\n" + "\n".join(f"- {v}" for v in variables))
    if cellules:
        contexte = "\n\n".join(f"# --- cellule {i + 1}\n{c.rstrip()}" for i, c in enumerate(cellules))
        parts.append(f"Cellules déjà exécutées :\n\n```python\n{contexte}\n```")
    else:
        parts.append("Aucune cellule n'a encore été exécutée : charge toi-même ce dont tu as besoin.")
    if erreur:
        parts.append(f"La dernière cellule exécutée a échoué : {erreur.strip()}")
    parts.append(f"Demande de l'élève : {demande.strip()}")
    return "\n\n".join(parts)


def reduire_cellules(cellules: list[str], budget: int = BUDGET_CELLULES) -> list[str]:
    """Garde les cellules dans le budget : les définitions (def, class, import) toujours, les autres de la plus
    récente à la plus ancienne."""
    total = sum(len(c) for c in cellules)
    if total <= budget:
        return list(cellules)
    gardees = list(cellules)
    for i, c in enumerate(cellules):                # on retire d'abord les plus anciennes sans définition
        if total <= budget:
            break
        if not re.search(r"^(def |class |import |from )", c, re.M):
            total -= len(c)
            gardees[i] = None
    return [c for c in gardees if c is not None]


# ----------------------------------------------------------------------------------------------- les clients


_SANTE: dict[str, tuple[float, bool]] = {}


def ollama_repond(hote: str, delai: float = 3.0) -> bool:
    """Vrai si un serveur Ollama répond à ``hote`` (résultat gardé cinq minutes)."""
    t, ok = _SANTE.get(hote, (0.0, False))
    if time.time() - t < 300:
        return ok
    try:
        with urllib.request.urlopen(f"{hote}/api/tags", timeout=delai) as r:
            ok = r.status == 200
    except (urllib.error.URLError, socket.timeout, OSError, ValueError):
        ok = False
    _SANTE[hote] = (time.time(), ok)
    return ok


def _ollama(systeme: str, messages: list[dict[str, str]], r: dict[str, Any]) -> tuple[str, dict[str, Any]]:
    corps = {"model": r["modele"], "stream": False, "think": False, "keep_alive": "8h",
             "options": {"num_ctx": r["num_ctx"], "num_predict": r["num_predict"]},
             "messages": [{"role": "system", "content": systeme}, *messages]}
    req = urllib.request.Request(f"{r['hote']}/api/chat", json.dumps(corps).encode(),
                                 {"Content-Type": "application/json"})
    t = time.time()
    rep = json.load(urllib.request.urlopen(req, timeout=r["delai"]))
    mesures = {"serveur": "ollama", "modele": r["modele"], "duree_s": round(time.time() - t, 1),
               "jetons_lus": rep.get("prompt_eval_count"), "jetons_ecrits": rep.get("eval_count"),
               "lecture_s": round(rep.get("prompt_eval_duration", 0) / 1e9, 1),
               "ecriture_s": round(rep.get("eval_duration", 0) / 1e9, 1), "arret": rep.get("done_reason")}
    return rep["message"]["content"], mesures


def _client_anthropic(cle: str) -> Any:
    import anthropic  # présent dans le venv du cours (pommes-assistant[all])

    # pas de relance dans le SDK : _anthropic les fait elle-même, plus espacées, et le dit à l'élève
    return anthropic.Anthropic(api_key=cle, max_retries=0, timeout=120.0)


_dormir = time.sleep   # remplacé dans les tests


def _attente_api(e: Exception, prevue: float) -> float:
    """L'attente avant le prochain essai : au moins ``retry-after`` s'il est donné, plus un aléa qui désynchronise
    les élèves refusés à la même seconde."""
    reponse = getattr(e, "response", None)
    try:
        demandee = float(reponse.headers.get("retry-after", 0)) if reponse is not None else 0.0
    except (TypeError, ValueError):
        demandee = 0.0
    base = min(max(prevue, demandee), 60.0)
    return round(base * random.uniform(1.0, 1.5), 1)


def _anthropic(systeme: str, messages: list[dict[str, str]], r: dict[str, Any]) -> tuple[str, dict[str, Any]]:
    import anthropic

    client = _client_anthropic(r["cle"])
    t = time.time()
    attendu = 0.0
    for essai in range(len(ATTENTES_API_S) + 1):
        try:
            rep = client.messages.create(
                model=r["secours_modele"], max_tokens=max(MAX_JETONS_API, r["num_predict"]),
                system=[{"type": "text", "text": systeme, "cache_control": {"type": "ephemeral"}}],
                messages=messages)
            break
        except (anthropic.AuthenticationError, anthropic.PermissionDeniedError) as e:
            raise ServeurInjoignable(
                "La clé de l'API de secours est refusée (elle a peut-être expiré). Prévenez l'équipe "
                "enseignante.") from e
        except (anthropic.APIStatusError, anthropic.APIConnectionError) as e:
            code = getattr(e, "status_code", None)
            if code is not None and code != 429 and code < 500:   # requête mal formée : relancer n'y changerait rien
                raise
            if essai == len(ATTENTES_API_S):
                raise ApiSaturee(
                    f"L'API de secours est saturée (trop de demandes en même temps) et n'a pas répondu après "
                    f"{round(attendu)} s d'attente. Patientez une minute puis relancez la cellule %%craft.") from e
            attente = _attente_api(e, ATTENTES_API_S[essai])
            raison = "trop de demandes en même temps" if code == 429 else f"API indisponible ({code or 'réseau'})"
            print(f"L'API de secours refuse : {raison}. Nouvel essai dans {attente:.0f} s…", flush=True)
            _dormir(attente)
            attendu += attente
    texte = "".join(b.text for b in rep.content if b.type == "text")
    u = rep.usage
    mesures = {"serveur": "anthropic", "modele": rep.model, "duree_s": round(time.time() - t, 1),
               "jetons_lus": (u.input_tokens or 0) + (getattr(u, "cache_read_input_tokens", 0) or 0)
               + (getattr(u, "cache_creation_input_tokens", 0) or 0),
               "jetons_ecrits": u.output_tokens, "cache_lu": getattr(u, "cache_read_input_tokens", 0) or 0,
               "cache_ecrit": getattr(u, "cache_creation_input_tokens", 0) or 0,
               "reflexion": sum(1 for b in rep.content if b.type == "thinking"), "texte_car": len(texte),
               "attente_api_s": attendu, "arret": rep.stop_reason}
    return texte, mesures


def appeler(systeme: str, messages: list[dict[str, str]], r: dict[str, Any] | None = None
            ) -> tuple[str, dict[str, Any]]:
    """Ollama si un serveur répond, sinon l'API de secours si une clé est réglée, sinon ``ServeurInjoignable``."""
    r = r or reglages()
    if not r["sans_ollama"] and ollama_repond(r["hote"]):
        try:
            return _ollama(systeme, messages, r)
        except (urllib.error.URLError, socket.timeout, OSError, KeyError, ValueError) as e:
            _SANTE[r["hote"]] = (time.time(), False)   # cinq minutes sans Ollama : pas de nouvelle attente de `delai`
            if not r["cle"]:
                raise ServeurInjoignable(
                    f"Ollama ({r['hote']}, {r['modele']}) n'a pas répondu : {e}. Aucune clé d'API de secours "
                    f"n'est réglée (POMMES_CRAFT_CLE). Réessayez dans un instant.") from e
    if r["cle"]:
        return _anthropic(systeme, messages, r)
    raise ServeurInjoignable(
        f"Aucun serveur de modèle ne répond. Ollama n'est pas joignable à {r['hote']} (sur le JupyterHub, il doit "
        f"tourner sur la machine ; ailleurs, installez-le ou réglez POMMES_CRAFT_HOTE), et aucune clé d'API de secours "
        f"n'est réglée (POMMES_CRAFT_CLE, ou pommes_cases.craft.regler(cle=…)).")


# ----------------------------------------------------------------------------------------------- vérifications


_BLOC = re.compile(r"```(?:python|py)?[ \t]*\n(.*?)```", re.S)


def extraire(reponse: str) -> tuple[str | None, str]:
    """Le premier bloc de code de la réponse, et la phrase d'explication (le texte hors blocs)."""
    blocs = _BLOC.findall(reponse)
    code = blocs[0].strip("\n") if blocs else None
    phrase = _BLOC.sub("", reponse).strip()
    phrase = re.sub(r"\n{2,}", "\n", phrase)
    return code, phrase


_NOMBRE = re.compile(r"(?<![\w.])(\d[\d _  ]*(?:[.,]\d+)?(?:e-?\d+)?)(?![\w])", re.I)


def nombres_du_texte(texte: str) -> set[float]:
    """Les nombres écrits dans un texte (« 376 200 », « 600_000.0 », « 0,91 », « 1e9 »), avec leurs conversions
    par mille (€/kW ↔ €/MW)."""
    out: set[float] = set()
    for brut in _NOMBRE.findall(texte):
        s = re.sub(r"[ _  ]", "", brut).replace(",", ".")
        try:
            x = float(s)
        except ValueError:
            continue
        out |= {x, x * 1000, x / 1000}
    return out


_PARAM_MODELE = re.compile(r"cost|capacity|life_span|rate|ratio|factor|price|dissipation|emission|yearly|budget|"
                           r"demand|planning_step|year_ref|duration|level|plafond|_mwh?$")
_SAUF_FONCTIONS = {"subplots", "figure", "set_size_inches", "linspace", "arange", "range", "round", "legend",
                   "set_xlim", "set_ylim", "xlim", "ylim", "tight_layout", "bar", "hist", "text", "annotate"}
_SAUF_MOTS = {"figsize", "lw", "linewidth", "alpha", "fontsize", "dpi", "s", "markersize", "bins", "rotation",
              "pad", "ncol", "loc", "zorder", "width", "height"}
#: nombres d'usage courant hors paramètre de modèle (heures, pourcentage, conversions)
_COURANTS = {24.0, 100.0, 168.0, 365.0, 8760.0, 8761.0, 1e3, 1e6, 60.0, 12.0, 7.0}
#: ceux qui restent admis comme paramètre de modèle (durées, pourcentage) ; pas 1 000 ni 1 000 000, qui sont
#: les bornes de capacité qu'un modèle invente
_COURANTS_STRICTS = {24.0, 100.0, 168.0, 365.0, 8760.0, 8761.0, 60.0, 12.0, 7.0}


def sources_strictes(systeme: str) -> str:
    """La part de l'aide qui peut sourcer un paramètre de modèle : le tableau « Valeurs sourcées » et les lignes qui
    parlent de la durée de vie (l'horizon), pas les règles d'unités (× 1000) ni les exemples."""
    debut = systeme.find("# Valeurs sourcées")
    fin = systeme.find("# Exemples", debut + 1)
    table = systeme[debut:fin if fin > debut else None] if debut >= 0 else ""
    lignes = [l for l in systeme.splitlines() if "life_span" in l and "# Exemples" not in l]
    return table + "\n" + "\n".join(lignes)


def nombres_non_sources(code: str, sources: str, strictes: str | None = None) -> list[str]:
    """Les nombres de la cellule absents des sources, avec leur rôle.

    Un nombre passé en paramètre de modèle (coût, capacité, durée, taux, facteur, prix…) est toujours contrôlé, et
    contre ``strictes`` (la demande, les cellules, le tableau sourcé) ; un nombre de figure (taille, épaisseur),
    d'indice ou de tranche ne l'est pas ; les petits nombres (moins de 10) et les nombres d'usage courant (24, 100,
    8 760…) hors paramètre de modèle non plus, et les autres sont cherchés dans ``sources`` (tout le contexte)."""
    try:
        arbre = ast.parse(code)
    except SyntaxError:
        return []
    connus = nombres_du_texte(sources)
    connus_stricts = (nombres_du_texte(strictes) if strictes is not None else connus) | {0.0, 1.0, -1.0} | _COURANTS_STRICTS
    sauf: set[int] = set()                 # identifiants des nœuds à ignorer
    roles: dict[int, str] = {}             # nœud -> nom du paramètre
    for noeud in ast.walk(arbre):
        if isinstance(noeud, ast.Call):
            f = noeud.func
            nom = f.attr if isinstance(f, ast.Attribute) else getattr(f, "id", "")
            if nom in _SAUF_FONCTIONS:
                for a in noeud.args:
                    sauf |= {id(n) for n in ast.walk(a)}
            for kw in noeud.keywords:
                if kw.arg in _SAUF_MOTS:
                    sauf |= {id(n) for n in ast.walk(kw.value)}
                elif kw.arg and _PARAM_MODELE.search(kw.arg):
                    for n in ast.walk(kw.value):
                        roles[id(n)] = kw.arg
        elif isinstance(noeud, (ast.Slice, ast.Subscript)):
            cible = noeud if isinstance(noeud, ast.Slice) else noeud.slice
            sauf |= {id(n) for n in ast.walk(cible)}
    vus: list[str] = []
    for noeud in ast.walk(arbre):
        if not isinstance(noeud, ast.Constant) or isinstance(noeud.value, bool) \
                or not isinstance(noeud.value, (int, float)) or id(noeud) in sauf:
            continue
        x = float(noeud.value)
        role = roles.get(id(noeud))
        if role is None and (abs(x) < 10 or x in _COURANTS):
            continue
        if any(abs(x - k) <= 1e-9 * max(1.0, abs(k)) for k in (connus_stricts if role else connus)):
            continue
        texte = f"{noeud.value:g}" + (f" ({role}, ligne {noeud.lineno})" if role else f" (ligne {noeud.lineno})")
        if texte not in vus:
            vus.append(texte)
    return vus


def a_renseigner_sans_definition(code: str) -> bool:
    try:
        arbre = ast.parse(code)
    except SyntaxError:
        return False
    lu = defini = False
    for n in ast.walk(arbre):
        if isinstance(n, ast.Name) and n.id == MOT_A_RENSEIGNER:
            if isinstance(n.ctx, ast.Store):
                defini = True
            else:
                lu = True
    return lu and not defini


def verifier(code: str, sources: str, strictes: str | None = None) -> tuple[str, list[str]]:
    """Les vérifications sans exécution : rend la cellule (corrigée s'il faut) et les avertissements."""
    avis: list[str] = []
    if a_renseigner_sans_definition(code):
        code = f"{MOT_A_RENSEIGNER} = None  # valeur à renseigner avant de lancer\n" + code
        avis.append("La cellule attend une valeur que personne n'a donnée (A_RENSEIGNER) : renseignez-la avant de "
                    "lancer, sinon elle échouera.")
    inconnus = nombres_non_sources(code, sources, strictes)
    if inconnus:
        avis.append("Nombres que je ne retrouve ni dans la demande, ni dans les cellules, ni dans les valeurs "
                    "sourcées de l'aide : " + " ; ".join(inconnus) + ". Vérifiez d'où ils viennent.")
    return code, avis


# ----------------------------------------------------------------------------------------------- proposer


@dataclass
class Proposition:
    code: str | None
    phrase: str
    avertissements: list[str] = field(default_factory=list)
    mesures: dict[str, Any] = field(default_factory=dict)
    reponses: list[str] = field(default_factory=list)


def proposer(demande: str, cellules: list[str], variables: list[str] = (), erreur: str | None = None,
             appel: Callable[[str, list[dict[str, str]]], tuple[str, dict[str, Any]]] | None = None,
             systeme: str | None = None) -> Proposition:
    """Demande une cellule au modèle, la vérifie sans l'exécuter, et la rend avec la phrase d'explication.

    ``appel(systeme, messages)`` remplace le serveur (pour les tests) ; ``systeme`` remplace l'aide."""
    appel = appel or appeler
    systeme = systeme if systeme is not None else aide_systeme()
    cellules = reduire_cellules(list(cellules))
    messages = [{"role": "user", "content": message_utilisateur(demande, cellules, list(variables), erreur)}]
    sources = "\n".join([systeme, demande, *cellules])
    strictes = "\n".join([sources_strictes(systeme), demande, *cellules])
    reponses: list[str] = []
    mesures: dict[str, Any] = {}
    t0 = time.time()
    for essai in (1, 2):
        texte, mesures = appel(systeme, messages)
        reponses.append(texte)
        code, phrase = extraire(texte)
        probleme = None
        if code is None and mesures.get("arret") in ("max_tokens", "length"):
            probleme = ("Ta réponse a été coupée avant la fin du bloc ```python. Recommence plus court : UNE cellule, "
                        "sans commentaire superflu, et une seule phrase d'explication après le bloc.")
        elif code is None:
            probleme = "Ta réponse n'a pas de bloc ```python. Réponds par UNE cellule de code dans un bloc ```python."
        else:
            try:
                compile(code, "<craft>", "exec")
            except SyntaxError as e:
                probleme = f"La cellule ne compile pas : {type(e).__name__}: {e}. Corrige-la."
        if probleme is None or essai == 2:
            break
        messages += [{"role": "assistant", "content": texte}, {"role": "user", "content": probleme}]
    mesures = {**mesures, "essais": len(reponses), "duree_totale_s": round(time.time() - t0, 1)}
    if code is None and mesures.get("arret") in ("max_tokens", "length"):
        return Proposition(None, f"La réponse a été coupée avant la fin de la cellule ({mesures.get('jetons_ecrits')} "
                           "jetons écrits, deux essais). Découpez la demande : une chose par %%craft (par exemple "
                           "la batterie d'abord, la figure ensuite).", [], mesures, reponses)
    if code is None:
        return Proposition(None, phrase or "Le modèle n'a pas renvoyé de code.", ["Pas de bloc de code dans la "
                           "réponse : reformulez la demande."], mesures, reponses)
    try:
        compile(code, "<craft>", "exec")
    except SyntaxError as e:
        return Proposition(code, phrase, [f"La cellule ne compile pas ({e}) : à corriger à la main."], mesures,
                           reponses)
    code, avis = verifier(code, sources, strictes)
    return Proposition(code, phrase, avis, mesures, reponses)


# ----------------------------------------------------------------------------------------------- le noyau


_IGNORES = {"In", "Out", "exit", "quit", "get_ipython", "open", "display"}


def _decrire(nom: str, v: Any) -> str | None:
    cls = type(v).__name__
    mod = type(v).__module__ or ""
    if est_modele(v):
        comps = [c for cs in _composants_par_zone(v).values() for c in cs]
        etat = "résolu" if getattr(v, "linopy_model", None) is not None else "non résolu"
        return f"{nom} : EnergyModel « {getattr(v, 'name', '')} », {etat}, composants {', '.join(comps) or 'aucun'}"
    if mod.startswith("pommes_craft"):
        if cls == "Area":
            return f"{nom} : Area « {getattr(v, 'name', '')} », composants " \
                   f"{', '.join(getattr(v, 'components', {}) or []) or 'aucun'}"
        return f"{nom} : {cls} « {getattr(v, 'name', '')} »"
    if callable(v) and getattr(v, "__module__", None) == "__main__" and not isinstance(v, type):
        try:
            import inspect
            return f"{nom}{inspect.signature(v)} : fonction définie dans le notebook"
        except (TypeError, ValueError):
            return f"{nom}() : fonction définie dans le notebook"
    if mod.startswith("polars") and cls == "DataFrame":
        return f"{nom} : DataFrame polars {v.height} × {v.width}, colonnes {', '.join(map(str, v.columns[:8]))}"
    if mod.startswith("polars") and cls == "Series":
        return f"{nom} : Series polars de {len(v)} valeurs ({v.name})"
    if mod.startswith("pandas") and cls == "DataFrame":
        return f"{nom} : DataFrame pandas {v.shape[0]} × {v.shape[1]}, colonnes {', '.join(map(str, list(v.columns)[:8]))}"
    if mod.startswith("numpy") and cls == "ndarray":
        return f"{nom} : tableau numpy de forme {tuple(v.shape)}"
    if isinstance(v, (int, float, str)) and not isinstance(v, bool):
        s = repr(v)
        return f"{nom} = {s[:60]}"
    if isinstance(v, (dict, list, tuple)):
        return f"{nom} : {cls} de {len(v)} éléments"
    return None


def _composants_par_zone(m: Any) -> dict[str, list[str]]:
    areas = getattr(m, "areas", None) or {}
    if isinstance(areas, dict):
        return {str(n): list(getattr(a, "components", {}) or []) for n, a in areas.items()}
    return {}


def inventaire_variables(espace: dict[str, Any], maximum: int = 40) -> list[str]:
    """Une ligne par variable utile du noyau : modèles, zones, composants, fonctions, tableaux, nombres."""
    lignes: list[tuple[int, str]] = []
    for nom, v in list(espace.items()):
        if nom.startswith("_") or nom in _IGNORES or isinstance(v, type) or type(v).__name__ == "module":
            continue
        d = _decrire(nom, v)
        if d is not None:
            rang = 0 if est_modele(v) else 1 if type(v).__module__.startswith("pommes_craft") else 2
            lignes.append((rang, d))
    lignes.sort(key=lambda x: x[0])
    return [d for _, d in lignes[:maximum]]


def nettoyer_cellule(code: str) -> str | None:
    """Le code d'une cellule sans ses commandes ``%``/``!`` ; None si elle est à écarter (``%%craft``, vide)."""
    s = code.strip()
    if not s or s.startswith("%%craft") or "load_ext" in s:
        return None
    lignes = []
    for l in code.splitlines():
        if l.lstrip().startswith(("%", "!")):
            indent = l[: len(l) - len(l.lstrip())]
            if indent:                       # dans un bloc : on garde la structure du code
                lignes.append(indent + "pass  # (commande de notebook retirée)")
            continue
        lignes.append(l)
    s = "\n".join(lignes).strip("\n")
    return s or None


def collecter_cellules(entrees: list[str], echecs: set[int] = frozenset()) -> list[str]:
    """Les cellules à envoyer, à partir de l'historique ``In`` (``In[0]`` est vide) : sans les ``%%craft``, sans les
    cellules en erreur, une seule fois chacune (la dernière occurrence)."""
    cellules = []
    for i, brut in enumerate(entrees):
        if i == 0 or i in echecs or not isinstance(brut, str):
            continue
        c = nettoyer_cellule(brut)
        if c is not None:
            cellules.append(c)
    vues: dict[str, int] = {}
    for i, c in enumerate(cellules):
        vues[c] = i                          # la dernière occurrence gagne
    return [c for i, c in enumerate(cellules) if vues[c] == i]


class _Etat:
    """Ce que le crochet ``post_run_cell`` retient : les cellules en erreur, la dernière erreur, les modèles déjà
    contrôlés."""

    def __init__(self) -> None:
        self.echecs: set[int] = set()
        self.derniere_erreur: str | None = None
        self.controles: set[int] = set()
        self.compte_derniere: int | None = None


ETAT = _Etat()


def _texte_erreur(result: Any) -> str | None:
    e = getattr(result, "error_in_exec", None) or getattr(result, "error_before_exec", None)
    return f"{type(e).__name__}: {e}" if e is not None else None


def _apres_cellule(result: Any, ip: Any = None) -> None:
    """Crochet ``post_run_cell`` : note l'issue de la cellule et contrôle les modèles qui viennent d'être résolus."""
    if ip is None:
        ip = getattr(getattr(result, "info", None), "shell", None)
    n = getattr(result, "execution_count", None)
    brut = getattr(getattr(result, "info", None), "raw_cell", "") or ""
    if brut.strip().startswith("%%craft"):
        return
    ok = bool(getattr(result, "success", True))
    err = _texte_erreur(result)
    if n is not None and not ok:
        ETAT.echecs.add(n)
    ETAT.derniere_erreur = None if ok else err
    ETAT.compte_derniere = n
    if not ok or ip is None:
        return
    try:
        for nom, v in list(ip.user_ns.items()):
            if nom.startswith("_") or not est_modele(v) or getattr(v, "linopy_model", None) is None \
                    or id(v) in ETAT.controles:
                continue
            ETAT.controles.add(id(v))
            avis = controler(v)
            if avis:
                print(f"\nContrôle craft du modèle « {nom} » :")
                for a in avis:
                    print(f"  ⚠ {a}")
    except Exception as e:  # le contrôle ne doit jamais casser la cellule
        print(f"(contrôle craft interrompu : {type(e).__name__}: {e})")


def _demande_en_titre(demande: str) -> str:
    d = " ".join(demande.split())
    return d if len(d) <= 90 else d[:87] + "…"


def craft(ip: Any, demande: str, poser: bool = True) -> Proposition | None:
    """Le corps de la commande ``%%craft`` : contexte, proposition, pose de la cellule, affichage."""
    demande = demande.strip()
    if not demande:
        print("Écrivez votre demande sous %%craft, par exemple : rajoute-moi une centrale PV")
        return None
    r = reglages()
    cellules = collecter_cellules(ip.user_ns.get("In", []), ETAT.echecs)
    variables = inventaire_variables(ip.user_ns)
    serveur = (f"{r['modele']} (Ollama, {r['hote']})" if not r["sans_ollama"] and ollama_repond(r["hote"])
               else f"{r['secours_modele']} (API Anthropic)" if r["cle"] else "aucun serveur")
    print(f"Je demande une cellule à {serveur}…", flush=True)
    try:
        prop = proposer(demande, cellules, variables, ETAT.derniere_erreur)
    except ServeurInjoignable as e:
        print(f"Pas de cellule : {e}")
        return None
    except Exception as e:
        print(f"Pas de cellule : {type(e).__name__}: {e}")
        return None
    m = prop.mesures
    detail = f"{m.get('duree_totale_s', '?')} s, {m.get('modele', '')}"
    if m.get("jetons_lus"):
        detail += f", {m['jetons_lus']} jetons lus, {m.get('jetons_ecrits') or '?'} écrits"
    if prop.code is None:
        print(f"Le modèle n'a pas renvoyé de cellule ({detail}). {prop.phrase}")
        return prop
    if poser:
        ip.set_next_input(f"# %%craft : {_demande_en_titre(demande)}\n{prop.code}", replace=False)
    print(f"Cellule posée ci-dessous, à relire puis à lancer vous-même (Maj + Entrée) · {detail}")
    if prop.phrase:
        print(prop.phrase)
    for a in prop.avertissements:
        print(f"  ⚠ {a}")
    return prop


def load_ipython_extension(ip: Any) -> None:
    """``%load_ext pommes_cases.craft`` : enregistre ``%%craft`` et le contrôle après chaque cellule."""
    from IPython.core.magic import Magics, cell_magic, magics_class

    @magics_class
    class CraftMagics(Magics):
        @cell_magic
        def craft(self, line: str, cell: str) -> None:
            """%%craft <demande> : pose une cellule pommes_craft écrite par le modèle, sans l'exécuter."""
            craft(self.shell, (line + "\n" + cell))

    ip.register_magics(CraftMagics)
    ip.events.register("post_run_cell", lambda result: _apres_cellule(result, ip))
    r = reglages()
    print("%%craft est prêt : écrivez votre demande sous %%craft dans une cellule. "
          f"Modèle : {r['modele']} par Ollama ({r['hote']})" + (f", secours {r['secours_modele']}" if r["cle"] else "")
          + ". Après chaque cellule, un contrôle signale les valeurs laissées au défaut qui pèsent.")


def unload_ipython_extension(ip: Any) -> None:  # pragma: no cover
    pass
