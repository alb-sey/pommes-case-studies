"""Lire et contrôler le ``hypotheses.yaml`` d'un cas : valeur, unité, source, statut de chaque hypothèse.

Format (voir ``_gabarit/hypotheses.yaml``) : un bloc ``perimetre`` (texte libre), puis des blocs thématiques,
chacun une liste d'hypothèses. Une hypothèse a une clé ``id`` (pour la lire depuis le code), ``nom``,
``valeur``, ``unite``, ``source`` et ``statut`` ; ``formule`` et ``remarque`` sont facultatives.

    from pommes_cases.hypotheses import load_hypotheses
    H = load_hypotheses("A_batteries/hypotheses.yaml")
    H.value("cout_puissance")          # la valeur, telle qu'écrite dans le fichier
    H.table()                          # liste de dicts pour la page et le notebook
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import yaml

# Statuts admis (VISION § 3), du plus sûr au moins sûr. « repris » : valeur reprise d'une source secondaire
# ou d'un autre modèle, sans relecture de la source primaire ; « choix du cas » : paramètre du cas, pas un fait.
STATUTS = ("vérifié", "calculé", "lu sur figure", "repris", "choix du cas", "mémoire")
CHAMPS = ("id", "nom", "valeur", "unite", "source", "statut")


@dataclass
class Hypotheses:
    path: Path
    perimetre: dict
    blocs: dict[str, list[dict]]

    def __iter__(self):
        for bloc, items in self.blocs.items():
            for h in items:
                yield bloc, h

    def get(self, id_: str) -> dict:
        for _, h in self:
            if h["id"] == id_:
                return h
        raise KeyError(f"{self.path.name} : pas d'hypothèse {id_!r}")

    def value(self, id_: str):
        return self.get(id_)["valeur"]

    def table(self, champs=("nom", "valeur", "unite", "source", "statut")) -> list[dict]:
        return [{"bloc": b, **{k: "" if h.get(k) is None else str(h.get(k)) for k in champs}} for b, h in self]


def load_hypotheses(path: str | Path) -> Hypotheses:
    """Lit ``hypotheses.yaml`` et vérifie que chaque hypothèse a ses six champs et un statut admis."""
    path = Path(path)
    raw = yaml.safe_load(path.read_text(encoding="utf-8"))
    perimetre = raw.pop("perimetre", {})
    erreurs, vus = [], set()
    for bloc, items in raw.items():
        if not isinstance(items, list):
            erreurs.append(f"bloc {bloc!r} : une liste d'hypothèses est attendue")
            continue
        for h in items:
            manque = [c for c in CHAMPS if c not in h or h[c] in (None, "")]
            if manque:
                erreurs.append(f"{bloc}/{h.get('id', h.get('nom', '?'))} : champ(s) manquant(s) {manque}")
            if h.get("statut") not in STATUTS:
                erreurs.append(f"{bloc}/{h.get('id')} : statut {h.get('statut')!r} hors de {STATUTS}")
            if h.get("id") in vus:
                erreurs.append(f"{bloc}/{h.get('id')} : identifiant en double")
            vus.add(h.get("id"))
    if erreurs:
        raise ValueError(f"{path} :\n  " + "\n  ".join(erreurs))
    return Hypotheses(path, perimetre, raw)
