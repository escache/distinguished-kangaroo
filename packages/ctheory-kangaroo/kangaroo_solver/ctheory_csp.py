"""
C-Theory hunt as an explicit constraint-satisfaction graph (analysis layer).

Wraps existing Tier I propagators (``phase2``, ``research``, ``d1_narrowing``) with
explicit variable domains, modular constraints, variable-order strategies, and
backtrack/prune statistics.  Does **not** replace the GPU export path — use this
to A/B orderings and measure pruning before changing ``wrapped_export``.

Variable tree (blind hunt):

    R₂ → (C₂, Δ₂) → R₁ → (C₁, D₁ leaf / kangaroo)

Pubkey constraint ``D₁·G = Q(R₁, C₁, P)`` is modeled as a leaf interval on D₁, not
as an enumerated domain.
"""

from __future__ import annotations

import math
from collections.abc import Callable, Iterator
from dataclasses import dataclass, field
from typing import Any, Literal

from .ctheory import (
    decompose_level3,
    decompose_remainder,
    int_cbrt,
    r1_puzzle_feasible,
    reconstruct_remainder,
    s3_deterministic,
    s4_deterministic,
    s5_deterministic,
)
from .ctheory_stack.hunt_slot import HuntSlot
from .d1_narrowing import D1NarrowPreset, narrowed_d1_interval
from .phase2 import feasible_delta2_interval, feasible_r1_interval
from .puzzle_db import get_puzzle
from .research import (
    DEFAULT_DELTA2_HINTS_MAX,
    build_research_jobs,
    c1_search_order,
    c2_search_order,
    enumerate_feasible_r2_lattice,
    research_r2_anchors,
    sequence_g3_bands,
    strategic_delta2_hints,
)

VarName = Literal["r2", "c2", "delta2", "c1", "d1"]
ReencodeTarget = Literal["delta2", "d1", "none"]
OrderStrategy = Literal["fixed", "mrv", "degree", "custom"]
Delta2Mode = Literal["hints", "hints_cap", "full"]

ALL_VARS: tuple[VarName, ...] = ("r2", "c2", "delta2", "c1", "d1")
REENCODED_VARS: tuple[str, ...] = ("c0", "r0", "eps")

# Hunt remainders that can be losslessly re-encoded: rem = R0³ + C0·R0² + ε.
REENCODE_TARGETS: dict[ReencodeTarget, tuple[str, str]] = {
    "delta2": ("Δ₂", "R₂"),
    "d1": ("D₁", "R₁"),
}

# Constraint degree: how many other variables each touches (for degree heuristic).
_VAR_DEGREE: dict[VarName, int] = {
    "r2": 3,
    "c2": 2,
    "delta2": 3,
    "c1": 2,
    "d1": 2,
}


@dataclass(frozen=True)
class ReencodedRemainder:
    """One step of remainder re-encoding: ``rem = R0³ + C0·R0² + ε``."""

    rem: int
    parent_anchor: int
    r0: int
    c0: int
    eps: int

    @property
    def orig_range(self) -> int:
        return max(1, self.parent_anchor * self.parent_anchor)

    @property
    def sub_product(self) -> int:
        """Blind sub-search size: 3 × (R0+1) × R0² (C0 choices × R0 digit × ε band)."""
        if self.r0 <= 0:
            return max(1, self.rem + 1)
        return 3 * (self.r0 + 1) * (self.r0 * self.r0)

    @property
    def entropy_grows(self) -> bool:
        return self.sub_product > self.orig_range

    def as_dict(self) -> dict[str, int | bool | float]:
        orig = self.orig_range
        prod = self.sub_product
        return {
            "rem": self.rem,
            "parent_anchor": self.parent_anchor,
            "r0": self.r0,
            "c0": self.c0,
            "eps": self.eps,
            "orig_range_bits": round(math.log2(orig), 2),
            "sub_product_bits": round(math.log2(prod), 2),
            "entropy_grows": self.entropy_grows,
            "fill_ratio": round(self.rem / orig, 6) if orig else 0.0,
        }


def reencode_remainder(rem: int, parent_anchor: int) -> ReencodedRemainder:
    """Lossless re-encoding of a remainder digit under its parent anchor."""
    r0, c0, eps = decompose_remainder(rem)
    assert reconstruct_remainder(r0, c0, eps) == rem
    return ReencodedRemainder(
        rem=rem,
        parent_anchor=parent_anchor,
        r0=r0,
        c0=c0,
        eps=eps,
    )


def blind_reencode_fanout(parent_anchor: int) -> dict[str, float | int]:
    """
    Worst-case blind fanout if a remainder in ``[0, parent_anchor²)`` is searched
    via (C0, R0, ε) sub-digits instead of direct enumeration.

    The product is always ≥ ``parent_anchor²`` (strictly larger once R0 > 0).
    """
    limit = max(1, parent_anchor * parent_anchor)
    r0_max = int_cbrt(limit - 1) if limit > 1 else 0
    # Sum_{r0=0}^{r0_max} 3 * (r0+1) * r0²  — upper envelope of per-value products.
    product = sum(3 * (r0 + 1) * (r0 * r0) for r0 in range(r0_max + 1))
    product = max(product, limit)
    return {
        "parent_anchor": parent_anchor,
        "orig_range": limit,
        "orig_range_bits": round(math.log2(limit), 2),
        "blind_sub_product": product,
        "blind_sub_product_bits": round(math.log2(product), 2),
        "overhead_bits": round(math.log2(product / limit), 2) if limit else 0.0,
        "entropy_grows": product > limit,
    }


def iter_reencoded_coordinates(
    parent_anchor: int,
    *,
    rem_lo: int = 0,
    rem_hi: int | None = None,
) -> Iterator[tuple[int, int, int, int]]:
    """
    Yield ``(c0, r0, eps, rem)`` for every remainder in ``[rem_lo, rem_hi]``.

    Demonstrates the re-encoded search lattice; count ≥ interval width.
    """
    if rem_hi is None:
        rem_hi = max(0, parent_anchor * parent_anchor - 1)
    rem_hi = min(rem_hi, max(0, parent_anchor * parent_anchor - 1))
    r0_cap = int_cbrt(rem_hi) if rem_hi > 0 else 0
    for r0 in range(r0_cap + 1):
        r0_sq = r0 * r0
        for c0 in range(3):
            eps_hi = min(r0_sq - 1, rem_hi - r0**3 - c0 * r0_sq) if r0_sq else rem_hi
            if eps_hi < 0:
                continue
            for eps in range(max(0, rem_lo - r0**3 - c0 * r0_sq), eps_hi + 1):
                rem = reconstruct_remainder(r0, c0, eps)
                if rem_lo <= rem <= rem_hi:
                    yield c0, r0, eps, rem


@dataclass(frozen=True)
class CSPNode:
    """Graph node: variable, derived level value, or problem constant."""

    id: str
    kind: Literal["variable", "derived", "constant", "constraint"]
    status: Literal["unknown", "assigned", "known", "derived"]
    role: str = ""
    meta: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class CSPEdge:
    """Directed constraint edge between graph nodes."""

    source: str
    target: str
    edge_type: str
    equation: str = ""


@dataclass
class CSPAssignment:
    """Partial or complete hunt coordinate assignment."""

    r2: int | None = None
    c2: int | None = None
    delta2: int | None = None
    r1: int | None = None
    c1: int | None = None
    d1_lo: int | None = None
    d1_hi: int | None = None
    r2_label: str = ""

    def as_slot_key(self) -> tuple[int, int, int, int] | None:
        if self.r2 is None or self.c2 is None or self.delta2 is None or self.c1 is None:
            return None
        return (self.r2, self.c2, self.delta2, self.c1)


@dataclass
class CSPStats:
    """Search telemetry for comparing orderings."""

    strategy: str
    slots_yielded: int = 0
    nodes_visited: int = 0
    backtracks: int = 0
    pruned_r2: int = 0
    pruned_delta2: int = 0
    pruned_c1: int = 0
    max_depth: int = 0

    def as_dict(self) -> dict[str, int | str]:
        return {
            "strategy": self.strategy,
            "slots_yielded": self.slots_yielded,
            "nodes_visited": self.nodes_visited,
            "backtracks": self.backtracks,
            "pruned_r2": self.pruned_r2,
            "pruned_delta2": self.pruned_delta2,
            "pruned_c1": self.pruned_c1,
            "max_depth": self.max_depth,
        }


ConstraintFn = Callable[["CTheoryCSP", CSPAssignment], bool]


@dataclass
class CTheoryCSP:
    """
    Thin CSP wrapper over C-Theory hunt propagators.

    Domains are refreshed on ``propagate()`` and after each partial assignment.
    """

    n: int
    k_lo: int
    k_hi: int
    pubkey: str
    r2_pct: float = 0.01
    d1_preset: D1NarrowPreset = "full"
    delta2_mode: Delta2Mode = "hints_cap"
    max_delta2_hints: int = DEFAULT_DELTA2_HINTS_MAX
    order_strategy: OrderStrategy = "fixed"
    custom_order: tuple[VarName, ...] | None = None
    reencode_target: ReencodeTarget = "none"
    constraints: list[ConstraintFn] = field(default_factory=list)
    stats: CSPStats = field(default_factory=lambda: CSPStats(strategy="fixed"))

    # Populated by ``initialize()``.
    r2_domain: list[tuple[int, int, str]] = field(default_factory=list)  # (prio, r2, label)
    c2_domain: tuple[int, ...] = ()
    c1_domain: tuple[int, ...] = ()
    delta2_bounds: dict[tuple[int, int], tuple[int, int]] = field(default_factory=dict)
    d1_bounds: dict[tuple[int, int], tuple[int, int]] = field(default_factory=dict)
    _failed: bool = False

    @classmethod
    def from_puzzle(
        cls,
        n: int,
        *,
        r2_pct: float = 0.01,
        d1_preset: D1NarrowPreset = "full",
        order_strategy: OrderStrategy = "fixed",
        **kwargs: Any,
    ) -> CTheoryCSP:
        p = get_puzzle(n)
        if not p or not p.public_key:
            raise ValueError(f"puzzle {n} missing or has no pubkey")
        csp = cls(
            n=n,
            k_lo=p.range_min,
            k_hi=p.range_max,
            pubkey=p.public_key,
            r2_pct=r2_pct,
            d1_preset=d1_preset,
            order_strategy=order_strategy,
            stats=CSPStats(strategy=order_strategy),
            **kwargs,
        )
        csp.initialize()
        return csp

    def add_constraint(self, name: str, fn: ConstraintFn) -> None:
        """Register a modular constraint (returns False to prune branch)."""
        fn.__csp_name__ = name  # type: ignore[attr-defined]
        self.constraints.append(fn)

    def initialize(self) -> None:
        """Seed domains from existing research / phase2 propagators."""
        self.c2_domain = c2_search_order(self.n)
        self.c1_domain = c1_search_order(self.n)
        anchors = research_r2_anchors(self.n, self.r2_pct)
        if not anchors:
            jobs = build_research_jobs(self.n, self.r2_pct)
            self.r2_domain = [(prio, r2, label) for prio, r2, c2, label in jobs]
        else:
            seen: set[int] = set()
            out: list[tuple[int, int, str]] = []
            for prio, r2, label in anchors:
                if r2 not in seen:
                    seen.add(r2)
                    out.append((prio, r2, label))
            self.r2_domain = out
        self._apply_builtin_constraints()
        self.propagate()

    def _apply_builtin_constraints(self) -> None:
        """Always-on Tier I constraints."""
        if not any(getattr(c, "__csp_name__", "") == "puzzle_range" for c in self.constraints):
            self.add_constraint("puzzle_range", _constraint_puzzle_range)
        if self.d1_preset != "full" and not any(
            getattr(c, "__csp_name__", "") == "d1_ratio" for c in self.constraints
        ):
            self.add_constraint("d1_ratio", _constraint_d1_ratio)

    def propagate(self, assignment: CSPAssignment | None = None) -> bool:
        """
        Recompute derived domains.  Returns False if any domain is empty.
        """
        self._failed = False
        asg = assignment or CSPAssignment()
        self.delta2_bounds.clear()
        self.d1_bounds.clear()

        r1_iv = feasible_r1_interval(self.k_lo, self.k_hi)
        if r1_iv is None:
            self._failed = True
            return False

        active_r2 = [r2 for _, r2, _ in self.r2_domain]
        if asg.r2 is not None:
            active_r2 = [asg.r2]

        for r2 in active_r2:
            for c2 in self.c2_domain if asg.c2 is None else (asg.c2,):
                bounds = feasible_delta2_interval(r2, c2, self.k_lo, self.k_hi)
                if bounds is None:
                    continue
                self.delta2_bounds[(r2, c2)] = bounds

        if asg.r2 is not None and asg.c2 is not None:
            if (asg.r2, asg.c2) not in self.delta2_bounds:
                self._failed = True
                return False

        if asg.r1 is not None:
            for c1 in self.c1_domain if asg.c1 is None else (asg.c1,):
                iv = narrowed_d1_interval(
                    asg.r1, c1, self.k_lo, self.k_hi, self.d1_preset,
                )
                if iv.width > 0:
                    self.d1_bounds[(asg.r1, c1)] = (iv.d1_lo, iv.d1_hi)

        for constraint in self.constraints:
            if not constraint(self, asg):
                self._failed = True
                return False
        return not self._failed

    def propagate_r2(self, r2: int) -> bool:
        """After assigning R₂: any (C₂) with feasible Δ₂?"""
        for c2 in self.c2_domain:
            if feasible_delta2_interval(r2, c2, self.k_lo, self.k_hi) is not None:
                return True
        return False

    def propagate_delta2(self, r2: int, c2: int, delta2: int) -> int | None:
        """Return R₁ if puzzle-feasible, else None (backtrack)."""
        r1 = r2**3 + c2 * r2**2 + delta2
        if not r1_puzzle_feasible(r1, self.k_lo, self.k_hi):
            return None
        for constraint in self.constraints:
            probe = CSPAssignment(r2=r2, c2=c2, delta2=delta2, r1=r1)
            if not constraint(self, probe):
                return None
        return r1

    def domain_size(self, var: VarName, assignment: CSPAssignment) -> int:
        """Estimate remaining domain size for MRV / degree tie-break."""
        if var == "r2":
            return 0 if assignment.r2 is not None else len(self.r2_domain)
        if var == "c2":
            return 0 if assignment.c2 is not None else len(self.c2_domain)
        if var == "delta2":
            if assignment.delta2 is not None:
                return 0
            if assignment.r2 is None or assignment.c2 is None:
                # Average over visible pairs when not yet assigned.
                sizes = [
                    hi - lo + 1
                    for (r2, c2), (lo, hi) in self.delta2_bounds.items()
                    if assignment.r2 in (None, r2) and assignment.c2 in (None, c2)
                ]
                return min(sizes) if sizes else 1 << 40
            key = (assignment.r2, assignment.c2)
            bounds = self.delta2_bounds.get(key)
            if bounds is None:
                return 0
            lo, hi = bounds
            if self.delta2_mode in ("hints", "hints_cap"):
                hints = strategic_delta2_hints(
                    assignment.r2, assignment.c2, self.k_lo, self.k_hi, self.n,
                )
                cap = self.max_delta2_hints if self.delta2_mode == "hints_cap" else len(hints)
                return min(hi - lo + 1, max(1, min(len(hints), cap)))
            return hi - lo + 1
        if var == "c1":
            return 0 if assignment.c1 is not None else len(self.c1_domain)
        if var == "d1":
            if assignment.r1 is None:
                return 1 << 50
            if assignment.c1 is not None:
                b = self.d1_bounds.get((assignment.r1, assignment.c1))
                return b[1] - b[0] + 1 if b else 0
            sizes = [
                hi - lo + 1
                for (r1, _c1), (lo, hi) in self.d1_bounds.items()
                if r1 == assignment.r1
            ]
            return min(sizes) if sizes else 1 << 45
        return 1

    def next_var(
        self,
        assignment: CSPAssignment,
        remaining: tuple[VarName, ...],
    ) -> VarName | None:
        """Pick next unassigned variable per ``order_strategy``."""
        open_vars = [v for v in remaining if self.domain_size(v, assignment) > 0]
        if not open_vars:
            return None

        if self.order_strategy == "custom" and self.custom_order:
            for v in self.custom_order:
                if v in open_vars:
                    return v
            return open_vars[0]

        if self.order_strategy == "fixed":
            for v in ALL_VARS:
                if v in open_vars:
                    return v
            return open_vars[0]

        if self.order_strategy == "mrv":
            return min(
                open_vars,
                key=lambda v: (
                    self.domain_size(v, assignment),
                    -_VAR_DEGREE[v],
                    ALL_VARS.index(v),
                ),
            )

        if self.order_strategy == "degree":
            return max(
                open_vars,
                key=lambda v: (
                    _VAR_DEGREE[v],
                    -self.domain_size(v, assignment),
                    -ALL_VARS.index(v),
                ),
            )

        return open_vars[0]

    def iter_delta2(self, r2: int, c2: int) -> Iterator[int]:
        bounds = self.delta2_bounds.get((r2, c2))
        if bounds is None:
            bounds = feasible_delta2_interval(r2, c2, self.k_lo, self.k_hi)
        if bounds is None:
            return
        lo, hi = bounds
        if self.delta2_mode == "full":
            yield from range(lo, hi + 1)
            return
        hints = strategic_delta2_hints(r2, c2, self.k_lo, self.k_hi, self.n)
        if self.delta2_mode == "hints_cap":
            hints = hints[: self.max_delta2_hints]
        seen: set[int] = set()
        for d2 in hints:
            if lo <= d2 <= hi and d2 not in seen:
                seen.add(d2)
                yield d2

    def reencode_assignment(
        self,
        assignment: CSPAssignment,
        *,
        d1: int | None = None,
    ) -> dict[str, ReencodedRemainder]:
        """Re-encode hunt remainders for the current partial assignment (oracle)."""
        out: dict[str, ReencodedRemainder] = {}
        if self.reencode_target == "delta2" and assignment.delta2 is not None and assignment.r2:
            out["delta2"] = reencode_remainder(assignment.delta2, assignment.r2)
        if self.reencode_target == "d1" and d1 is not None and assignment.r1 is not None:
            out["d1"] = reencode_remainder(d1, assignment.r1)
        return out

    def reencode_remainder_field(
        self,
        target: ReencodeTarget,
        rem: int,
        parent_anchor: int,
    ) -> ReencodedRemainder:
        """Single remainder re-encoding with fanout metadata."""
        if target == "none":
            raise ValueError("reencode_target is 'none'")
        return reencode_remainder(rem, parent_anchor)

    def yield_slot(self, assignment: CSPAssignment, *, priority: int = 0) -> HuntSlot | None:
        """Build a HuntSlot leaf from a complete (R₂,C₂,Δ₂,C₁) assignment."""
        if (
            assignment.r2 is None
            or assignment.c2 is None
            or assignment.delta2 is None
            or assignment.r1 is None
            or assignment.c1 is None
        ):
            return None
        iv = narrowed_d1_interval(
            assignment.r1, assignment.c1, self.k_lo, self.k_hi, self.d1_preset,
        )
        if iv.width <= 0:
            return None
        return HuntSlot(
            puzzle=self.n,
            pubkey=self.pubkey,
            r2=assignment.r2,
            c2=assignment.c2,
            delta2=assignment.delta2,
            r1=assignment.r1,
            c1=assignment.c1,
            d1_lo=iv.d1_lo,
            d1_hi=iv.d1_hi,
            d1_preset=self.d1_preset,
            priority=priority,
            r2_label=assignment.r2_label,
        )

    def search(
        self,
        *,
        max_slots: int | None = None,
        r2_order: list[int] | None = None,
    ) -> Iterator[HuntSlot]:
        """
        DFS with explicit backtrack points; each leaf is one GPU slot candidate.

        ``r2_order`` overrides anchor ordering (for A/B tests).
        """
        self.stats = CSPStats(strategy=self.order_strategy)
        remaining_init = ALL_VARS
        r2_items = sorted(self.r2_domain, key=lambda x: (x[0], x[1]))
        if r2_order is not None:
            label_map = {r2: label for _, r2, label in self.r2_domain}
            r2_items = [(i, r2, label_map.get(r2, "custom")) for i, r2 in enumerate(r2_order)]

        def dfs(assignment: CSPAssignment, remaining: tuple[VarName, ...], depth: int) -> Iterator[HuntSlot]:
            self.stats.max_depth = max(self.stats.max_depth, depth)
            if not self.propagate(assignment):
                self.stats.backtracks += 1
                return

            var = self.next_var(assignment, remaining)
            if var is None:
                slot = self.yield_slot(assignment)
                if slot is not None:
                    self.stats.slots_yielded += 1
                    yield slot
                return

            rest = tuple(v for v in remaining if v != var)

            if var == "r2":
                items = r2_items
                if assignment.r2 is not None:
                    items = [(0, assignment.r2, assignment.r2_label)]
                for prio, r2, label in items:
                    self.stats.nodes_visited += 1
                    if not self.propagate_r2(r2):
                        self.stats.pruned_r2 += 1
                        self.stats.backtracks += 1
                        continue
                    child = CSPAssignment(
                        r2=r2,
                        c2=assignment.c2,
                        delta2=assignment.delta2,
                        r1=assignment.r1,
                        c1=assignment.c1,
                        r2_label=label,
                    )
                    yield from dfs(child, rest, depth + 1)
                    if max_slots is not None and self.stats.slots_yielded >= max_slots:
                        return

            elif var == "c2":
                c2_vals = (assignment.c2,) if assignment.c2 is not None else self.c2_domain
                for c2 in c2_vals:
                    self.stats.nodes_visited += 1
                    if assignment.r2 is not None and (assignment.r2, c2) not in self.delta2_bounds:
                        self.stats.backtracks += 1
                        continue
                    child = CSPAssignment(
                        r2=assignment.r2,
                        c2=c2,
                        delta2=assignment.delta2,
                        r1=assignment.r1,
                        c1=assignment.c1,
                        r2_label=assignment.r2_label,
                    )
                    yield from dfs(child, rest, depth + 1)
                    if max_slots is not None and self.stats.slots_yielded >= max_slots:
                        return

            elif var == "delta2":
                if assignment.r2 is None or assignment.c2 is None:
                    self.stats.backtracks += 1
                    return
                any_delta = False
                for d2 in self.iter_delta2(assignment.r2, assignment.c2):
                    any_delta = True
                    self.stats.nodes_visited += 1
                    r1 = self.propagate_delta2(assignment.r2, assignment.c2, d2)
                    if r1 is None:
                        self.stats.pruned_delta2 += 1
                        self.stats.backtracks += 1
                        continue
                    child = CSPAssignment(
                        r2=assignment.r2,
                        c2=assignment.c2,
                        delta2=d2,
                        r1=r1,
                        c1=assignment.c1,
                        r2_label=assignment.r2_label,
                    )
                    yield from dfs(child, rest, depth + 1)
                    if max_slots is not None and self.stats.slots_yielded >= max_slots:
                        return
                if not any_delta:
                    self.stats.backtracks += 1

            elif var == "c1":
                c1_vals = (assignment.c1,) if assignment.c1 is not None else self.c1_domain
                for c1 in c1_vals:
                    self.stats.nodes_visited += 1
                    if assignment.r1 is not None:
                        iv = narrowed_d1_interval(
                            assignment.r1, c1, self.k_lo, self.k_hi, self.d1_preset,
                        )
                        if iv.width <= 0:
                            self.stats.pruned_c1 += 1
                            self.stats.backtracks += 1
                            continue
                    child = CSPAssignment(
                        r2=assignment.r2,
                        c2=assignment.c2,
                        delta2=assignment.delta2,
                        r1=assignment.r1,
                        c1=c1,
                        r2_label=assignment.r2_label,
                    )
                    yield from dfs(child, rest, depth + 1)
                    if max_slots is not None and self.stats.slots_yielded >= max_slots:
                        return

            elif var == "d1":
                slot = self.yield_slot(assignment)
                if slot is not None:
                    self.stats.slots_yielded += 1
                    yield slot

        yield from dfs(CSPAssignment(), remaining_init, 0)


# ---------------------------------------------------------------------------
# Modular constraints
# ---------------------------------------------------------------------------


def _constraint_puzzle_range(csp: CTheoryCSP, assignment: CSPAssignment) -> bool:
    """Clip R₂ domain to values with at least one feasible (C₂, Δ₂) pair."""
    if assignment.r2 is not None:
        return csp.propagate_r2(assignment.r2)
    kept: list[tuple[int, int, str]] = []
    for prio, r2, label in csp.r2_domain:
        if csp.propagate_r2(r2):
            kept.append((prio, r2, label))
    if not kept and csp.r2_domain:
        return False
    csp.r2_domain = kept
    return True


def _constraint_d1_ratio(csp: CTheoryCSP, assignment: CSPAssignment) -> bool:
    """Ensure D₁ interval is non-empty under ``d1_preset`` (already in propagate)."""
    if assignment.r1 is None:
        return True
    for c1 in csp.c1_domain if assignment.c1 is None else (assignment.c1,):
        iv = narrowed_d1_interval(
            assignment.r1, c1, csp.k_lo, csp.k_hi, csp.d1_preset,
        )
        if iv.width <= 0:
            return False
    return True


def constraint_g3_band(
    allowed: tuple[int, ...] | None = None,
) -> ConstraintFn:
    """Filter R₂ by γ₃ band membership (Tier II prior as graph edge)."""

    def _apply(csp: CTheoryCSP, assignment: CSPAssignment) -> bool:
        bands = allowed if allowed is not None else sequence_g3_bands(csp.n)
        if assignment.r2 is not None:
            _s3, g3, _d3 = decompose_level3(assignment.r2)
            return g3 in bands
        kept: list[tuple[int, int, str]] = []
        for item in csp.r2_domain:
            _prio, r2, label = item
            _s3, g3, _d3 = decompose_level3(r2)
            if g3 in bands:
                kept.append(item)
        if not kept and csp.r2_domain:
            return False
        csp.r2_domain = kept
        return True

    _apply.__csp_name__ = "g3_band"  # type: ignore[attr-defined]
    return _apply


def constraint_d1_ratio(
    preset: D1NarrowPreset = "high_n_minmax",
) -> ConstraintFn:
    """Attach a D₁ ratio-band preset as a named graph constraint."""

    def _apply(csp: CTheoryCSP, assignment: CSPAssignment) -> bool:
        old = csp.d1_preset
        csp.d1_preset = preset
        ok = _constraint_d1_ratio(csp, assignment)
        csp.d1_preset = old
        return ok

    _apply.__csp_name__ = f"d1_ratio:{preset}"  # type: ignore[attr-defined]
    return _apply


# ---------------------------------------------------------------------------
# Graph export + backtest helpers
# ---------------------------------------------------------------------------


def build_constraint_graph(
    n: int,
    *,
    pubkey: str | None = None,
    r2_pct: float = 0.01,
    constraints: list[str] | None = None,
    include_reencoding: bool = False,
) -> dict[str, Any]:
    """
  Emit nodes/edges for the C-Theory hunt CSP (visualization / documentation).

  Compatible shape with ``puzzle_research.build_constraint_graph``.
    """
    p = get_puzzle(n)
    if p is None:
        raise ValueError(f"unknown puzzle {n}")
    pub = pubkey or p.public_key or ""
    k_lo, k_hi = p.range_min, p.range_max
    s3, s4, s5 = s3_deterministic(n), s4_deterministic(n), s5_deterministic(n)
    lattice_n = len(enumerate_feasible_r2_lattice(n))

    nodes: list[dict[str, Any]] = [
        {"id": "N", "kind": "constant", "status": "known", "value": n},
        {"id": "k_lo", "kind": "constant", "status": "known", "value": hex(k_lo)},
        {"id": "k_hi", "kind": "constant", "status": "known", "value": hex(k_hi)},
        {"id": "P", "kind": "point", "status": "known" if pub else "unknown", "pub": pub},
        {"id": "S3", "kind": "anchor", "status": "known", "value": s3},
        {"id": "S4", "kind": "anchor", "status": "known", "value": s4},
        {"id": "S5", "kind": "anchor", "status": "known", "value": s5},
        {"id": "R2", "kind": "variable", "status": "unknown", "domain_est": lattice_n},
        {"id": "C2", "kind": "variable", "status": "unknown", "domain": list(c2_search_order(n))},
        {"id": "delta2", "kind": "variable", "status": "unknown", "role": "remainder L2"},
        {"id": "R1", "kind": "derived", "status": "derived", "eq": "R2^3 + C2*R2^2 + delta2"},
        {"id": "C1", "kind": "variable", "status": "unknown", "domain": list(c1_search_order(n))},
        {"id": "D1", "kind": "variable", "status": "unknown", "role": "Phase 3 kangaroo leaf"},
        {"id": "k", "kind": "derived", "status": "unknown", "eq": "R1^3 + C1*R1^2 + D1"},
        {"id": "Q", "kind": "derived", "status": "derived", "eq": "P - (R1^3+C1*R1^2)*G"},
    ]
    edges: list[dict[str, str]] = [
        {"from": "N", "to": "S3", "type": "anchor", "eq": "S3 = floor(2^((N-1)/27))"},
        {"from": "N", "to": "S4", "type": "anchor", "eq": "S4 = floor(2^((N-1)/81))"},
        {"from": "N", "to": "S5", "type": "anchor", "eq": "S5 = floor(2^((N-1)/243))"},
        {"from": "S3", "to": "R2", "type": "reconstruct", "eq": "R2 = S3^3 + g3*S3^2 + d3"},
        {"from": "R2", "to": "R1", "type": "reconstruct", "eq": "R1 = R2^3 + C2*R2^2 + delta2"},
        {"from": "R1", "to": "k", "type": "reconstruct", "eq": "k = R1^3 + C1*R1^2 + D1"},
        {"from": "k", "to": "k_lo", "type": "range", "eq": "k >= k_lo"},
        {"from": "k", "to": "k_hi", "type": "range", "eq": "k <= k_hi"},
        {"from": "D1", "to": "Q", "type": "ecdsa", "eq": "D1*G = Q"},
        {"from": "P", "to": "Q", "type": "ecdsa", "eq": "Q = P - base*G"},
        {"from": "R1", "to": "Q", "type": "ecdsa", "eq": "base = R1^3 + C1*R1^2"},
    ]
    if constraints:
        for name in constraints:
            nodes.append({
                "id": f"constraint:{name}",
                "kind": "constraint",
                "status": "known",
                "role": name,
            })

    reencoding: dict[str, Any] = {}
    if include_reencoding:
        for target, (sym, parent) in REENCODE_TARGETS.items():
            parent_node = "R2" if target == "delta2" else "R1"
            rem_node = "delta2" if target == "delta2" else "D1"
            for sub, role in (("c0", "sub-coeff"), ("r0", "sub-anchor"), ("eps", "sub-remainder")):
                sid = f"{target}_{sub}"
                nodes.append({
                    "id": sid,
                    "kind": "variable",
                    "status": "unknown",
                    "role": f"re-encoded {sym} {role}",
                })
                edges.append({
                    "from": sid,
                    "to": rem_node,
                    "type": "reencode",
                    "eq": f"{sym} = R0^3 + C0*R0^2 + eps",
                })
            edges.append({
                "from": rem_node,
                "to": parent_node,
                "type": "remainder",
                "eq": f"{sym} in [0, {parent}^2)",
            })
            # Illustrative fanout at tier midpoint (actual R2/R1 unknown blind).
            anchor_est = int((k_lo + k_hi) ** (1 / 9)) if target == "delta2" else int((k_lo + k_hi) ** (1 / 3))
            reencoding[target] = blind_reencode_fanout(max(1, anchor_est))

    result: dict[str, Any] = {
        "puzzle": n,
        "feasible_r2_lattice": lattice_n,
        "variable_order_default": list(ALL_VARS),
        "nodes": nodes,
        "edges": edges,
    }
    if include_reencoding:
        result["reencoding"] = reencoding
        result["reencoding_note"] = (
            "Sub-digit search products are bijective but never shrink parent range; "
            "see analyze_deeper_decomposition_limits.py."
        )
    return result


@dataclass
class OrderingBacktestRow:
    n: int
    strategy: str
    true_slot_hit: bool
    true_slot_rank: int | None
    slots_yielded: int
    backtracks: int
    pruned_r2: int
    pruned_delta2: int


def slot_reachable(
    csp: CTheoryCSP,
    *,
    r2: int,
    c2: int,
    delta2: int,
    c1: int,
) -> bool:
    """True if Tier I constraints admit the coordinate tuple (oracle check)."""
    if not any(r == r2 for _, r, _ in csp.r2_domain):
        return False
    if c2 not in csp.c2_domain or c1 not in csp.c1_domain:
        return False
    bounds = feasible_delta2_interval(r2, c2, csp.k_lo, csp.k_hi)
    if bounds is None:
        return False
    lo, hi = bounds
    if not (lo <= delta2 <= hi):
        return False
    r1 = csp.propagate_delta2(r2, c2, delta2)
    if r1 is None:
        return False
    asg = CSPAssignment(r2=r2, c2=c2, delta2=delta2, r1=r1, c1=c1)
    return csp.yield_slot(asg) is not None


def backtest_ordering_on_key(
    n: int,
    k: int,
    *,
    strategy: OrderStrategy = "fixed",
    r2_pct: float = 0.01,
    d1_preset: D1NarrowPreset = "full",
    max_delta2_hints: int = DEFAULT_DELTA2_HINTS_MAX,
    delta2_mode: Delta2Mode = "hints_cap",
    extra_constraints: list[ConstraintFn] | None = None,
) -> OrderingBacktestRow:
    """Check whether blind CSP search yields the true (R₂,C₂,Δ₂,C₁) slot."""
    from .ctheory import decompose_level1, decompose_level2

    csp = CTheoryCSP.from_puzzle(
        n,
        r2_pct=r2_pct,
        d1_preset=d1_preset,
        order_strategy=strategy,
        max_delta2_hints=max_delta2_hints,
        delta2_mode=delta2_mode,
    )
    if extra_constraints:
        for fn in extra_constraints:
            csp.constraints.append(fn)

    r1, c1, _ = decompose_level1(k)
    r2, c2, delta2 = decompose_level2(r1)
    true_key = (r2, c2, delta2, c1)

    rank: int | None = None
    for i, slot in enumerate(csp.search()):
        key = (slot.r2, slot.c2, slot.delta2, slot.c1)
        if key == true_key:
            rank = i
            break

    return OrderingBacktestRow(
        n=n,
        strategy=strategy,
        true_slot_hit=rank is not None,
        true_slot_rank=rank,
        slots_yielded=csp.stats.slots_yielded,
        backtracks=csp.stats.backtracks,
        pruned_r2=csp.stats.pruned_r2,
        pruned_delta2=csp.stats.pruned_delta2,
    )


def compare_orderings(
    *,
    min_n: int = 105,
    strategies: tuple[OrderStrategy, ...] = ("fixed", "mrv", "degree"),
    r2_pct: float = 0.01,
    d1_preset: D1NarrowPreset = "full",
) -> dict[str, Any]:
    """Run ordering backtest across solved pubkey puzzles."""
    from .puzzle_db import load_puzzles

    rows: list[OrderingBacktestRow] = []
    for p in sorted(load_puzzles(), key=lambda x: x.number):
        if not p.private_key or not p.public_key or p.number < min_n:
            continue
        k = int(p.private_key, 16)
        for strategy in strategies:
            rows.append(
                backtest_ordering_on_key(
                    p.number,
                    k,
                    strategy=strategy,
                    r2_pct=r2_pct,
                    d1_preset=d1_preset,
                )
            )

    summary: dict[str, dict[str, float | int]] = {}
    for strategy in strategies:
        subset = [r for r in rows if r.strategy == strategy]
        count = len(subset) or 1
        summary[strategy] = {
            "puzzles": len(subset),
            "hit_pct": round(100 * sum(r.true_slot_hit for r in subset) / count, 1),
            "mean_slots": round(sum(r.slots_yielded for r in subset) / count, 1),
            "mean_backtracks": round(sum(r.backtracks for r in subset) / count, 1),
            "mean_pruned_r2": round(sum(r.pruned_r2 for r in subset) / count, 1),
            "mean_pruned_delta2": round(sum(r.pruned_delta2 for r in subset) / count, 1),
        }

    return {
        "min_n": min_n,
        "r2_pct": r2_pct,
        "d1_preset": d1_preset,
        "summary": summary,
        "results": [
            {
                "n": r.n,
                "strategy": r.strategy,
                "true_slot_hit": r.true_slot_hit,
                "true_slot_rank": r.true_slot_rank,
                "slots_yielded": r.slots_yielded,
                "backtracks": r.backtracks,
                "pruned_r2": r.pruned_r2,
                "pruned_delta2": r.pruned_delta2,
            }
            for r in rows
        ],
    }


def analyze_reencoding_on_key(k: int) -> dict[str, Any]:
    """Re-encoding audit for one private key (oracle): Δ₂ and D₁ sub-digits + fanout."""
    from .ctheory import decompose_full

    d = decompose_full(k)
    delta2_re = reencode_remainder(d.delta2, d.r2)
    d1_re = reencode_remainder(d.d1, d.r1)
    return {
        "k_bits": k.bit_length(),
        "delta2": delta2_re.as_dict(),
        "d1": d1_re.as_dict(),
        "blind_fanout_delta2": blind_reencode_fanout(d.r2),
        "blind_fanout_d1": blind_reencode_fanout(d.r1),
        "both_entropy_grow": delta2_re.entropy_grows and d1_re.entropy_grows,
    }


def analyze_reencoding_corpus(*, min_n: int = 67) -> dict[str, Any]:
    """
    Corpus summary: does one-step remainder re-encoding ever shrink search?

    Mirrors ``analyze_undecomposed_levels.py`` / ``analyze_deeper_decomposition_limits.py``
    but through the CSP analysis API.
    """
    from .puzzle_db import load_puzzles

    K135 = 0x6D9392A16883F90903D5F78DA57AF07EB2
    rows: list[dict[str, Any]] = []
    grows_delta2 = grows_d1 = 0
    for p in sorted(load_puzzles(), key=lambda x: x.number):
        if p.number < min_n:
            continue
        k = K135 if p.number == 135 else (int(p.private_key, 16) if p.private_key else None)
        if k is None:
            continue
        row = analyze_reencoding_on_key(k)
        rows.append({"n": p.number, **row})
        if row["delta2"]["entropy_grows"]:
            grows_delta2 += 1
        if row["d1"]["entropy_grows"]:
            grows_d1 += 1

    n = len(rows) or 1
    return {
        "min_n": min_n,
        "keys": len(rows),
        "delta2_entropy_grows_pct": round(100 * grows_delta2 / n, 1),
        "d1_entropy_grows_pct": round(100 * grows_d1 / n, 1),
        "conclusion": (
            "Re-encoding is bijective on every key; sub-digit blind fanout "
            "≥ parent remainder range (strictly larger for hunt-scale remainders)."
        ),
        "rows": rows,
    }
