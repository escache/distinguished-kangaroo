#!/usr/bin/env python3
"""
Discover and rank revelation methods for the solved puzzle-key corpus.

Runs executable probes for generator weakness, metadata structure, statistical
anomalies, and hunt-facing predictors.  Methods that cannot be executed here are
still catalogued with their repo paths.

    python3 scripts/discover_revelation_methods.py
    python3 scripts/discover_revelation_methods.py --no-write
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[1]
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from kangaroo_solver.revelation_discovery import CATALOG, run_discovery


def render_markdown(report: dict) -> str:
    lines: list[str] = []
    add = lines.append
    add("# Revelation method discovery — solved puzzle keys")
    add("")
    add(
        f"Corpus: **{report['corpus_size']}** keys. "
        f"Catalog: **{report['catalog_size']}** methods, **{report['probes_run']}** probes run. "
        "Regenerate: `python3 scripts/discover_revelation_methods.py`."
    )
    add("")

    add("## Ranked signals (executable probes)")
    add("")
    add("| Rank | Method | score | significant | detail |")
    add("|---|---|---|---|---|")
    by_id = {r["method_id"]: r for r in report["results"]}
    for i, mid in enumerate(report["ranked"], 1):
        r = by_id[mid]
        sig = "yes" if r["significant"] else "no"
        detail = r["detail"].replace("|", "\\|")
        name = next(m.name for m in CATALOG if m.id == mid)
        add(f"| {i} | {name} | {r['signal_score']:.3f} | {sig} | {detail} |")
    add("")

    sig = report.get("significant") or []
    add(
        "Methods with significant signal: "
        + (", ".join(f"`{s}`" for s in sig) if sig else "**none**")
        + "."
    )
    add("")

    add("## Full method catalog")
    add("")
    add("| ID | Category | Status | Module | Description |")
    add("|---|---|---|---|---|")
    for m in report["catalog"]:
        desc = m["description"].replace("|", "\\|")
        add(f"| `{m['id']}` | {m['category']} | {m['status']} | `{m['module']}` | {desc} |")
    add("")

    add("## Recommendations")
    add("")
    for r in sorted(report["results"], key=lambda x: -x["signal_score"]):
        if r.get("recommendation"):
            add(f"- **{r['method_id']}**: {r['recommendation']}")
    add("")

    add("## Interpretation")
    add("")
    add(
        "Cross-key value structure is extensively falsified on this corpus. "
        "Credible remaining revelation paths: (1) **generator weakness** not visible "
        "in key-to-key stats — exhaustive Profanity/weak-entropy GPU sweeps; "
        "(2) **metadata/OSINT** around TRAILING/DP gaps — hunt prioritization, not k; "
        "(3) **sparse ORIG peel** — touches #1/#6 only, not a consecutive schedule."
    )
    add("")
    return "\n".join(lines)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--no-write", action="store_true")
    args = ap.parse_args()

    report = run_discovery()
    md = render_markdown(report)
    print(md)

    if not args.no_write:
        out = _ROOT / "output"
        out.mkdir(parents=True, exist_ok=True)
        (out / "revelation_discovery.json").write_text(json.dumps(report, indent=2))
        (out / "revelation_discovery.md").write_text(md)
        print(f"wrote {out / 'revelation_discovery.md'}", file=sys.stderr)

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
