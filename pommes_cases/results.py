"""Le fichier ``results.json`` d'un cas : ce que la grille a calculé, avec la trace de chaque résolution.

La grille d'un cas (``grid.py``) tient en **30 résolutions au plus** (VISION § 3) : de quoi la relancer sur un
portable. :func:`write_results` refuse d'en écrire davantage et range, à côté des tables, le temps et la taille de
chaque résolution, le commit et la date. La page et le notebook relisent le fichier avec :func:`read_results`.
"""

from __future__ import annotations

import json
import math
import platform
from datetime import date
from pathlib import Path

from .page import git_commit

MAX_SOLVES = 30


def _clean(x):
    """NaN et infinis → None (JSON strict), récursivement."""
    if isinstance(x, float):
        return None if not math.isfinite(x) else round(x, 4)
    if isinstance(x, dict):
        return {k: _clean(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [_clean(v) for v in x]
    return x


def write_results(path: Path, tables: dict, solves: list[dict], max_solves: int = MAX_SOLVES, **meta) -> dict:
    """Écrit ``path`` : ``{"meta", "resolutions", "tables"}``. ``tables`` : ``{nom: liste de dicts}``.

    ``max_solves`` : le plafond de la grille, 30 par défaut ; un cas ne le lève que sur décision écrite dans la
    rubrique « Tranché » de son README (cas C, 23/11/2026 : 63)."""
    if len(solves) > max_solves:
        raise ValueError(f"{len(solves)} résolutions : la grille de ce cas en compte {max_solves} au plus")
    doc = {
        "meta": {"date": date.today().isoformat(), "commit": git_commit(path.parent), "machine": platform.platform(),
                 "n_resolutions": len(solves), "temps_total_s": round(sum(s.get("resolution_s", 0) + s.get(
                     "construction_s", 0) for s in solves), 1), **meta},
        "resolutions": solves,
        "tables": tables,
    }
    path.write_text(json.dumps(_clean(doc), ensure_ascii=False, indent=0, allow_nan=False), encoding="utf-8")
    return doc


def read_results(path: Path) -> dict:
    return json.loads(Path(path).read_text(encoding="utf-8"))
