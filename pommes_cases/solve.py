"""Résoudre un modèle pommes_craft avec un crochet avant le solve.

``EnergyModel.run()`` construit et résout en un seul appel : on ne peut rien ajouter au programme linéaire
entre les deux. :func:`solve_with_extra_constraints` refait les mêmes étapes que ``run()`` (méthode
monolithique de pommes_craft 0.6.0 : ``build_pommes_parameters``, ``build_model``) et appelle
``add_fn(lp, params)`` sur le modèle linopy construit, avant la résolution : variables, contraintes ou termes
d'objectif en plus (paliers de prix, corrélation horaire, quota…). Les résultats sont ensuite rangés dans le
modèle comme après ``run()``.

Depuis pommes 0.10, les productions nettes (``operation_*_net_generation``) et les émissions ne sont plus des
variables du programme linéaire mais des expressions écrites dans l'équilibre : ``lp.variables`` ne les a plus,
un crochet ne peut pas s'y accrocher. ``lp.solution`` (un ``PommesModel``) recalcule leurs valeurs après la
résolution, sous les mêmes noms (``pommes.model.derived.derive_solution``) : les lectures de résultats ne
changent pas. Les avertissements de sémantique de linopy 0.10 sont tus à l'import
de ``pommes_cases`` (voir son ``__init__``).

    from pommes_cases.solve import solve_with_extra_constraints
    lp = solve_with_extra_constraints(model, lambda lp, p: lp.add_constraints(..., name="ma_contrainte"))

À proposer à pommes_craft (un argument ``before_solve=`` de ``run()``, absent de la 0.6.0) ; en attendant, cette fonction.
"""

from __future__ import annotations

import time
from typing import Callable

import linopy
import xarray as xr
from pommes import solve_model
from pommes.model.build_model import build_model


class SolveError(RuntimeError):
    """Le solveur n'a pas trouvé d'optimum (infaisable, non borné, limite atteinte)."""


def build_lp(model) -> tuple[linopy.Model, xr.Dataset]:
    """Le programme linéaire de pommes pour ``model``, sans le résoudre : ``(lp, params)``."""
    params = model.build_pommes_parameters()
    return build_model(params), params


def solve_with_extra_constraints(
    model,
    add_fn: Callable[[linopy.Model, xr.Dataset], None] | None = None,
    *,
    quiet: bool = True,
    **solver_options,
) -> linopy.Model:
    """Construit le modèle pommes de ``model``, appelle ``add_fn(lp, params)``, résout, range les résultats.

    ``model.solver_name`` choisit le solveur (HiGHS par défaut) ; ``solver_options`` s'ajoutent à
    ``model.solver_options``. Avec ``quiet`` (défaut), la résolution passe par ``pommes.solve_model``, comme
    ``run()`` : le journal du solveur va dans un fichier (``pommes.configure_logging(solver_logs=...)`` le garde),
    sans bannière ; ``quiet=False`` l'affiche. Lève :class:`SolveError` si l'optimum n'est pas atteint. Renvoie le modèle
    linopy résolu (aussi rangé dans ``model.linopy_model``) ; les temps de construction et de résolution, en
    secondes, sont dans ``model.solve_times``.
    """
    t0 = time.perf_counter()
    lp, params = build_lp(model)
    if add_fn is not None:
        add_fn(lp, params)
    t1 = time.perf_counter()
    options = {**model.solver_options, **solver_options}
    io_api = "direct" if model.solver_name in ("highs", "gurobi") else None  # sans fichier .lp intermédiaire
    if quiet:
        status, condition = solve_model(lp, model.solver_name, io_api=io_api, **options)
    else:
        status, condition = lp.solve(solver_name=model.solver_name, io_api=io_api, progress=False, **options)
    t2 = time.perf_counter()
    if condition != "optimal":
        raise SolveError(f"{model.name} : résolution {status} / {condition}")
    model._store_solution(lp.solution, getattr(lp, "dual", None))
    model.linopy_model = lp
    model.solve_times = {"construction_s": t1 - t0, "resolution_s": t2 - t1}
    return lp
