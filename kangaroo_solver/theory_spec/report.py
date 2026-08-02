"""Theory specification report rendering."""

from __future__ import annotations

from typing import Any


def render_markdown(report: dict[str, Any]) -> str:
    lines: list[str] = []
    add = lines.append
    add("# Theory specification harness report")
    add("")
    add(
        f"Puzzle focus: **#{report.get('puzzle', 135)}**. "
        f"Corpus: **{report.get('corpus_size', '?')}** keys. "
        "Regenerate: `python3 scripts/run_theory_spec.py` or "
        "`python3 -m agentflow runbook examples/theory_spec_runbook.json`."
    )
    add("")

    gates = report.get("hard_gates") or {}
    add("## Hard gates")
    add("")
    add("| Gate | Status |")
    add("|---|---|")
    for name, ok in gates.items():
        add(f"| `{name}` | {'**PASS**' if ok else '**FAIL**'} |")
    add("")
    all_ok = report.get("all_hard_gates_ok")
    add(f"**All hard gates:** {'yes' if all_ok else '**no**'}")
    add("")

    phases = report.get("phases") or {}
    if phases:
        add("## Phases executed")
        add("")
        add("| Phase | OK | Detail |")
        add("|---|---|---|")
        for pid, row in phases.items():
            ok = "yes" if row.get("ok") else "no"
            detail = str(row.get("detail", "")).replace("|", "\\|")
            add(f"| `{pid}` | {ok} | {detail} |")
        add("")

    advisory = report.get("advisory") or {}
    if advisory:
        add("## Advisory signals")
        add("")
        for key, block in advisory.items():
            if not isinstance(block, dict):
                continue
            sig = block.get("significant") or block.get("significant_insights") or block.get("ranked")
            if isinstance(sig, list):
                label = ", ".join(f"`{s}`" for s in sig[:8]) if sig else "none"
            else:
                label = str(sig) if sig is not None else "—"
            add(f"- **{key}**: {label}")
        add("")

    optional = report.get("optional") or {}
    if optional:
        add("## Optional branches")
        add("")
        for key, val in optional.items():
            if val is None:
                add(f"- `{key}`: skipped")
            elif isinstance(val, dict):
                add(f"- `{key}`: {val.get('summary', val)}")
            else:
                add(f"- `{key}`: {val}")
        add("")

    add("## Doctrine")
    add("")
    add(
        "C-Theory **plans**, kangaroo **executes**, agentflow **enforces**, "
        "everything else **advises**. Structural theorems are Tier I tautologies; "
        "insights and revelation probes are advisory unless a hard gate fails."
    )
    add("")
    return "\n".join(lines)
