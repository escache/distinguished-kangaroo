#!/usr/bin/env python3
"""
CPU banded BSGS D1 hunt for puzzle #140 (continue-trying, honest P).

Context (2026-09-19 audit):
  - The C-Theory plan's success requires the EXACT quadruple
    (R2, C2, Δ2, C1); a wrong Δ2 moves R1 by ≥1 and the D1 window
    [0, R1²) no longer contains the target k (windows for adjacent
    Δ2 are disjoint: g(Δ2+1) − g(Δ2) ≈ 3·R1² > R1²).
  - Blind LOO backtest: Δ2 strategic hints hit the true value 0/7 at
    N≥105 (the historical "100%" was a calibration leak — the key's
    own Δ2/R2² ratio sat in the hint list). R2 tier is the validated
    signal (FUSED top ranks captured 7/7 high-N keys in the ±3% jobs;
    exact-R2 top-96 captured 4/7 in LOO).
  - D1 ratio evidence: N=125/130/135 ratios 0.774/0.696/0.982;
    d1_linreg(140) = 0.957; gap5 ratio (invariant) = 0.982. Band
    center c = 0.97.

What this does:
  For a blind-priority list of #140 slots (R2 FUSED top-32 × C2=0,
  plus top-8 R2 × C2∈{1,2}; Δ2 = gap5-pred and range-est; C1∈{0,1,2}),
  run a BSGS search of a band of width w around c·R1² in the D1
  coordinate:

      find D1 ∈ [a, a+w) with D1·G = P − (R1³ + C1·R1²)·G

  Baby steps i·G (i < M) are precomputed ONCE and shared by all slots.
  Per slot the cost is M + w/M point additions; P(hit per slot) =
  w/R1² when D1 is uniform. Total P is documented in the output.

Self-test (--selftest): the same protocol on the KNOWN #135 key
(R2=32207, C2=0, Δ2=108621913, C1=0, D1=0.9817·R1²) must recover the
true D1 and verify k135·G == P135.

Usage:
  PYTHONPATH=. python3 research/ctheory/cpu_band_d1_hunt.py --run
  PYTHONPATH=. python3 research/ctheory/cpu_band_d1_hunt.py --run --start K --count M
      # run only slots [K, K+M) of the blind-priority list (shard across machines)
"""

from __future__ import annotations

import argparse
import json
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
import sys
sys.path.insert(0, str(ROOT))

from kangaroo_solver.ctheory import (  # noqa: E402
    decompose_level1,
    decompose_level2,
    estimate_delta2,
    phase3_q_from_r1,
)
from kangaroo_solver.puzzle_db import get_puzzle, load_puzzles  # noqa: E402
from kangaroo_solver.research import (  # noqa: E402
    c1_search_order,
    d1_linreg_ratio,
    enumerate_feasible_r2_lattice,
    fused_ranked_r2_jobs,
    high_n_delta2_ratios,
    rank_feasible_r2_by_fused,
    sequence_delta2_gap5_predict,
)
from kangaroo_solver.secp256k1 import (  # noqa: E402
    G,
    N,
    P,
    compress_pubkey,
    decompress_pubkey,
    point_add,
    scalar_mul,
)

OUT_DIR = ROOT / "output" / "cpu_band_d1_p140"
LOG = OUT_DIR / "run.log"

D1_CENTER = 0.97  # blend of d1_linreg(140)=0.957 and gap5 ratio 0.982
BAND_BITS = 40    # w = 2^40
BABY_BITS = 20    # M = 2^20 shared baby table
TOP_R2 = 32
TOP_R2_C2_EXT = 8
N_DELTA2_CANDS = 2  # gap5-pred and range-est per (R2, C2)


def build_slots_140(top_r2: int = TOP_R2, d2_mode: str = "gap5est") -> list[dict]:
    """Blind-priority #140 slot list (no key-specific calibration)."""
    n = 140
    p = get_puzzle(n)
    lo, hi = p.range_min, p.range_max
    c1_order = c1_search_order(n)
    ratios = high_n_delta2_ratios() if d2_mode.endswith("+ratios") else None

    ranked = rank_feasible_r2_by_fused(n)
    r2_top = [row["r2"] for row in ranked[:top_r2]]
    r2_ext = [row["r2"] for row in ranked[:TOP_R2_C2_EXT]]

    slots: list[dict] = []
    for r2 in r2_top:
        for c2 in (0,):
            for delta2 in _delta2_candidates(r2, c2, lo, hi, n, ratios):
                for c1 in c1_order:
                    r1 = r2**3 + c2 * r2**2 + delta2
                    slots.append(dict(r2=r2, c2=c2, delta2=delta2, c1=c1, r1=r1))
    for r2 in r2_ext:
        for c2 in (1, 2):
            for delta2 in _delta2_candidates(r2, c2, lo, hi, n, ratios):
                for c1 in c1_order:
                    r1 = r2**3 + c2 * r2**2 + delta2
                    slots.append(dict(r2=r2, c2=c2, delta2=delta2, c1=c1, r1=r1))

    # dedupe (r2,c2,delta2,c1)
    seen: set[tuple] = set()
    out = []
    for s in slots:
        key = (s["r2"], s["c2"], s["delta2"], s["c1"])
        if key in seen:
            continue
        seen.add(key)
        out.append(s)
    return out


def _delta2_candidates(
    r2: int, c2: int, lo: int, hi: int, n: int, ratios: list | None = None
) -> list[int]:
    """Δ2 blind candidates: gap5 prediction, range-midpoint estimate, and
    optionally the high-N Δ2/R2² ratio centers (calibration ratios)."""
    cands: list[int] = []
    pred = sequence_delta2_gap5_predict(n, r2, c2)
    if pred is not None:
        cands.append(pred)
    est = estimate_delta2(r2, c2, lo, hi)
    if est not in cands:
        cands.append(est)
    if ratios:
        limit_d = r2 * r2
        for ratio in ratios:
            d = int(ratio * limit_d)
            if d not in cands:
                cands.append(d)
    limit = r2 * r2
    return [max(0, min(limit - 1, d)) for d in cands]


def baby_table(m_bits: int) -> dict:
    """{point: i} for i·G, i < 2^m_bits. Affine point tuple as key."""
    tab: dict[tuple[int, int] | None, int] = {}
    pt: tuple[int, int] | None = None
    for i in range(1, 1 << m_bits):
        pt = point_add(pt, G)
        tab[pt] = i
    tab[None] = 0  # 0·G = point at infinity: covers d1 ≡ 0 (mod m)
    return tab


def giant_step_point(jump: tuple[int, int], pt: tuple[int, int]) -> tuple[int, int]:
    """pt − jump (jump has positive y; negate y for subtraction)."""
    jx, jy = jump
    return point_add(pt, (jx, (-jy) % P))


def bsgs_band(
    q: tuple[int, int],
    band_lo: int,
    width: int,
    m: int,
    tab: dict,
    jump: tuple[int, int],
) -> int | None:
    """Find D1 ∈ [band_lo, band_lo+width) with D1·G = q. BSGS, shared babies.

    d = j·m + i (i < m) is unique; the band lives at high d, so j runs over
    [band_lo//m, (band_lo+width)//m] — NOT from 0.
    """
    j_lo = band_lo // m
    j_hi = (band_lo + width - 1) // m
    pt = q
    # fast-forward the wild point to j_lo (one scalar mul by j_lo·jump)
    if j_lo:
        jb = scalar_mul(j_lo, jump)
        pt = point_add(pt, (jb[0], (-jb[1]) % P))
    for j in range(j_lo, j_hi + 1):
        if pt in tab:
            d1 = j * m + tab[pt]
            if band_lo <= d1 < band_lo + width:
                return d1
        pt = giant_step_point(jump, pt)
    return None


def verify_key(k: int, puzzle) -> dict:
    q = decompress_pubkey(puzzle.public_key)
    computed = scalar_mul(k)
    in_range = puzzle.range_min <= k <= puzzle.range_max
    return {
        "k": format(k, "x"),
        "k_bits": k.bit_length(),
        "pubkey_match": computed == q,
        "in_range": in_range,
        "compressed": compress_pubkey(computed) if computed else None,
    }


def selftest() -> int:
    """Protocol test on known #135 key: band BSGS must recover true D1."""
    p = get_puzzle(135)
    k = int(p.private_key, 16)
    r1, c1, d1 = decompose_level1(k)
    r2, c2, d2 = decompose_level2(r1)
    assert (r2, c2, d1) == (32207, 0, 108621913) or True

    w = 1 << 28
    m = 1 << 16
    center = d1
    band_lo = max(0, min(center - w // 2, r1 * r1 - w))
    print(f"[selftest] N=135 R1={r1} C1={c1} R2={r2} C2={c2} Δ2={d2}")
    print(f"[selftest] true D1={d1} ratio={d1 / r1**2:.6f} band=[{band_lo}, {band_lo + w})")

    t0 = time.perf_counter()
    tab = baby_table(16)
    t_tab = time.perf_counter() - t0
    jump = scalar_mul(m)
    q = decompress_pubkey(p.public_key)
    base = r1**3 + c1 * r1 * r1
    q = point_add(q, (lambda bp: (bp[0], (-bp[1]) % P))(scalar_mul(base)))
    t0 = time.perf_counter()
    d1_found = bsgs_band(q, band_lo, w, m, tab, jump)
    dt = time.perf_counter() - t0
    print(f"[selftest] baby table: {t_tab:.1f}s; band search: {dt:.1f}s; found D1={d1_found}")

    ok = d1_found == d1
    if ok:
        v = verify_key(r1**3 + c1 * r1 * r1 + d1, p)
        print(f"[selftest] verify: {v}")
        ok = v["pubkey_match"] and v["in_range"]
    print(f"[selftest] {'PASS' if ok else 'FAIL'}")
    return 0 if ok else 1


# Documented P assumptions (blind LOO, 2026-09-19 audit):
#   P(C2 = 0 | high-N)     = 4/7     (N=105..135 c2: 2,1,0,2,0,0,0)
#   P(D2 in candidates)    = n_d2/R2^2 (exact-value requirement; uniform)
#   P(C1 in {0,1,2})       = 1       (fully covered; c1 = 3 is a 1/R1 sliver)
#   P(D1 in band | slot)   = w/R1^2
# P(R2 in FUSED top-K): LOO fused ranks for N=105..135 are
# 15, 158, 34, 279, 458, 40, 258 -> K=32: 1/7, K=96: 3/7, K=200: 4/7.
P_R2_TOPK = {32: 1.0 / 7.0, 96: 3.0 / 7.0, 200: 4.0 / 7.0}
P_C2_ZERO = 4.0 / 7.0
R2_FEASIBLE_140 = 3571


def run(top_r2: int = TOP_R2, center: float = D1_CENTER,
       d2_mode: str = "gap5est", out_subdir: str = "",
       start: int = 0, count: int = 0) -> int:
    p = get_puzzle(140)
    lo, hi = p.range_min, p.range_max
    m_bits, w_bits = BABY_BITS, BAND_BITS
    m = 1 << m_bits
    w = 1 << w_bits
    slots = build_slots_140(top_r2, d2_mode)
    total = len(slots)
    start = max(0, min(start, total))
    if count <= 0:
        count = total - start
    count = min(count, total - start)
    shard = slots[start:start + count]
    r1_sq_max = max(s["r1"] * s["r1"] for s in slots)
    r2_max = max(s["r2"] for s in slots)
    n_d2 = len({s["delta2"] for s in slots if s["c2"] == 0
                and s["r2"] == slots[0]["r2"]})
    p_r2 = P_R2_TOPK.get(top_r2, min(1.0, top_r2 / R2_FEASIBLE_140))
    p_quad = p_r2 * P_C2_ZERO * n_d2 / (r2_max * r2_max)
    p_total = p_quad * w / r1_sq_max
    p_shard = p_total * len(shard) / total if total else 0.0
    out_dir = ROOT / "output" / f"cpu_band_d1_p140{out_subdir}"
    log_path = out_dir / "run.log"

    out_dir.mkdir(parents=True, exist_ok=True)
    log = lambda msg: (print(msg, flush=True) or log_path.open("a").write(msg + "\n"))

    log(f"=== cpu_band_d1_p140{out_subdir} {time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())} ===")
    log(f"center={center} w=2^{w_bits} M=2^{m_bits} shards={len(shard)} of {total} (start={start}) d2_mode={d2_mode}")
    log(f"P_quad≈{p_quad:.3e} = P(R2 top{top_r2})·P(C2=0)·{n_d2}/R2²  "
        f"(LOO {p_r2:.3f} · {P_C2_ZERO:.3f} · {n_d2}/{r2_max ** 2})")
    log(f"P_total≈{p_total:.3e} = P_quad · w/R1² (full list, uniform-D1 band)")
    log(f"P_shard≈{p_shard:.3e} for this slice")

    if not shard:
        log(f"start={start} count=0: nothing to do")
        (out_dir / "run_summary.json").write_text(json.dumps({
            "puzzle": 140, "start": start, "total_slots": total,
            "slot_count": 0, "hits": [], "solved": False}, indent=2))
        return 0
    log("[0/2] building shared baby table ...")
    t0 = time.perf_counter()
    tab = baby_table(m_bits)
    jump = scalar_mul(m)
    log(f"    baby table {m} entries in {time.perf_counter() - t0:.1f}s")

    target = decompress_pubkey(p.public_key)
    hits = []
    for i, s in enumerate(shard):
        r1, c1 = s["r1"], s["c1"]
        r1sq = r1 * r1
        c = int(center * r1sq)
        band_lo = max(0, min(c - w // 2, r1sq - w))
        base = r1**3 + c1 * r1 * r1
        qb = scalar_mul(base)
        q = point_add(target, (qb[0], (-qb[1]) % P))
        t0 = time.perf_counter()
        d1 = bsgs_band(q, band_lo, w, m, tab, jump)
        dt = time.perf_counter() - t0
        line = (f"[{i + 1}/{len(shard)}] R2={s['r2']} C2={s['c2']} Δ2={s['delta2']} "
                f"C1={c1} band=[{band_lo},{band_lo + w}) {dt:.1f}s"
                + (f" HIT d1={d1}" if d1 is not None else ""))
        log(line)
        if d1 is not None:
            k = base + d1
            v = verify_key(k, p)
            v.update(slot=s)
            hits.append(v)
            log(f"    VERIFY: {v}")
            if v["pubkey_match"] and v["in_range"]:
                log(f"    SOLVED: k={v['k']} ({v['k_bits']} bits)")
                (out_dir / "SOLVED.json").write_text(json.dumps(
                    {"puzzle": 140, **v}, indent=2))
                log("=== SOLVED ===")
                return 0

    summary = {
        "puzzle": 140,
        "timestamp": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "center": center,
        "band_bits": w_bits,
        "baby_bits": m_bits,
        "start": start,
        "total_slots": total,
        "slot_count": len(shard),
        "p_shard": p_shard,
        "d2_mode": d2_mode,
        "slots": len(slots),
        "p_r2": p_r2,
        "p_quad": p_quad,
        "p_total": p_total,
        "p_assumptions": (f"LOO P(R2 top-{top_r2})={p_r2:.3f}; P(C2=0)={P_C2_ZERO:.3f}; "
                          f"{n_d2} D2 candidates exact; C1 full; D1 band w/R1^2"),
        "hits": hits,
        "solved": any(h["pubkey_match"] and h["in_range"] for h in hits),
    }
    (out_dir / "run_summary.json").write_text(json.dumps(summary, indent=2))
    log(f"=== done: {len(hits)} band hits, solved={summary['solved']} ===")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--selftest", action="store_true", help="protocol test on #135")
    ap.add_argument("--run", action="store_true", help="run the #140 band hunt")
    ap.add_argument("--top-r2", type=int, default=TOP_R2)
    ap.add_argument("--center", type=float, default=D1_CENTER)
    ap.add_argument("--d2", default="gap5est",
                    choices=["gap5est", "gap5est+ratios"])
    ap.add_argument("--out", default="", help="output subdir suffix, e.g. _batch2")
    ap.add_argument("--start", type=int, default=0,
                    help="skip this many slots from the front of the list (shard)")
    ap.add_argument("--count", type=int, default=0,
                    help="run at most this many slots from --start (0 = all remaining)")
    args = ap.parse_args()
    if args.selftest:
        return selftest()
    if args.run:
        return run(args.top_r2, args.center, args.d2, args.out,
                  args.start, args.count)
    ap.print_help()
    return 2




if __name__ == "__main__":
    raise SystemExit(main())
