"""Construire la page « jouer » d'un cas : un fichier HTML autonome, données embarquées, FR/EN.

Le modèle de page (``page_modele.html``) contient le marqueur ``/*__DONNEES__*/null`` ; :func:`render_page`
le remplace par les données du cas en JSON et vérifie que la page ne charge rien de l'extérieur (aucun
script, feuille de style, police ou image distante) : elle doit s'ouvrir hors ligne, depuis un clone.
La langue se choisit par ``?lang=en`` (français par défaut) ou par le bouton de la page.
"""

from __future__ import annotations

import json
import re
import subprocess
from datetime import date
from pathlib import Path

MARKER = "/*__DONNEES__*/null"
# Ressource chargée depuis le réseau : src=, href= de <link>, url() et @import vers http(s) ou //
_REMOTE = re.compile(r"""(<script[^>]+src=["']?(https?:)?//|<link[^>]+href=["']?(https?:)?//|url\(\s*["']?(https?:)?//|@import)""",
                     re.IGNORECASE)


def git_commit(path: Path) -> str:
    """Commit court du dépôt qui contient ``path`` (suffixé de « + modifs » si l'arbre n'est pas propre)."""
    run = lambda *a: subprocess.run(["git", "-C", str(path), *a], capture_output=True, text=True).stdout.strip()
    sha = run("rev-parse", "--short", "HEAD")
    if not sha:
        return "hors git"
    return sha + (" + modifs" if run("status", "--porcelain", "--", ".") else "")


def meta(case_dir: Path, **extra) -> dict:
    """Ce que chaque page imprime en pied : date de construction et commit (plus ``extra``)."""
    return {"date": date.today().isoformat(), "commit": git_commit(case_dir), **extra}


# Charte commune des pages « jouer » (décision du 23/11/2026, parcours du cours ES) : un encadré verdict en tête, la
# section des limites et le tableau des hypothèses, repérés par ces identifiants (voir _gabarit/page_modele.html).
SECTIONS = ("verdict", "limites", "hypotheses")


def render_page(template: Path, data: dict, out: Path, max_kb: int = 2000) -> int:
    """Écrit ``out`` à partir de ``template`` et ``data`` ; renvoie sa taille en octets."""
    html = template.read_text(encoding="utf-8")
    if MARKER not in html:
        raise ValueError(f"{template.name} : marqueur {MARKER} absent")
    manquantes = [s for s in SECTIONS if f'id="{s}"' not in html]
    if manquantes:
        raise ValueError(f"{template.parent.name}/{template.name} : section(s) {manquantes} absente(s) "
                         "(charte des pages : verdict, limites, hypothèses ; voir _gabarit/page_modele.html)")
    remote = _REMOTE.search(html)
    if remote:
        raise ValueError(f"{template.name} charge une ressource distante ({remote.group(0)!r}) : la page doit être autonome")
    payload = json.dumps(data, ensure_ascii=False, separators=(",", ":"), allow_nan=False).replace("</", "<\\/")
    html = html.replace(MARKER, payload)
    out.write_text(html, encoding="utf-8")
    size = len(html.encode("utf-8"))
    if size > max_kb * 1000:
        raise ValueError(f"{out.name} : {size / 1e3:.0f} ko, au-delà de {max_kb} ko")
    return size
