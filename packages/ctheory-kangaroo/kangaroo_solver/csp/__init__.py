"""C-Theory hunt as a constraint satisfaction problem (CSP).

Provides a declarative constraint graph, backtracking solver with prune metrics,
and backtests over variable orderings — so D₁ bands and γ₃ filters can be
injected without rewriting hunt phases.
"""

from .backtest import backtest_variable_orderings, ordering_catalog
from .graph import CTheoryCSPGraph, build_ctheory_csp_graph
from .solver import (
    CSPConfig,
    CSPSolver,
    SlotAssignment,
    SolveStats,
    build_hunt_jobs_csp,
)

__all__ = [
    "CSPConfig",
    "CTheoryCSPGraph",
    "CSPSolver",
    "SlotAssignment",
    "SolveStats",
    "backtest_variable_orderings",
    "build_ctheory_csp_graph",
    "build_hunt_jobs_csp",
    "ordering_catalog",
]
