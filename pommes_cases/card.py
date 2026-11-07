"""La carte d'un cas (``card.yaml``) : ce que le site des cas montre avant le cours, en français et en anglais.

Chaque dossier de cas a sa carte : la question, ce qu'on y apprend, le niveau, la durée, les pistes de
mini-projet. Un cas qui n'a pas encore son dossier (ou dont le dossier ne suit pas le gabarit, comme ``00_prix``)
a sa carte dans ``docs/cartes/<id>.yaml`` ; la session qui crée le dossier l'y déplace (``card.yaml``), et la carte
du dossier l'emporte. Le site où les étudiants découvrent les cas et donnent leurs préférences les lit toutes avec
:func:`all_cards` ; ``python -m pommes_cases.card`` les contrôle et les écrit dans ``docs/cartes.json``.
Gabarit commenté : ``_gabarit/card.yaml``.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import yaml

REPO = Path(__file__).resolve().parent.parent
LANGS = ("fr", "en")
NIVEAUX = ("découverte", "intermédiaire", "avancé")
ETATS = ("prêt", "en cours", "prévu")
VAGUES = (1, 2)  # 1 : construit avant le cours ; 2 : annoncé, à construire en mini-projet
# champ → bilingue ?
CHAMPS = {
    "id": False, "etat": False, "niveau": False, "duree_tp_h": False, "titre": True, "question": True,
    "resume": True, "on_apprend": True, "prerequis": True, "pistes_mini_projet": True, "perimetre": True,
}
# champs facultatifs → bilingue ?
FACULTATIFS = {"vague": False, "prix": True, "point_de_depart": True, "dossier": False}


def check_card(card: dict, where: str = "card.yaml") -> list[str]:
    """Les écarts de ``card`` au format, une phrase par écart (liste vide si la carte est conforme)."""
    err = []
    presents = {**CHAMPS, **{k: b for k, b in FACULTATIFS.items() if k in card}}
    for champ, bilingue in presents.items():
        if champ not in card or card[champ] in (None, "", []):
            err.append(f"{where} : champ {champ!r} manquant")
            continue
        if bilingue:
            v = card[champ]
            if not isinstance(v, dict) or any(not v.get(lang) for lang in LANGS):
                err.append(f"{where} : {champ!r} doit avoir une version fr et une version en")
            elif isinstance(v["fr"], list) != isinstance(v["en"], list) or (
                    isinstance(v["fr"], list) and len(v["fr"]) != len(v["en"])):
                err.append(f"{where} : {champ!r} n'a pas le même nombre d'éléments en fr et en en")
    if card.get("niveau") not in NIVEAUX:
        err.append(f"{where} : niveau {card.get('niveau')!r} hors de {NIVEAUX}")
    if card.get("etat") not in ETATS:
        err.append(f"{where} : état {card.get('etat')!r} hors de {ETATS}")
    if card.get("vague", 1) not in VAGUES:
        err.append(f"{where} : vague {card.get('vague')!r} hors de {VAGUES}")
    return err


def load_card(path: str | Path) -> dict:
    path = Path(path)
    card = yaml.safe_load(path.read_text(encoding="utf-8"))
    err = check_card(card, str(path.relative_to(REPO) if path.is_relative_to(REPO) else path))
    if err:
        raise ValueError("\n".join(err))
    card["id"] = str(card["id"])
    card.setdefault("vague", 1)
    if path.name == "card.yaml":
        card["dossier"] = path.parent.name
    dossier = (path.parent if path.name == "card.yaml" else REPO / card["dossier"]) if card.get("dossier") else None
    for f in ("page.html", "notebook.ipynb"):
        card.setdefault("fichiers", {})[f.split(".")[0]] = (
            f"{dossier.name}/{f}" if dossier is not None and (dossier / f).exists() else None)
    return card


def all_cards(repo: Path = REPO) -> list[dict]:
    """Les cartes de tous les cas, triées par id : ``docs/cartes/*.yaml``, puis les ``card.yaml`` des dossiers de
    cas (sauf le gabarit), qui l'emportent à id égal."""
    cards = {c["id"]: c for c in (load_card(p) for p in sorted((repo / "docs" / "cartes").glob("*.yaml")))}
    cards |= {c["id"]: c for c in (load_card(p) for p in repo.glob("*/card.yaml") if not p.parent.name.startswith("_"))}
    return sorted(cards.values(), key=lambda c: c["id"])


if __name__ == "__main__":
    cards = all_cards()
    out = REPO / "docs" / "cartes.json"
    out.write_text(json.dumps(cards, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"{len(cards)} carte(s) conforme(s) → {out.relative_to(REPO)}")
    sys.exit(0)
