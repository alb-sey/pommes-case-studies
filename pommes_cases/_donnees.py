"""Lecture des fichiers gelés de ``data/`` avec contrôle d'intégrité, commune aux prix et aux profils météo.

Chaque dossier de données a un ``datapackage.json`` dont chaque ressource donne ``name``, ``type``, ``path`` et
``sha256``. Un fichier dont l'empreinte diffère est refusé. Une ressource hébergée hors du dépôt donne aussi
``telechargement`` (URL) : le fichier absent est téléchargé au premier appel, puis contrôlé comme les autres.
"""

from __future__ import annotations

import functools
import hashlib
import json
import ssl
import urllib.request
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


def _contexte_ssl() -> ssl.SSLContext:
    # Le Python de python.org sur macOS n'a pas de certificats tant qu'on n'a pas lancé « Install Certificates » :
    # on prend ceux de certifi (installé avec requests) quand il est là.
    try:
        import certifi
    except ImportError:
        return ssl.create_default_context()
    return ssl.create_default_context(cafile=certifi.where())


def telecharger(res: Resource) -> None:
    """Télécharge le fichier de ``res`` depuis son URL ``telechargement`` (écrit en entier ou pas du tout)."""
    url = res.meta["telechargement"]
    print(f"{res.name} : téléchargement de {res.path.name} ({url.split('?')[0]}…)", flush=True)
    tmp = res.path.with_name(res.path.name + ".part")
    try:
        with urllib.request.urlopen(url, timeout=120, context=_contexte_ssl()) as r, open(tmp, "wb") as f:
            while block := r.read(1 << 20):
                f.write(block)
        tmp.replace(res.path)
    finally:
        tmp.unlink(missing_ok=True)


def read_checked(res: Resource, error: type = IntegrityError) -> pd.DataFrame:
    """Le Parquet de ``res`` en DataFrame pandas, après contrôle de son empreinte (``error`` sinon)."""
    if not res.path.exists() and res.meta.get("telechargement"):
        telecharger(res)
    if not res.path.exists():
        raise FileNotFoundError(f"{res.path} est inscrit dans datapackage.json mais absent")
    st = res.path.stat()
    return _read_checked(res.path, res.sha256, st.st_mtime, st.st_size, error)
