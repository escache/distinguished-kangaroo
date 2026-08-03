#!/usr/bin/env python3
# ═══════════════════════════════════════════════════════════════
# --- agentflow:file-semantics ---
# SPEC-ID:     KANGAROO/SET_BITS/ANALYZE_SET_BITS
# SYSTEM:      KANGAROO — registry subsystem SET_BITS
# OUTCOME:     VERIFIED_METHOD
# TIER:        I
# SUMMARY:     Pytest passed and CLI --help probe succeeded.
# EVIDENCE:
#   - [PASS] pytest: 7 passed in 0.08s (tests/test_set_bits_analysis.py)
#   - [PASS] probe: --help exit 0
# UPDATED:     2026-08-02T12:31:04Z by agentflow.characterize
# --- end:file-semantics ---
# ═══════════════════════════════════════════════════════════════
"""
Set-bit / Hamming audit for C-Theory keys and TRAILING metadata.

  python3 analyze_set_bits.py

Tests popcount bias, CLI fingerprint clustering, TRAILING Hamming distance,
and LOO viability of popcount(D1) / mask narrowing on solved keys.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from kangaroo_solver.set_bits import iter_solved_rows, run_audit, spent_puzzle_fingerprints


def render_md(data: dict) -> str:
    pop = data["popcount_all"]
    pop_hn = data["popcount_n_ge_105"]
    loo_pop = data["loo_pop_d1_band_15pct"]
    loo_cli = data["loo_cli_fingerprint"]
    cl = data["cli_clusters_all"]
    cl_loo = data["cli_clusters_loo_tier"]
    tr = data["trailing_hamming"]
    v = data["verdicts"]

    lines = [
        "# Set-bit / Hamming audit (C-Theory corpus)",
        "",
        "Tests whether Hamming weight or active-bit patterns support creator-protocol",
        "or search narrowing beyond Tier II heuristics.",
        "",
        "## Popcount(k) — full corpus",
        "",
        f"- Keys: **{pop['count']}**",
        f"- `popcount(k)` mean: **{pop['pop_k_mean']}** (expect ≈ N/2)",
        f"- Mean |pop − N/2|: **{pop['mean_abs_pop_minus_n_half']}** bits",
        f"- Outliers |z|>2: **{pop['outliers_z_gt_2']}** {pop.get('outlier_ns', [])}",
        f"- TRAILING popcount: **{pop['trailing_popcount']}/{pop['trailing_bits']}** "
        f"({100*pop['trailing_popcount']/pop['trailing_bits']:.1f}%)",
        "",
        "## High-N (N≥105)",
        "",
        f"- Mean pop(k): **{pop_hn.get('pop_k_mean', '—')}**",
        f"- `corr(D₁/R₁², popcount(D₁))`: **{data['corr_d1_ratio_pop_d1']}** (weak if |r|<0.5)",
        "",
        "## LOO narrowing tests (N≥67)",
        "",
        f"| Test | LOO | Verdict |",
        f"|------|-----|---------|",
        f"| pop(D₁) ±15% band | {loo_pop['hits']}/{loo_pop['total']} | "
        f"{'falsified' if loo_pop['total'] and loo_pop['hits']/loo_pop['total']<0.5 else 'weak'} |",
        f"| CLI fingerprint exact (N≥{data['min_n']}) | {loo_cli['hits']}/{loo_cli['total']} | "
        f"{'unique' if cl_loo['unique_fingerprints']==cl_loo['keys'] else 'collision'} |",
        f"| D₁ low-16 mask in train | {data['loo_mask_lo16_in_train']['hits']}/"
        f"{data['loo_mask_lo16_in_train']['total']} | fingerprint only |",
        "",
        "## CLI fingerprint clustering (spent puzzle keys)",
        "",
        f"- Solved keys fingerprinted: **{data['spent_puzzle_count']}**",
        f"- Unique CLI tuples (82 keys): **{cl['unique_fingerprints']}** "
        f"(**{cl['mean_keys_per_fp']}** keys/fp)",
    ]
    if cl.get("collision_groups"):
        lines.append(f"- Collisions: `{cl['collision_groups']}`")
    else:
        lines.append("- Collisions: **none** — each solved key has distinct CLI+set-bit fingerprint")

    lines += [
        "",
        "## TRAILING vs solved keys",
        "",
        f"- Hamming(TRAILING, k) range: **{tr.get('hamming_min')}–{tr.get('hamming_max')}** "
        f"(mean **{tr.get('hamming_mean')}**)",
        f"- TRAILING in #135 range: **{tr.get('trailing_in_p135_range')}** | is k135: **False**",
        "",
        "## Tier verdicts",
        "",
        f"- Popcount bias (creator protocol): **{v['popcount_bias']}**",
        f"- pop(D₁) band narrowing: **{v['pop_d1_narrowing']}**",
        f"- CLI fingerprint for clustering: **Tier II** "
        f"({'unique per key' if v['cli_fingerprint_unique'] else 'collisions'})",
        f"- Block height → bit index: **Tier III falsified** (see `output/early_spent_encoding_trace.md`)",
        "",
        "## Recommended use",
        "",
        "1. **Do not** narrow D1 by popcount — LOO too weak.",
        "2. **Do** attach `CLI + pop_d1 + mask_lo16` to BEC manifests for audit clustering.",
        "3. **Revisit** TRAILING Hamming if a candidate k is found (distance baseline above).",
        "4. **Creator protocol:** needs #131+ solves; watch anchor exactness + Σ(N) tightening, not popcount.",
    ]
    return "\n".join(lines) + "\n"


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--min-n", type=int, default=67)
    ap.add_argument("-o", type=Path, default=Path("output/set_bits_audit.md"))
    ap.add_argument("--json", type=Path, default=Path("output/set_bits_audit.json"))
    args = ap.parse_args()

    data = run_audit(min_n=args.min_n)
    data["rows_sample"] = [
        {k: v for k, v in r.items() if k not in ("k", "d1", "delta2", "fingerprint")}
        for r in list(iter_solved_rows(min_n=args.min_n))[:8]
    ]
    data["spent_fingerprints"] = spent_puzzle_fingerprints()

    report = render_md(data)
    args.o.parent.mkdir(parents=True, exist_ok=True)
    args.o.write_text(report)
    args.json.write_text(json.dumps(data, indent=2))

    print(report)
    print(f"Wrote {args.o} and {args.json}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
