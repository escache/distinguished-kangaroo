"""
C-Theory search priorities derived from distinguished-kangaroo backtest (82 keys).

Source: output/ctheory_backtest.json / backtest_ctheory.py
"""

from __future__ import annotations

from .ctheory import (
    C1_VALUES,
    C2_VALUES,
    TRAILING_138,
    decompose_level1,
    decompose_level2,
    estimate_delta2,
    fused_r2,
    r2_linreg,
    r2_pn_weighted,
    r2_search_window,
)

# Backtest coefficient frequencies (all 82 keys)
C1_ORDER_GLOBAL = (0, 2, 1)  # {0:28, 2:28, 1:24}
C2_ORDER_GLOBAL = (0, 1, 2)  # {0:32, 1:24, 2:19}

# N≥105 tier (closest solved neighbors to #135)
C1_ORDER_HIGH = (0, 1, 2)
C2_ORDER_HIGH = (0, 2, 1)  # C2=0 in 3/6; C2=2 in 2/6


def c1_search_order(n: int) -> tuple[int, ...]:
    return C1_ORDER_HIGH if n >= 105 else C1_ORDER_GLOBAL


def c2_search_order(n: int) -> tuple[int, ...]:
    return C2_ORDER_HIGH if n >= 105 else C2_ORDER_GLOBAL


def trailing_decomp() -> tuple[int, int, int]:
    r1, _, _ = decompose_level1(TRAILING_138)
    return decompose_level2(r1)


def trailing_band_width(pct: float) -> int:
    """±R2 band around TRAILING — skip for quick/focus to cut slot bloat."""
    if pct <= 0:
        return 0
    if pct <= 0.01:
        return 0
    if pct <= 0.03:
        return 100
    return 200


def research_r2_anchors(
    n: int,
    pct: float,
    *,
    anchors_only: bool = False,
) -> list[tuple[int, int, str]]:
    """
    Priority-ordered R2 hypotheses from backtest models.
    Lower priority number = tried first.
    """
    fused, lo, hi = r2_search_window(n, pct)
    fused_i = int(fused)
    anchors: list[tuple[int, int, str]] = []

    if n == 135:
        tr2, _, _ = trailing_decomp()
        anchors.append((0, tr2, "trailing"))
        # TRAILING sits ~2.1% above FUSED — include as first-class anchor
        for label, val in (
            ("fused", fused_i),
            ("pn_weighted", int(r2_pn_weighted(n))),
            ("linreg", int(r2_linreg(n))),
        ):
            anchors.append((5, val, label))

    seen: set[int] = set()
    out: list[tuple[int, int, str]] = []
    for prio, r2, label in sorted(anchors, key=lambda x: x[0]):
        if r2 > 0 and r2 not in seen:
            seen.add(r2)
            out.append((prio, r2, label))

    if anchors_only:
        out.sort(key=lambda x: (x[0], x[1]))
        return out

    for r2 in range(lo, hi + 1):
        if r2 not in seen:
            seen.add(r2)
            dist = abs(r2 - fused_i)
            out.append((10 + dist, r2, "fused_window"))

    band = trailing_band_width(pct)
    if n == 135 and band > 0:
        tr2, _, _ = trailing_decomp()
        for r2 in range(tr2 - band, tr2 + band + 1):
            if r2 > 0 and r2 not in seen:
                seen.add(r2)
                out.append((8 + abs(r2 - tr2), r2, "trailing_band"))

    out.sort(key=lambda x: (x[0], x[1]))
    return out


def delta2_candidates(
    r2: int,
    c2: int,
    k_lo: int,
    k_hi: int,
    *,
    hint: int | None,
    deep: bool,
) -> list[int]:
    """
    Δ2 probes per slot. Backtest disproved ratio sweeps — use structural guesses only.
    `deep=True` for top-priority slots: cube-root + small offsets.
    """
    if hint is not None:
        return [hint]

    base = r2**3 + c2 * r2**2
    limit = max(1, r2 * r2)
    primary = estimate_delta2(r2, c2, k_lo, k_hi)

    cands = [primary, 0]
    if deep:
        tr2, tc2, td2 = trailing_decomp()
        if r2 == tr2 and c2 == tc2:
            cands.insert(0, td2)
        for off in (-2, -1, 1, 2, -1000, 1000):
            cands.append(max(0, min(limit - 1, primary + off)))

    out: list[int] = []
    for d in cands:
        d = max(0, min(limit - 1, d))
        if d not in out:
            out.append(d)
    return out


def build_research_jobs(
    n: int,
    pct: float,
    *,
    include_trailing: bool,
    trailing_only: bool,
) -> list[tuple[int, int, int, int | None, bool]]:
    """
    Return hunt jobs: (prio, r2, c2, delta2_hint, deep_delta2).
    C2 order follows backtest frequencies for tier N.
    """
    c2_order = c2_search_order(n)
    jobs: list[tuple[int, int, int, int | None, bool]] = []
    seen: set[tuple[int, int]] = set()

    anchors_only = pct <= 0
    anchors = (
        research_r2_anchors(n, max(pct, 0.001), anchors_only=anchors_only)
        if not trailing_only
        else []
    )

    if include_trailing or trailing_only:
        tr2, tc2, td2 = trailing_decomp()
        for i, c2 in enumerate(c2_order):
            key = (tr2, c2)
            if key in seen:
                continue
            seen.add(key)
            hint = td2 if c2 == tc2 else None
            jobs.append((i, tr2, c2, hint, True))
        for dc in (-2000, -1000, 1000, 2000):
            jobs.append((3, tr2, tc2, max(0, td2 + dc), True))

    if trailing_only:
        jobs.sort(key=lambda x: (x[0], c2_order.index(x[2]) if x[2] in c2_order else 9))
        return jobs

    for prio, r2, _label in anchors:
        for c2 in c2_order:
            key = (r2, c2)
            if key in seen:
                continue
            seen.add(key)
            tr2, tc2, td2 = trailing_decomp()
            hint = td2 if n == 135 and r2 == tr2 and c2 == tc2 else None
            deep = prio < 15
            c2_prio = prio + c2_order.index(c2)
            jobs.append((c2_prio, r2, c2, hint, deep))

    jobs.sort(key=lambda x: (x[0], x[1], c2_order.index(x[2]) if x[2] in c2_order else 9))
    return jobs
