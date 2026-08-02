#!/usr/bin/env python3
"""
Run creative / speculative theories against the solved puzzle-key corpus.

    python3 scripts/run_creative_theories.py
    python3 scripts/run_creative_theories.py --no-write
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[1]
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from kangaroo_solver.creative_theories import THEORY_CHECKS, run_creative_theories


def render_markdown(report: dict) -> str:
    lines = [
        "# Creative theories — solved puzzle keys",
        "",
        f"Corpus: **{report['corpus_size']}** keys with pubkeys. "
        f"**{report['theories_run']}** theories tested. "
        "Regenerate: `python3 scripts/run_creative_theories.py`.",
        "",
        "## Ranked theories",
        "",
        "| Rank | Theory | score | sig | detail |",
        "|---|---|---|---|---|",
    ]
    by_id = {r["theory_id"]: r for r in report["results"]}
    for i, tid in enumerate(report["ranked"], 1):
        r = by_id[tid]
        sig = "yes" if r["significant"] else "no"
        lines.append(
            f"| {i} | {r['name']} | {r['signal_score']:.3f} | {sig} | {r['detail']} |"
        )
    lines.extend(["", "## Hypotheses and next experiments", ""])
    for r in sorted(report["results"], key=lambda x: -x["signal_score"]):
        lines.append(f"### {r['name']}")
        lines.append("")
        lines.append(f"**Hypothesis:** {r['hypothesis']}")
        lines.append("")
        lines.append(f"**Result:** {r['detail']}")
        if r.get("next_experiment"):
            lines.append("")
            lines.append(f"**Try next:** {r['next_experiment']}")
        lines.append("")
    sig = report.get("significant") or []
    lines.append(
        "Significant: " + (", ".join(f"`{s}`" for s in sig) if sig else "**none**") + "."
    )
    lines.append("")
    return "\n".join(lines)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--no-write", action="store_true")
    args = ap.parse_args()

    report = run_creative_theories()
    md = render_markdown(report)
    print(md)

    if not args.no_write:
        out = _ROOT / "output"
        out.mkdir(parents=True, exist_ok=True)
        (out / "creative_theories.json").write_text(json.dumps(report, indent=2))
        (out / "creative_theories.md").write_text(md)
        print(f"wrote {out / 'creative_theories.md'}", file=sys.stderr)

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
