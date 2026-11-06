"""La carte d'un cas (``card.yaml``) : ce que le site des cas montre avant le cours, en français et en anglais.

Chaque dossier de cas a sa carte : la question, ce qu'on y apprend, le niveau, la durée, les pistes de
mini-projet. Le site où les étudiants découvrent les cas et donnent leurs préférences les lit toutes avec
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
# champ → bilingue ?
CHAMPS = {
    "id": False, "etat": False, "niveau": False, "duree_tp_h": False, "titre": True, "question": True,
    "resume": True, "on_apprend": True, "prerequis": True, "pistes_mini_projet": True, "perimetre": True,
}


def check_card(card: dict, where: str = "card.yaml") -> list[str]:
    """Les écarts de ``card`` au format, une phrase par écart (liste vide si la carte est conforme)."""
    err = []
    for champ, bilingue in CHAMPS.items():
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
    return err


def load_card(path: str | Path) -> dict:
    path = Path(path)
    card = yaml.safe_load(path.read_text(encoding="utf-8"))
    err = check_card(card, str(path.relative_to(REPO) if path.is_relative_to(REPO) else path))
    if err:
        raise ValueError("\n".join(err))
    card["dossier"] = path.parent.name
    for f in ("page.html", "notebook.ipynb"):
        card.setdefault("fichiers", {})[f.split(".")[0]] = f"{path.parent.name}/{f}" if (path.parent / f).exists() else None
    return card


def all_cards(repo: Path = REPO) -> list[dict]:
    """Les cartes de tous les cas du dépôt (dossiers qui ont un ``card.yaml``, sauf le gabarit), triées par id."""
    paths = [p for p in repo.glob("*/card.yaml") if not p.parent.name.startswith("_")]
    return sorted((load_card(p) for p in paths), key=lambda c: str(c["id"]))


if __name__ == "__main__":
    cards = all_cards()
    out = REPO / "docs" / "cartes.json"
    out.write_text(json.dumps(cards, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"{len(cards)} carte(s) conforme(s) → {out.relative_to(REPO)}")
    sys.exit(0)
