"""Variante d'été du cas C — les ancrages historiques (ERA5) de ``hypotheses.yaml``, recalculés.

Demande les zips bruts du PECD v4.2 (``Code/Data/Meteo/PECD_v42/input/ERA5``, hors du dépôt) : inutile pour faire
tourner le cas, les valeurs sont écrites dans ``hypotheses.yaml`` (``era5_jja_ref``, ``era5_jja_2003``, contrôles de
``t0``).

    python C_thermosensibilite/ete/ancrages.py [--pecd ~/Documents/Code/Data/Meteo/PECD_v42/input]
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import numpy as np

import model as M

sys.path.insert(0, str(M.REPO / "data"))
from construire_meteo import t_pop  # noqa: E402


def era5(pecd: Path, an: int) -> np.ndarray:
    return t_pop(pecd, "ERA5", an)["FR00"].to_numpy(float)[:M.N]


def main(pecd: Path) -> None:
    ref = np.mean([M.indice_ete(era5(pecd, a)) for a in range(1991, 2020)])
    print(f"ERA5, juin-août 1991-2019 : {ref:.2f} °C (hypotheses.yaml : {M.V('era5_jja_ref')})")
    for an in (2003, 2018, 2019):
        t = era5(pecd, an)
        twh, gw = M.perte_nucleaire(t)
        print(f"ERA5 {an} : juin-août {M.indice_ete(t):.2f} °C ({M.indice_ete(t) - ref:+.2f}), "
              f"nucléaire perdu {twh:.1f} TWh, {gw:.1f} GW au plus")
    for ws in ("WS037", "WS043", "WS045", M.CONSTRUIT):
        twh, gw = M.perte_nucleaire(M.temperature(ws))
        print(f"{ws} : nucléaire perdu {twh:.1f} TWh, {gw:.1f} GW au plus")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--pecd", type=Path, default=Path.home() / "Documents/Code/Data/Meteo/PECD_v42/input")
    main(ap.parse_args().pecd)
