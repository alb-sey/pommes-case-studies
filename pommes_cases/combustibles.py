"""Le gaz et le CO₂ qui vont avec une série de prix de l'électricité.

Un prix horaire de l'électricité sort d'un scénario qui a fixé le prix du gaz et du CO₂ : quand le gaz est à la
marge, les deux prix bougent ensemble. Un cas qui met une chaudière à gaz ou un reformeur face à l'électricité doit
donc prendre le gaz et le CO₂ **du même scénario**, pas une valeur à part. :func:`gaz_et_co2` les lit dans le
``hypotheses.yaml`` du cas (identifiants ci-dessous), pour que chaque valeur y garde sa source et son statut :

- ``gaz_tyndp2024_<annee>``, ``co2_tyndp2024_<annee>`` : TYNDP 2024, et fos-sur-mer qui en reprend les hypothèses ;
- ``gaz_fos_cher_<annee>`` : variantes « gaz cher » de fos-sur-mer (``v3_1``, ``v3_2``) ;
- ``gaz_tyndp2026_<annee>``, ``co2_tyndp2026_<annee>`` : TYNDP 2026 NT+, et le jeu POMMES construit sur ses
  hypothèses, sauf le gaz de ses contextes « gXX », qui vaut XX €/MWh ;
- ``facteur_co2_gaz`` : tCO₂ par MWh de gaz brûlé (PCI).
"""

from __future__ import annotations

import re


def gaz_et_co2(H, jeu: str, scenario: str, annee: int) -> tuple[float, float]:
    """Prix du gaz (€/MWh PCI) et du CO₂ (€/t) du scénario ``jeu``/``scenario``/``annee``, lus dans ``H``."""
    v = lambda k: float(H.value(k))  # noqa: E731
    if jeu in ("tyndp2024", "fos_sur_mer"):
        gaz, co2 = v(f"gaz_tyndp2024_{annee}"), v(f"co2_tyndp2024_{annee}")
        if jeu == "fos_sur_mer" and scenario.startswith("v3_"):
            gaz = v(f"gaz_fos_cher_{annee}")
        return gaz, co2
    if jeu in ("tyndp2026", "etage1_tyndp2026"):
        gaz, co2 = v(f"gaz_tyndp2026_{annee}"), v(f"co2_tyndp2026_{annee}")
        m = re.search(r"_g(\d+)-", scenario)
        return (float(m.group(1)) if m else gaz), co2
    raise KeyError(f"pas de gaz ni de CO₂ connus pour le jeu {jeu!r}")
