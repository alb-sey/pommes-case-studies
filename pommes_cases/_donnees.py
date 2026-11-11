"""Lecture des fichiers gelés de ``data/`` avec contrôle d'intégrité, commune aux prix et aux profils météo.

Chaque dossier de données a un ``datapackage.json`` dont chaque ressource donne ``name``, ``type``, ``path`` et
``sha256``. Un fichier dont l'empreinte diffère est refusé.
"""

from __future__ import annotations

import functools
import hashlib
import json
from dataclasses import dataclass
from pathlib import Path

import pandas as pd


class IntegrityError(RuntimeError):
    """Le fichier ne correspond pas à l'empreinte SHA-256 de son datapackage."""


@dataclass(frozen=True)
class Resource:
    """Une ressource du datapackage : son fichier et les métadonnées de son entrée."""

    name: str
    path: Path
    sha256: str
    meta: dict

    def default_meteo(self, annee: int) -> str | None:
        """Année météo par défaut : une seule pour la ressource, ou une par année cible."""
        d = self.meta.get("meteo_defaut")
        return d.get(str(annee)) if isinstance(d, dict) else d


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def resources(folders, type_: str, cls=Resource) -> dict:
    """Les ressources de type ``type_`` des ``datapackage.json`` présents dans ``folders``, par nom."""
    out = {}
    for folder in folders:
        pkg = Path(folder) / "datapackage.json"
        if not pkg.exists():
            continue
        for res in json.loads(pkg.read_text(encoding="utf-8"))["resources"]:
            if res.get("type") == type_:
                out[res["name"]] = cls(res["name"], Path(folder) / res["path"], res["sha256"], res)
    return out


@functools.lru_cache(maxsize=8)
def _read_checked(path: Path, sha: str, mtime: float, size: int, error: type) -> pd.DataFrame:
    # mtime et size entrent dans la clé du cache : un fichier modifié après une première lecture est recontrôlé.
    found = sha256(path)
    if found != sha:
        raise error(
            f"{path.name} : SHA-256 {found[:12]}… différente de celle de datapackage.json ({sha[:12]}…). "
            "Le fichier a été modifié ou n'est pas celui publié : le restaurer (git checkout) ou le refaire."
        )
    return pd.read_parquet(path)


def read_checked(res: Resource, error: type = IntegrityError) -> pd.DataFrame:
    """Le Parquet de ``res`` en DataFrame pandas, après contrôle de son empreinte (``error`` sinon)."""
    if not res.path.exists():
        raise FileNotFoundError(f"{res.path} est inscrit dans datapackage.json mais absent")
    st = res.path.stat()
    return _read_checked(res.path, res.sha256, st.st_mtime, st.st_size, error)
