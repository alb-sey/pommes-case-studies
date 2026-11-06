"""Briques communes des cas : une zone face à un prix horaire exogène, et la profondeur de ce marché.

**Zone au prix exogène** (:func:`price_zone_model`). Un ``EnergyModel`` à une zone et une ressource
(l'électricité) où tout s'achète et se vend au prix horaire donné, par un ``NetImport``. Plusieurs séries de
prix peuvent tenir dans une seule résolution : chacune devient une « année d'exploitation » (``year_op``)
indépendante, avec les mêmes capacités. Le délestage et l'écrêtement sont posés explicitement à zéro :
sans composant ``LoadShedding``, pommes 0.9.0 ajoute un délestage **gratuit et illimité**, et un modèle qui
vend au prix du marché devient non borné.

**Profondeur du marché** (:func:`price_depth_hook`). Face à un prix exogène, une installation est preneuse
de prix : le 10ᵉ GW gagne autant que le premier. Pour voir l'effet du n-ième GW sans quitter le prix
exogène, le crochet remplace ce marché infiniment profond par une offre résiduelle linéaire : quand la flotte
injecte ``x`` MW à l'heure t, le prix devient ``p_t − s·x`` (et ``p_t + s·|x|`` quand elle soutire). La
courbe est découpée en paliers de largeur ``w`` : le palier ``j`` se vend ``p_t − s·w·(j + ½)`` et s'achète
``p_t + s·w·(j + ½)``. Le programme reste linéaire ; il maximise le surplus, ce qui revient à faire
fonctionner la flotte comme beaucoup de petits propriétaires concurrents, chacun payé au prix d'équilibre.
``NetImport`` étant unique par zone et par ressource, les paliers sont des variables ajoutées avant le solve,
liées aux imports et exports de pommes : aucune contrainte de pommes n'est modifiée.
"""

from __future__ import annotations

import tempfile
from pathlib import Path
from typing import Callable

import numpy as np
import polars as pl
import xarray as xr
from pommes_craft import Area, Demand, EconomicHypothesis, LoadShedding, NetImport, Spillage, TimeStepManager
from pommes_craft.core.model import EnergyModel

N_HOURS = 8760
ZONE = "zone"
RESOURCE = "electricity"


def price_frame(prices: dict[int, np.ndarray]) -> pl.DataFrame:
    """``{year_op: prix horaire}`` → DataFrame ``hour, year_op, import_price, export_price`` pour NetImport."""
    frames = []
    for y, p in prices.items():
        p = np.asarray(p, dtype=float)
        if p.shape != (N_HOURS,) or not np.isfinite(p).all():
            raise ValueError(f"year_op {y} : {p.shape[0]} prix (ou des valeurs non finies) au lieu de {N_HOURS}")
        frames.append(pl.DataFrame({"hour": np.arange(N_HOURS), "year_op": np.full(N_HOURS, y), "import_price": p,
                                    "export_price": p}))
    return pl.concat(frames).with_columns(pl.col("hour", "year_op").cast(pl.Int64))


def price_zone_model(
    name: str,
    prices: dict[int, np.ndarray],
    *,
    year_inv: int | None = None,
    year_dec: int | None = None,
    folder: Path | None = None,
    discount_rate: float = 0.0,
) -> tuple[EnergyModel, Area]:
    """Modèle à une zone au prix exogène ; ajouter ensuite ses composants dans ``with model.context():``.

    ``prices`` : ``{year_op: 8 760 prix en €/MWh}``. Pour une seule série, ``year_op`` est l'année cible ;
    pour en empiler plusieurs, des étiquettes entières consécutives (1, 2, 3…). Les investissements se font en
    ``year_inv`` (par défaut la plus petite ``year_op``) et sortent en ``year_dec`` (par défaut ``year_inv + 1000``) :
    pommes n'ouvre la capacité que si ``year_dec − year_inv`` égale la durée de vie du composant, la donner en
    conséquence (``life_span=1000`` pour une capacité imposée, sans coût). Le taux d'actualisation
    est nul par défaut : les coûts d'exploitation et les annuités entrent tels quels dans l'objectif.
    """
    year_ops = sorted(prices)
    year_inv = year_ops[0] if year_inv is None else year_inv
    year_dec = year_inv + 1000 if year_dec is None else year_dec
    folder = Path(tempfile.mkdtemp(prefix=f"pommes_{name}_")) if folder is None else folder
    model = EnergyModel(name=name, folder=folder, hours=list(range(N_HOURS)), year_ops=year_ops, year_invs=[year_inv],
                        year_decs=[year_dec], modes=[], resources=[RESOURCE])
    with model.context():
        EconomicHypothesis("eco", discount_rate=discount_rate, year_ref=year_inv, planning_step=1)
        TimeStepManager("pas", time_step_duration=1.0, operation_year_duration=float(N_HOURS))
        area = Area(ZONE)
        area.add_component(Demand(name="demande", resource=RESOURCE, demand=0.0))
        area.add_component(LoadShedding(name="delestage", resource=RESOURCE, max_capacity=0.0))
        area.add_component(Spillage(name="ecretement", resource=RESOURCE, max_capacity=0.0))
        p = price_frame(prices)
        area.add_component(NetImport(name="marche", resource=RESOURCE,
                                     import_price=p.select("hour", "year_op", "import_price"),
                                     export_price=p.select("hour", "year_op", "export_price")))
    return model, area


def price_depth_hook(depth: float, block_mw: float, n_blocks: int) -> Callable:
    """Crochet de :func:`pommes_cases.solve.solve_with_extra_constraints` : un marché de profondeur finie.

    ``depth`` : pente de l'offre résiduelle, en €/MWh par MW (``s`` ; 1 €/MWh par GW = 0,001) ;
    ``block_mw`` : largeur d'un palier (MW) ; ``n_blocks`` : nombre de paliers, le dernier sans borne. Avec
    ``depth = 0`` le crochet ne fait rien (preneur de prix).
    """

    def hook(lp, params):
        if depth == 0:
            return
        imp = lp.variables["operation_net_import_import"].sel(area=ZONE, resource=RESOURCE)
        exp = lp.variables["operation_net_import_export"].sel(area=ZONE, resource=RESOURCE)
        j = np.arange(n_blocks)
        grid = xr.DataArray(np.zeros((n_blocks, N_HOURS, params.year_op.size)), dims=("palier", "hour", "year_op"),
                            coords={"palier": j, "hour": params.hour.values, "year_op": params.year_op.values})
        upper = grid + xr.DataArray(np.r_[np.full(n_blocks - 1, block_mw), np.inf], dims="palier", coords={"palier": j})
        sell = lp.add_variables(lower=grid, upper=upper, name="palier_vente")
        buy = lp.add_variables(lower=grid, upper=upper, name="palier_achat")
        lp.add_constraints(exp - sell.sum("palier") == 0, name="palier_vente_def")
        lp.add_constraints(imp - buy.sum("palier") == 0, name="palier_achat_def")
        premium = xr.DataArray(depth * block_mw * (j + 0.5), dims="palier", coords={"palier": j})
        lp.objective = lp.objective + (premium * (sell + buy)).sum()

    return hook
