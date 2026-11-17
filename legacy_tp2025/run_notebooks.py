"""Exécute les notebooks de tp-pommes (archive 2025) et relève temps et tailles de modèle.

Usage (depuis la racine du dépôt, venv activé) :

    python legacy_tp2025/run_notebooks.py                 # les 9 notebooks
    python legacy_tp2025/run_notebooks.py thermosensitive_load battery_storage...

Les données téléchargées par supplyforge et demandforge sont rangées dans
`legacy_tp2025/data/` (ignoré par git) : au second passage, rien n'est téléchargé.
Les notebooks exécutés vont dans `legacy_tp2025/executed/` (ignoré par git) et le
relevé dans `legacy_tp2025/executed/runs.json`.
"""

from __future__ import annotations

import json
import os
import re
import sys
import time
from pathlib import Path

import nbformat
from nbclient import NotebookClient
from nbclient.exceptions import CellExecutionError

HERE = Path(__file__).resolve().parent
NB_DIR = HERE / "notebooks"
OUT_DIR = HERE / "executed"
DATA_DIR = HERE / "data"

# Les deux paquets lisent ces variables à l'import ; le noyau hérite de l'environnement.
os.environ.setdefault("SUPPLYFORGE_DATA", str(DATA_DIR / "supplyforge"))
os.environ.setdefault("DEMANDFORGE_DATA", str(DATA_DIR / "demandforge"))
# Le Python de python.org sous macOS n'a pas de magasin de certificats : sans cela,
# les téléchargements de supplyforge et demandforge échouent (CERTIFICATE_VERIFY_FAILED).
try:
    import certifi

    os.environ.setdefault("SSL_CERT_FILE", certifi.where())
except ImportError:
    pass
# Pas de fenêtre ni de serveur pour plotly en exécution non interactive.
os.environ.setdefault("MPLBACKEND", "Agg")

# Lignes du journal HiGHS (relayé par linopy) qui donnent la taille et le temps.
RE_LP = re.compile(r"has (\d+) rows; (\d+) cols; (\d+) nonzeros")
RE_RUNTIME = re.compile(r"HiGHS run time\s*:\s*([\d.]+)")
RE_STATUS = re.compile(r"Model status\s*:\s*(.+)")

# Depuis pommes_craft 0.6.0, run() passe par pommes.solve_model, qui envoie le journal du solveur dans un fichier :
# une première cellule, ajoutée à l'exécution (le notebook source ne change pas), le remet sur la sortie du noyau.
CELLULE_RELEVE = """# Relevé de run_notebooks.py : journal HiGHS sur la sortie du noyau (pommes_craft >= 0.6 l'envoie dans un fichier)
import pommes_craft.core.model as _craft
from pommes.solver.monolith import solve_model as _solve_model
_craft.solve_model = lambda m, solver_name="highs", **kw: _solve_model(m, solver_name, **{"log_to_console": True, **kw})"""


def parse_highs_log(text: str) -> list[dict]:
    """Une entrée par résolution HiGHS : taille du LP, statut, temps."""
    solves = []
    for block in text.split("Running HiGHS")[1:]:
        size = RE_LP.search(block)
        rt = RE_RUNTIME.search(block)
        st = RE_STATUS.search(block)
        solves.append(
            {
                "rows": int(size.group(1)) if size else None,
                "cols": int(size.group(2)) if size else None,
                "nonzeros": int(size.group(3)) if size else None,
                "status": st.group(1).strip() if st else None,
                "highs_s": float(rt.group(1)) if rt else None,
            }
        )
    return solves


def run(name: str, timeout: int) -> dict:
    src = NB_DIR / f"{name}.ipynb"
    nb = nbformat.read(src, as_version=4)
    nb.cells.insert(0, nbformat.v4.new_code_cell(CELLULE_RELEVE))
    client = NotebookClient(
        nb,
        timeout=timeout,
        kernel_name="python3",
        allow_errors=False,
        resources={"metadata": {"path": str(NB_DIR)}},
    )
    OUT_DIR.mkdir(exist_ok=True)
    kernel_log = OUT_DIR / f"{name}.kernel.log"
    t0 = time.perf_counter()
    error = None
    try:
        # HiGHS écrit son journal sur la sortie du noyau, pas dans les cellules :
        # on la range à part pour en lire tailles et temps.
        with open(kernel_log, "w") as fh:
            client.execute(stdout=fh, stderr=fh)
    except CellExecutionError as exc:
        error = str(exc).strip().splitlines()[-1][:500]
    except Exception as exc:  # timeout, noyau mort
        error = f"{type(exc).__name__}: {exc}"[:500]
    wall = time.perf_counter() - t0

    nbformat.write(nb, OUT_DIR / f"{name}.ipynb")
    solves = parse_highs_log(kernel_log.read_text(errors="replace"))
    return {"notebook": name, "ok": error is None, "error": error, "wall_s": round(wall, 1), "solves": solves}


def main(argv: list[str]) -> None:
    names = argv or sorted(p.stem for p in NB_DIR.glob("*.ipynb"))
    timeout = int(os.environ.get("CELL_TIMEOUT", "3600"))
    log = OUT_DIR / "runs.json"
    OUT_DIR.mkdir(exist_ok=True)
    runs = json.loads(log.read_text()) if log.exists() else {}
    for name in names:
        print(f"→ {name}", flush=True)
        res = run(name, timeout)
        runs[name] = res
        log.write_text(json.dumps(runs, indent=1, ensure_ascii=False))
        print(f"  {'ok' if res['ok'] else 'ÉCHEC'} en {res['wall_s']} s ; "
              f"{len(res['solves'])} résolution(s) ; {res['error'] or ''}", flush=True)


if __name__ == "__main__":
    main(sys.argv[1:])
