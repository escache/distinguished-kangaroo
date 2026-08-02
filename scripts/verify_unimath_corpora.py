#!/usr/bin/env python3
"""
Apply agda-unimath elementary number theory checks to all known puzzle keys.

Each check mirrors a named theorem from the UniMath library and is evaluated
in exact integer arithmetic against the solved-key corpus.

    python3 scripts/verify_unimath_corpora.py
    python3 scripts/verify_unimath_corpora.py --no-write

Reference: https://unimath.github.io/agda-unimath/HOME.html
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[1]
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from kangaroo_solver.unimath_corpora import UNIMATH_REF, corpus, run_all


def render_markdown(report: dict) -> str:
    lines: list[str] = []
    add = lines.append
    add("# UniMath corpora verification — solved puzzle keys")
    add("")
    add(
        f"Corpus: **{report['corpus_size']}** known private keys. "
        f"Library: [{UNIMATH_REF}]({UNIMATH_REF}). "
        "Regenerate: `python3 scripts/verify_unimath_corpora.py`."
    )
    add("")

    stats = report["statistics"]
    add("## Corpus summary")
    add("")
    add(f"- Keys: **{stats['keys']}**")
    add(f"- C1 histogram: `{stats['c1_histogram']}`")
    add(f"- C2 histogram: `{stats['c2_histogram']}`")
    add("")

    add("## Theorem battery")
    add("")
    add("| UniMath module | Theorem | passed | total | ok | detail |")
    add("|---|---|---|---|---|---|")
    for row in report["theorems"]:
        ok = "yes" if row["ok"] else "**NO**"
        detail = row["detail"].replace("|", "\\|")
        add(
            f"| `{row['module'].split('.')[-1]}` | `{row['theorem']}` | "
            f"{row['passed']} | {row['total']} | {ok} | {detail} |"
        )
    add("")

    if report.get("insights"):
        add("## Insight battery (Phases A–D, tier-matched random controls)")
        add("")
        add("| Phase | Module | Test | significant | detail |")
        add("|---|---|---|---|---|")
        for row in report["insights"]:
            sig = "yes" if row["significant"] else "no"
            detail = row["detail"].replace("|", "\\|")
            add(
                f"| {row['phase']} | `{row['module'].split('.')[-1]}` | "
                f"`{row['theorem']}` | {sig} | {detail} |"
            )
        add("")
        sig = report.get("significant_insights") or []
        add(
            "Insights flagged significant: "
            + (", ".join(f"`{s}`" for s in sig) if sig else "**none**")
            + "."
        )
        add("")

    failures = [r for r in report["theorems"] if not r["ok"]]
    if failures:
        add("## Witnesses (first failures)")
        add("")
        for row in failures:
            add(f"### {row['theorem']}")
            add("")
            if row["witnesses"]:
                for w in row["witnesses"][:3]:
                    add(f"- `{w}`")
            else:
                add("- (no per-key witnesses recorded)")
            add("")

    add(f"**All checks passed: {report['all_ok']}**")
    add("")
    return "\n".join(lines)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--no-write", action="store_true", help="print only; skip output files")
    args = ap.parse_args()

    keys = corpus()
    report = run_all(keys)
    md = render_markdown(report)
    print(md)

    if not args.no_write:
        out = _ROOT / "output"
        out.mkdir(parents=True, exist_ok=True)
        (out / "unimath_corpora.json").write_text(json.dumps(report, indent=2))
        (out / "unimath_corpora.md").write_text(md)
        print(f"wrote {out / 'unimath_corpora.md'}", file=sys.stderr)

    return 0 if report["all_ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
