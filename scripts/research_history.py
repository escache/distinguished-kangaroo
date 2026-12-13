#!/usr/bin/env python3
"""Mine conversation/artifact dates and apply historically dated research commits.

  python3 scripts/research_history.py mine
  python3 scripts/research_history.py notes-existing
  python3 scripts/research_history.py apply
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HISTORY = ROOT / "history"
TIMELINE = HISTORY / "timeline.jsonl"
FILE_VERSIONS = HISTORY / "file-versions.jsonl"
NOTES_DIR = HISTORY / "notes"
IMPORTED = HISTORY / "imported"

SKIP_PREFIX = (
    ".cursor/",
    "client/dist/",
    "client/node_modules/",
    "rust/target/",
    ".venv/",
    "venv/",
)
SKIP_SUFFIX = (".pyc", ".tsbuildinfo", ".log")
SKIP_NAMES = {".env"}

EXISTING_NOTES = {
    "b63a940": {
        "tried": "Audit puzzle 140 artifact interpretations (coordinate, transcription, 32-byte window).",
        "happened": "No private-key relation recovered. Artifacts were interpretations, not a key.",
        "thought": "Early #140 closeout thread: treat published artifacts as claims to test, not as hidden key material.",
    },
    "40d7576": {
        "tried": "Document abandoned session findings from OMP/agent reviews.",
        "happened": "Findings recorded; no hunt launched from them.",
        "thought": "Session debris is evidence of what was tried. It is not a remaining search reduction.",
    },
    "ba23273": {
        "tried": "Audit adjacent binary windows against puzzle 140.",
        "happened": "Windows did not yield a pubkey match.",
        "thought": "Binary-adjacent windows around metadata are a finite check. Negative result stands.",
    },
    "5812805": {
        "tried": "Fix Δ2 backtest calibration leak; add blind LOO and CPU banded D1 hunt.",
        "happened": "Self-leaking Δ2 '100% in top-16' dropped to 0/7 once the held-out key's own ratio was excluded.",
        "thought": "A quadruple must be known before a D1 kangaroo is cheaper than one full-interval kangaroo. Band hunts need a held-out Δ2 predictor.",
    },
    "467237e": {
        "tried": "Correct band-hunt success probability to be quadruple-aware; record in playbook.",
        "happened": "P accounting no longer treated an R2 hit as a solve.",
        "thought": "Wrong Δ2 moves R1; D1 windows for adjacent Δ2 are disjoint.",
    },
    "ffcc833": {
        "tried": "Parameterize batch-2: top-96 R2 and ratio D2 candidates.",
        "happened": "Slot list built; this is ranking, not a discarded remainder.",
        "thought": "FUSED ranking only changes visit order. Exhausting the list still costs Σ√w_i.",
    },
    "6ff976e": {
        "tried": "Shard band hunt across hosts with --start/--count and RunPod 4×4090 batch-2.",
        "happened": "Deploy path exists. Later batch-2 finished 56 shards / 2688 slots / 0 hits.",
        "thought": "Sharding does not change P_total. Recorded chance stayed ~1e-25.",
    },
    "50b2df7": {
        "tried": "Make band140 deploy jq-1.6 compatible and capture create_pod status.",
        "happened": "Deploy robustness only. No key.",
        "thought": "Last commit on master before the working-tree methods were versioned.",
    },
}

SESSION_EVENTS = [
    {
        "id": "2026-12-01-component-solver",
        "date": "2026-12-01T09:32:00-08:00",
        "method": "Cubic remainder digits, forced guesses, Z3 stage diagnostics",
        "tried": "Root-domain partition; 6391 forced component transfers; nested residual correction; ±256 repair; Z3 curve/hash/combined 1-bit diagnostics on 83 keys.",
        "happened": "Partition union is the full interval (0 keys removed). Forced guesses 0/6391. Correction worse than median baseline. Repair 0/3159349. Curve-only SAT 83/83; hash/combined SAT only index 1; decomposition did not change SAT/timeout.",
        "sources": [
            "codex:01a230f1-64f4-7193-aec3-f1cbaeb3e150",
            "grok:01a23134-1524-7b20-8558-91b737661b67",
        ],
        "import_from_home": True,
    },
    {
        "id": "2026-12-01-pubkey-kangaroo-bands",
        "date": "2026-12-01T11:00:00-08:00",
        "method": "FUSED R2 probe then complement kangaroo on known pubkeys",
        "tried": "Use C-Theory data to change kangaroo on puzzle 140's known public key: one merged FUSED±0.5% interval, then complements. Holdout on #135.",
        "happened": "Probe is 0.391× a full #140 kangaroo and covers 15.3% of the interval. Exhausting probe+complements is 1.656×. Expected 0.90× if N>=90 fused ±0.5% hit-rate 6/10 holds. #135 true R2 sat in the probe. D1 slots were not used.",
        "sources": [
            "grok:01a23134-1524-7b20-8558-91b737661b67",
        ],
        "paths": [
            "kangaroo_solver/export.py",
            "kangaroo_solver/pubkey_kangaroo_plan.py",
            "research/ctheory/export_pubkey_kangaroo_bands.py",
            "solve.py",
            "tests/test_pubkey_kangaroo_plan.py",
            "output/pubkey_kangaroo_140/01_probe.txt",
            "output/pubkey_kangaroo_140/02_complement_low.txt",
            "output/pubkey_kangaroo_140/03_complement_high.txt",
            "output/pubkey_kangaroo_140/plan.json",
        ],
    },
]

HOME_IMPORT = [
    "diagnose_constraint_stages.py",
    "component_decomposition.py",
    "symbolic_bitcoin_verifier.py",
    "root_domain_check.py",
    "root_domain_results.json",
    "stage_diagnostics_contract.json",
    "forced_component_contract.json",
    "bounded_repair_contract.json",
    "nested_error_correction_contract.json",
    "symbolic_verifier_contract.json",
    "all_known_audit_contract.json",
    "component_audit_contract.json",
    "component_prediction_contract.json",
    "all_data_prediction_contract.json",
    "stratified_signal_contract.json",
    "stronger_path_audit_contract.json",
    "stage-diagnostics-001/results.json",
    "stage-diagnostics-001/manifest.json",
    "stage-diagnostics-001/progress.jsonl",
    "forced-components-001/summary.json",
    "forced-components-001/manifest.json",
    "bounded-repair-001/results.json",
    "bounded-repair-001/manifest.json",
    "nested-error-correction-001/results.json",
    "symbolic-verifier-001/results.json",
    "all-known-audit-001/summary.json",
    "component-audit-001/results.json",
    "component-prediction-001/results.json",
    "all-data-prediction-001/results.json",
    "stratified-signal-001/results.json",
    "stronger-path-audit-001/results.json",
]


def git(*args: str, env: dict | None = None, check: bool = True) -> subprocess.CompletedProcess:
    e = os.environ.copy()
    if env:
        e.update(env)
    return subprocess.run(
        ["git", *args],
        cwd=ROOT,
        env=e,
        check=check,
        text=True,
        capture_output=True,
    )


def skip_path(rel: str) -> bool:
    if rel in SKIP_NAMES or Path(rel).name in SKIP_NAMES:
        return True
    if any(rel.startswith(p) for p in SKIP_PREFIX):
        return True
    if rel.endswith(SKIP_SUFFIX):
        return True
    return False


def iso_from_ts(ts: float) -> str:
    return datetime.fromtimestamp(ts).astimezone().isoformat()


def import_home_experiments() -> list[str]:
    dest = IMPORTED / "2026-12-01-component-solver"
    dest.mkdir(parents=True, exist_ok=True)
    copied = []
    home = Path("/home/arialmohan")
    for rel in HOME_IMPORT:
        src = home / rel
        if not src.is_file():
            continue
        target = dest / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(src.read_bytes())
        copied.append(str(target.relative_to(ROOT)))
    (dest / "README.md").write_text(
        "# 2026-12-01 component solver\n\n"
        "Imported from `/home/arialmohan` after Codex session "
        "`01a230f1-64f4-7193-aec3-f1cbaeb3e150` and Grok session "
        "`01a23134-1524-7b20-8558-91b737661b67`.\n\n"
        "Guess lists and ±256 windows were not copied (regenerable, multi-MB). "
        "Summaries and result JSON are the record of what was tried.\n"
    )
    copied.append(str((dest / "README.md").relative_to(ROOT)))
    return copied


def mine_untracked_days() -> list[dict]:
    proc = git("status", "--porcelain", "-u", check=True)
    by_day: dict[str, list[str]] = defaultdict(list)
    dates: dict[str, float] = {}
    for line in proc.stdout.splitlines():
        rel = line[3:]
        if rel.startswith('"'):
            continue
        if skip_path(rel):
            continue
        path = ROOT / rel
        if not path.is_file():
            continue
        ts = path.stat().st_mtime
        day = datetime.fromtimestamp(ts).date().isoformat()
        by_day[day].append(rel)
        dates[day] = min(ts, dates.get(day, ts))
    events = []
    for day in sorted(by_day):
        if day == "2026-08-16":
            method = "Working-tree snapshot import"
            tried = "Record the distinguished-kangaroo tree that shares a uniform 2026-08-16 mtime (bulk copy)."
            happened = "Snapshot only. Per-file authorship inside this blob is not recoverable from git."
        else:
            method = f"Working-tree files dated {day}"
            tried = "Commit files whose current mtime falls on this day, as the next recoverable version after the Aug 16 snapshot."
            happened = "Filesystem mtime used as commit date. Conversation notes overlay this when present."
        events.append(
            {
                "id": f"mtime-{day}",
                "date": iso_from_ts(dates[day]),
                "method": method,
                "tried": tried,
                "happened": happened,
                "sources": ["filesystem-mtime"],
                "paths": sorted(by_day[day]),
            }
        )
    return events


def mine_conversations() -> list[dict]:
    events = []
    grok_root = Path("/home/arialmohan/.grok/sessions")
    if grok_root.exists():
        for summary in grok_root.rglob("summary.json"):
            try:
                data = json.loads(summary.read_text())
            except Exception:
                continue
            title = data.get("generated_title") or ""
            blob = (title + " " + (data.get("session_summary") or "")).lower()
            if not any(k in blob for k in ("bitcoin", "puzzle", "kangaroo", "ctheory", "c-theory")):
                continue
            events.append(
                {
                    "id": f"grok-{summary.parent.name}",
                    "date": data.get("created_at") or data.get("updated_at"),
                    "method": title or "Grok bitcoin session",
                    "tried": (data.get("session_summary") or "")[:400],
                    "happened": (data.get("last_turn_summary") or "")[:400],
                    "sources": [f"grok:{summary.parent.name}"],
                    "paths": [],
                    "kind": "conversation",
                }
            )
    atlas = Path("/home/arialmohan/workspace/projects/conversation-atlas/public/data/conversations.tsv")
    if atlas.exists():
        catalog = HISTORY / "conversation-catalog.tsv"
        HISTORY.mkdir(parents=True, exist_ok=True)
        catalog.write_bytes(atlas.read_bytes())
        events.append(
            {
                "id": "conversation-atlas-catalog",
                "date": iso_from_ts(atlas.stat().st_mtime),
                "method": "ChatGPT/Grok conversation catalog",
                "tried": "Keep a dated index of 4217 atlas rows so later commits can point at conversation ids.",
                "happened": "Catalog copied into history/. Individual chats are not one commit each.",
                "sources": ["conversation-atlas/public/data/conversations.tsv"],
                "paths": ["history/conversation-catalog.tsv"],
            }
        )
    return events


def write_timeline() -> None:
    HISTORY.mkdir(parents=True, exist_ok=True)
    imported = import_home_experiments()
    session = []
    for ev in SESSION_EVENTS:
        item = dict(ev)
        if item.pop("import_from_home", False):
            item["paths"] = imported
        session.append(item)
    events = session + mine_untracked_days() + mine_conversations()
    # Keep file-bearing events first in the applied stream; conversations without
    # paths stay as notes catalog.
    with TIMELINE.open("w") as fh:
        for ev in events:
            fh.write(json.dumps(ev) + "\n")
    print(f"wrote {len(events)} events to {TIMELINE.relative_to(ROOT)}")


def commit_message(ev: dict) -> str:
    sources = ", ".join(ev.get("sources") or [])
    return (
        f"{ev['method']}\n\n"
        f"Tried: {ev.get('tried')}\n\n"
        f"Happened: {ev.get('happened')}\n\n"
        f"Event-Id: {ev['id']}\n"
        f"Sources: {sources}\n"
    )


def already_committed_ids() -> set[str]:
    proc = git("log", "--format=%B", check=False)
    return set(re.findall(r"^Event-Id: (\S+)", proc.stdout, re.M))


def apply_events() -> None:
    if not TIMELINE.exists():
        write_timeline()
    done = already_committed_ids()
    versions = []
    if FILE_VERSIONS.exists():
        versions = [json.loads(x) for x in FILE_VERSIONS.read_text().splitlines() if x.strip()]
    events = [json.loads(line) for line in TIMELINE.read_text().splitlines() if line.strip()]
    events.sort(key=lambda e: e.get("date") or "")
    for ev in events:
        paths = [p for p in ev.get("paths") or [] if (ROOT / p).is_file() and not skip_path(p)]
        if not paths:
            continue
        if ev["id"] in done:
            continue
        for i in range(0, len(paths), 80):
            git("add", "--", *paths[i : i + 80], check=False)
        staged = git("diff", "--cached", "--name-only").stdout.splitlines()
        if not staged:
            git("reset", "HEAD", check=False)
            continue
        msg_path = NOTES_DIR / f"{ev['id']}.commit.txt"
        NOTES_DIR.mkdir(parents=True, exist_ok=True)
        msg_path.write_text(commit_message(ev))
        date = ev["date"]
        env = {
            "GIT_AUTHOR_DATE": date,
            "GIT_COMMITTER_DATE": date,
        }
        git("commit", "-F", str(msg_path), env=env)
        sha = git("rev-parse", "HEAD").stdout.strip()
        note = (
            f"{ev.get('tried')}\n\nResult: {ev.get('happened')}\n\n"
            f"Sources: {', '.join(ev.get('sources') or [])}\n"
        )
        git("notes", "--ref=research", "add", "-m", note, sha, check=False)
        for p in staged:
            blob = git("rev-parse", f"HEAD:{p}").stdout.strip()
            versions.append(
                {
                    "path": p,
                    "blob": blob,
                    "commit": sha,
                    "date": date,
                    "event": ev["id"],
                    "method": ev["method"],
                    "happened": ev.get("happened"),
                }
            )
        print(f"committed {sha[:8]} {date} {ev['id']} ({len(staged)} files)")
    FILE_VERSIONS.write_text("".join(json.dumps(v) + "\n" for v in versions))
    if FILE_VERSIONS not in [Path(p) for p in git("ls-files", "history/file-versions.jsonl").stdout.split()]:
        git("add", "--", str(FILE_VERSIONS.relative_to(ROOT)))
        staged = git("diff", "--cached", "--name-only").stdout.splitlines()
        if staged:
            now = datetime.now().astimezone().isoformat()
            env = {"GIT_AUTHOR_DATE": now, "GIT_COMMITTER_DATE": now}
            (NOTES_DIR / "file-versions.commit.txt").write_text(
                "Index file versions to commits\n\n"
                "Tried: Attach path/blob/commit notes for reconstructed history.\n\n"
                "Happened: history/file-versions.jsonl updated.\n\n"
                "Event-Id: file-versions-index\n"
            )
            git("commit", "-F", str(NOTES_DIR / "file-versions.commit.txt"), env=env)


def notes_existing() -> None:
    NOTES_DIR.mkdir(parents=True, exist_ok=True)
    for short, body in EXISTING_NOTES.items():
        proc = git("rev-parse", short, check=False)
        if proc.returncode != 0:
            print("missing", short)
            continue
        sha = proc.stdout.strip()
        note = f"Tried: {body['tried']}\n\nHappened: {body['happened']}\n\nThought: {body['thought']}\n"
        existing = git("notes", "--ref=research", "show", sha, check=False)
        if existing.returncode == 0:
            print("note exists", short)
            continue
        git("notes", "--ref=research", "add", "-m", note, sha)
        print("noted", short, sha[:8])


def main() -> int:
    if len(sys.argv) < 2 or sys.argv[1] not in {"mine", "apply", "notes-existing"}:
        print(__doc__)
        return 2
    cmd = sys.argv[1]
    if cmd == "mine":
        write_timeline()
    elif cmd == "notes-existing":
        notes_existing()
    elif cmd == "apply":
        if not TIMELINE.exists():
            write_timeline()
        apply_events()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
