#!/usr/bin/env python3
# ═══════════════════════════════════════════════════════════════
# --- agentflow:file-semantics ---
# SPEC-ID:     RESEARCH/ANALYSIS/ANALYZE_CLI_CLUSTERING
# SYSTEM:      RESEARCH — registry subsystem ANALYSIS
# OUTCOME:     VERIFIED_METHOD
# TIER:        I
# SUMMARY:     Pytest passed and CLI --help probe succeeded.
# EVIDENCE:
#   - [PASS] pytest: 7 passed in 0.26s (tests/test_cli_clustering.py)
#   - [PASS] probe: --help exit 0
# UPDATED:     2026-08-02T12:30:50Z by agentflow.characterize
# --- end:file-semantics ---
# ═══════════════════════════════════════════════════════════════
"""
Extended CLI clustering: 82-key corpus + early coinbase / consolidation OSINT.

  python3 analyze_cli_clustering.py
  python3 analyze_cli_clustering.py --proximity 15
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from kangaroo_solver.cli_clustering import summarize_extended_clustering


def render_md(data: dict) -> str:
    pc = data["puzzle_corpus"]
    cb = data["coinbase_osint"]
    v = data["verdicts"]
    links = data["osint_links"]

    lines = [
        "# CLI clustering — puzzle corpus + coinbase OSINT",
        "",
        "Tier II audit layer: fingerprint solved puzzle keys and cross-reference",
        "early spent coinbase / consolidation graph. **No narrowing** — coinbase",
        "private keys are not on-chain; `CLI_fp` applies only where `k` is known.",
        "",
        "## Puzzle corpus (82 solved keys)",
        "",
        f"- Keys fingerprinted: **{pc['count']}**",
        f"- Unique full `CLI_fp` tuples: **{pc['unique_full_fingerprints']}**",
        f"- LOO-tier keys (N≥{data['min_n']}): **{pc['loo_tier_count']}**",
        "",
        "### Clusters by γ₃",
        "",
    ]
    for label, ns in sorted(pc["clusters_g3"].items(), key=lambda x: -len(x[1])):
        lines.append(f"- `{label}` → puzzles {ns} ({len(ns)} keys)")

    lines += [
        "",
        "### Clusters by γ₃ + C₁",
        "",
    ]
    for label, ns in sorted(pc["clusters_g3_c1"].items(), key=lambda x: -len(x[1]))[:12]:
        lines.append(f"- `{label}` → {len(ns)} keys")
    if len(pc["clusters_g3_c1"]) > 12:
        lines.append(f"- … +{len(pc['clusters_g3_c1']) - 12} more groups")

    lines += [
        "",
        "## Coinbase OSINT (spent 50 BTC, blocks 1–500)",
        "",
        f"- Pubkeys available: **{cb['spent_with_pubkey']}**",
        f"- In multi-coinbase consolidation tx: **{cb['in_consolidation_tx']}**",
        f"- Consolidation transactions: **{cb['consolidation_tx_count']}**",
        f"- Mean |block − nearest puzzle N|: **{cb['mean_puzzle_block_distance']}**",
        f"- Within proximity ≤{data.get('puzzle_proximity', 10)} blocks of solved N: "
        f"**{cb['within_proximity']}**",
        "",
        "## OSINT ↔ puzzle links (proximity + consolidation)",
        "",
    ]
    if links:
        lines.append(f"| Coinbase block | Consolidation | Near puzzle | dist | γ₃,C₁ |")
        lines.append(f"|---------------:|---------------|------------:|-----:|-------|")
        for link in links[:20]:
            cons = (link.get("consolidation_txid") or "—")[:16]
            lines.append(
                f"| {link['coinbase_block']} | `{cons}…` | #{link['nearest_puzzle_n']} | "
                f"{link['puzzle_distance']} | {link['puzzle_g3']},{link['puzzle_c1']} |"
            )
        if len(links) > 20:
            lines.append(f"\n… +{len(links) - 20} more links in JSON.")
    else:
        lines.append("*No links at current proximity threshold.*")

    lines += [
        "",
        "## Verdicts",
        "",
        f"- CLI_fp on coinbase without k: **{v['cli_fp_on_coinbase_without_k']}**",
        f"- Consolidation OSINT: **{v['consolidation_osint']}**",
        f"- Narrowing from OSINT: **{v['narrowing_from_osint']}**",
        "",
        "## Recommended use",
        "",
        "1. Cluster new puzzle solves against `clusters_g3_c1` when #131+ land.",
        "2. Attach consolidation group id to BEC manifests for cross-run dedup.",
        "3. Do **not** treat block proximity as a search cut for #135.",
    ]
    return "\n".join(lines) + "\n"


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--min-n", type=int, default=67)
    ap.add_argument("--proximity", type=int, default=10, help="Max |block − puzzle N| for OSINT links")
    ap.add_argument("-o", type=Path, default=Path("output/cli_clustering_audit.md"))
    ap.add_argument("--json", type=Path, default=Path("output/cli_clustering_audit.json"))
    args = ap.parse_args()

    data = summarize_extended_clustering(
        min_n=args.min_n,
        puzzle_proximity=args.proximity,
    )
    data["puzzle_proximity"] = args.proximity

    report = render_md(data)
    args.o.parent.mkdir(parents=True, exist_ok=True)
    args.o.write_text(report)
    args.json.write_text(json.dumps(data, indent=2))

    print(report)
    print(f"Wrote {args.o} and {args.json}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
