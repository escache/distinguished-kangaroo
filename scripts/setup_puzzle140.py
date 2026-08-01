#!/usr/bin/env python3
"""
Generate puzzle #140 hunt playbook, diagram hub, and optional GPU export.

  python3 scripts/setup_puzzle140.py              # playbook + summary JSON
  python3 scripts/setup_puzzle140.py --export anchor
  python3 scripts/setup_puzzle140.py --export narrow --gpus 8
"""

from __future__ import annotations

import argparse
import json
import math
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))

from kangaroo_solver.ctheory import d1_kangaroo_required_ops, kangaroo_ops  # noqa: E402
from kangaroo_solver.gpu_cost import PLAYBOOK_COMPLETION_FACTOR, estimate_batch  # noqa: E402
from kangaroo_solver.hunt_plan import calibration_summary  # noqa: E402
from kangaroo_solver.research import two_phase_narrow_r2  # noqa: E402
from kangaroo_solver.wrapped_export import (  # noqa: E402
    build_anchor_slots,
    build_minimal_slots,
    build_narrow_slots,
)

PUZZLE = 140
PLAYBOOK = REPO / "output" / "puzzle140_playbook.md"
DIAGRAMS = REPO / "docs" / "puzzle140" / "README.md"
SUMMARY_JSON = REPO / "output" / "puzzle140_calibration.json"


def _slot_ops_bits(r1: int) -> float:
    return round(math.log2(d1_kangaroo_required_ops(r1)), 2)


def _mermaid_hierarchy() -> str:
    return """```mermaid
flowchart TB
    subgraph tier1 ["Tier I — proven (82/82 solved keys)"]
        K["k = R₁³ + C₁·R₁² + D₁"]
        R1["R₁ = R₂³ + C₂·R₂² + Δ₂"]
        ANCH["S₃…S₈ = floor(2^((N−1)/3^L))"]
    end
    subgraph tier2 ["Tier II — heuristic (your bet)"]
        FUSED["FUSED R₂ prediction"]
        GAP5["gap5: R₂(N−5)² / R₂(N−10)"]
        D1B["D₁ band from #105–#135 solved ratios"]
    end
    subgraph tier3 ["Tier III — falsified"]
        WCT["Wrapped CT at N≥105"]
        TR["TRAILING_138 = k (false)"]
        LOW["LOW71 truncation"]
    end
    K --> R1 --> ANCH
    FUSED --> GAP5
```"""


def _mermaid_phases() -> str:
    return """```mermaid
flowchart LR
    P0["Phase 0<br/>S₃,S₄ anchors<br/>FREE"]
    P1["Phase 1<br/>R₂ candidates<br/>~3.5k lattice"]
    P2["Phase 2<br/>Δ₂ hints<br/>~59M ops"]
    P3["Phase 3<br/>D1 kangaroo<br/>~2^49 / slot"]
    P0 --> P1 --> P2 --> P3
```"""


def _mermaid_slot(s: dict) -> str:
    return f"""```mermaid
flowchart LR
    R2["R₂ = {s['r2']:,}"]
    C2["C₂ = {s['c2']}"]
    D2["Δ₂ = {s['delta2']:,}"]
    R1["R₁ = {s['r1']:,}"]
    C1["C₁ = {s['c1']}"]
    D1["D₁ ∈ [0, R₁²)<br/>~2^{_slot_ops_bits(s['r1'])} ops"]
    R2 --> R1
    C2 --> R1
    D2 --> R1
    R1 --> D1
    C1 --> D1
```"""


def _mermaid_gpu(gpus: int, batches: int) -> str:
    return f"""```mermaid
flowchart TB
    MAN["manifest.json<br/>N GPU configs"]
    subgraph farm ["{gpus}× GPU parallel"]
        G0["GPU 0<br/>slot i"]
        G1["GPU 1<br/>slot i+1"]
        GN["GPU {gpus - 1}<br/>slot i+{gpus - 1}"]
    end
  BATCH["{batches} sequential batches<br/>for 96-slot tier"]
    MAN --> G0 & G1 & GN
    G0 & G1 & GN --> BATCH
    BATCH --> RES["RESULTS.TXT → recover_k_from_d1.py"]
```"""


def _mermaid_escalation() -> str:
    return """```mermaid
flowchart TD
    START([Ingest k135 key]) --> CAL[Recalibrate gap5]
    CAL --> A["anchor tier<br/>3 slots"]
    A -->|HIT| WIN([Verify + spend])
    A -->|miss| N["narrow 96 slots<br/>two_phase R₂ + D1"]
    N -->|HIT| WIN
    N -->|miss| P2["D1 phase 2 tails"]
    P2 -->|HIT| WIN
    P2 -->|miss| L["lattice top-200<br/>1522 two_phase R₂"]
    L -->|HIT| WIN
    L -->|miss| W["wide ±5%<br/>reassess theory"]
```"""


def _mermaid_recovery() -> str:
    return """```mermaid
sequenceDiagram
    participant GPU as RCKangaroo GPU
    participant RES as RESULTS.TXT
    participant REC as recover_k_from_d1.py
    participant VER as verify_solution.py
    GPU->>RES: D1 scalar hit
    RES->>REC: parse D1 + slot R₁,C₁ from manifest
    REC->>REC: k = R₁³ + C₁·R₁² + D₁
    REC->>VER: check pubkey + range
```"""


def _mermaid_repo() -> str:
    return """```mermaid
flowchart TB
    subgraph data ["Data"]
        CSV["data/puzzle_targets.csv"]
        K135["k135 private key"]
    end
    subgraph math ["kangaroo_solver/"]
        CT["ctheory.py"]
        HP["hunt_plan.py"]
        WE["wrapped_export.py"]
    end
    subgraph cli ["CLI"]
        SETUP["scripts/setup_puzzle140.py"]
        EXP["export_ctheory_gpu_d1.py"]
        REC["scripts/recover_k_from_d1.py"]
    end
    subgraph gpu ["GPU"]
        VUL["vultr/run_puzzle140_hunt.sh"]
        RC["RCKangaroo / PSCKangaroo"]
    end
    CSV --> CT
    K135 --> HP
    HP --> WE
    SETUP --> EXP
    EXP --> VUL --> RC
    RC --> REC
```"""


def render_playbook(cal: dict, *, gpus: int = 8) -> str:
    minimal = build_minimal_slots(PUZZLE, fused_first=True)[0]
    anchors = build_anchor_slots(PUZZLE)
    narrow = build_narrow_slots(PUZZLE, max_slots=96)
    tp_count = len(two_phase_narrow_r2(PUZZLE))
    classical_bits = cal["classical_ops_bits"]
    min_ops = _slot_ops_bits(minimal["r1"])

    est_anchor = estimate_batch(
        [s["r1"] for s in anchors], num_gpus=gpus, completion_factor=PLAYBOOK_COMPLETION_FACTOR,
    )
    est_narrow = estimate_batch(
        [s["r1"] for s in narrow], num_gpus=gpus, completion_factor=PLAYBOOK_COMPLETION_FACTOR,
    )
    batches = math.ceil(len(narrow) / gpus)

    anchor_rows = "\n".join(
        f"| {i + 1} | {s['r2_label']} | {s['r2']:,} | {s['delta2']:,} | 2^{_slot_ops_bits(s['r1'])} |"
        for i, s in enumerate(anchors)
    )

    k135_status = (
        "✓ loaded — gap5 active"
        if cal["puzzle135_key_loaded"]
        else "✗ **missing** — add k135 to `data/puzzle_targets.csv` before anchor hunt"
    )

    ts = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")

    return f"""# Puzzle #140 — C-Theory hunt playbook

> Generated by `scripts/setup_puzzle140.py` at {ts}.  
> Diagram hub: [`docs/puzzle140/README.md`](../docs/puzzle140/README.md)

## Target

| Field | Value |
|-------|-------|
| Puzzle | **#140** |
| Prize | **14.0 BTC** |
| Address | `{cal['address']}` |
| Pubkey | `{cal['pubkey']}` |
| Range | `{cal['range_min_hex']}` .. `{cal['range_max_hex']}` |
| Classical kangaroo | ~2^{classical_bits} ops (**not viable**) |
| C-Theory D1 / slot | ~2^{min_ops} ops (**~2^{classical_bits - min_ops:.0f}× faster**) |

## Post-#135 calibration

| Signal | Value |
|--------|-------|
| #135 key in DB | {k135_status} |
| S₃ anchor | **{cal['s3']}** |
| S₄ anchor | **{cal['s4']}** |
| FUSED R₂ | **{cal['fused_r2']:,.1f}** |
| gap5 seq | {cal['gap5_seq'] or 'n/a until k135 loaded'} |
| gap15 | {f"{cal['gap15_r2']:,.1f}" if cal['gap15_r2'] else 'n/a'} |
| linreg | {cal['linreg_r2']:,.1f} |
| Full R₂ lattice | {cal['lattice_count']:,} values ({cal['lattice_min']:,}..{cal['lattice_max']:,}) |
| two_phase narrow pool | {tp_count:,} R₂ |
| R₂ window (focus @ N≥140) | **±{cal['default_r2_pct_focus'] * 100:.0f}%** |

---

## Diagram 1 — C-Theory confidence tiers

{_mermaid_hierarchy()}

---

## Diagram 2 — Phase pipeline

{_mermaid_phases()}

---

## Diagram 3 — One slot (minimal FUSED)

{_mermaid_slot(minimal)}

---

## Diagram 4 — Anchor tier (3 slots)

| # | Model | R₂ | Δ₂ | D1 ops |
|---|-------|-----|-----|--------|
{anchor_rows}

**{gpus}× GPU conservative wall (anchor):** ~{est_anchor['wall_days']:.1f} days total  
(ops≈2^{est_anchor['ops_bits_per_slot']} per slot)

---

## Diagram 5 — GPU farm layout

{_mermaid_gpu(gpus, batches)}

**{gpus}× GPU conservative wall (narrow 96):** ~{est_narrow['wall_days']:.1f} days  
({batches} batches × ~{est_narrow['wall_hours'] / batches:.1f} h/batch)

---

## Diagram 6 — Escalation ladder

{_mermaid_escalation()}

| Phase | Command | Slots |
|-------|---------|-------|
| **0** | Add k135 to `data/puzzle_targets.csv` | — |
| **1** | `python3 scripts/setup_puzzle140.py --export anchor --gpus {gpus}` | 3 |
| **2** | `python3 export_ctheory_gpu_d1.py --puzzle 140 --tier narrow --d1-preset two_phase_high_n` | 96 |
| **3** | Same with `--d1-phase 2` | tails |
| **4** | `--tier lattice --max-slots 200` | 200 |

---

## Diagram 7 — Key recovery

{_mermaid_recovery()}

```bash
python3 scripts/recover_k_from_d1.py --puzzle 140 --manifest output/ctheory_gpu_d1_p140/manifest.json -f vendor/RCKangaroo/RESULTS.TXT
python3 vultr/verify_solution.py output/SOLVED.txt
```

---

## Diagram 8 — Repository layout

{_mermaid_repo()}

---

## Quick start

```bash
# One-shot: calibrate + anchor export (3 slots) — default target is #140
python3 scripts/run_puzzle140.py

# 24-GPU hunt
python3 scripts/run_puzzle140.py anchor --run --gpus 24

# Widen on miss (~27 h wall on 24×4090)
python3 scripts/run_puzzle140.py narrow --gpus 24 --run
```

Manual steps:

```bash
python3 scripts/setup_puzzle140.py
python3 scripts/compose_gpu_hunt_stack.py --puzzle 140 --tier anchor
PUZZLE=140 NUM_GPUS=24 bash vultr/run_puzzle140_hunt.sh
```

## Do not use

- Classical full-range kangaroo (~2^{classical_bits})
- TRAILING_138 anchors ( #135-only metadata )
- Wrapped CT (falsified N≥105)
- CPU-only hunt (<0.001% of one D1 slot)
"""


def render_diagram_hub(cal: dict) -> str:
    return f"""# Puzzle #140 — diagram hub

Live calibration: [`output/puzzle140_calibration.json`](../output/puzzle140_calibration.json)  
Full playbook: [`output/puzzle140_playbook.md`](../output/puzzle140_playbook.md)

## Index

| # | Diagram | Section |
|---|---------|---------|
| 1 | Confidence tiers (I / II / III) | playbook § Diagram 1 |
| 2 | Phase 0→3 pipeline | playbook § Diagram 2 |
| 3 | Single slot anatomy | playbook § Diagram 3 |
| 4 | Anchor tier table | playbook § Diagram 4 |
| 5 | GPU parallel layout | playbook § Diagram 5 |
| 6 | Escalation decision tree | playbook § Diagram 6 |
| 7 | D1 → k recovery sequence | playbook § Diagram 7 |
| 8 | Repo / tooling map | playbook § Diagram 8 |

## Regenerate

```bash
python3 scripts/setup_puzzle140.py
```

## ASCII overview

```
 Bitcoin Puzzle #140  [2^139 .. 2^140)
        │
        ▼
 ┌────────────────── C-Theory ──────────────────┐
 │ Phase 0: S₃={cal['s3']}, S₄={cal['s4']}      │
 │ Phase 1: R₂ ≈ {cal['fused_r2']:,.0f} (FUSED) │
 │ Phase 2: Δ₂ hints (needs k135 calibration)   │
 │ Phase 3: D1 kangaroo ~2^49 ops/slot          │
 └──────────────────────────────────────────────┘
        │
        ▼
 8× A100 ──► RCKangaroo ──► D1 ──► k140
```
"""


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--export", choices=("anchor", "narrow", "minimal"), help="Also run GPU D1 export")
    ap.add_argument("--gpus", type=int, default=8)
    ap.add_argument("--d1-preset", default="two_phase_high_n")
    args = ap.parse_args()

    cal = calibration_summary(PUZZLE)
    PLAYBOOK.parent.mkdir(parents=True, exist_ok=True)
    DIAGRAMS.parent.mkdir(parents=True, exist_ok=True)

    playbook = render_playbook(cal, gpus=args.gpus)
    PLAYBOOK.write_text(playbook)
    DIAGRAMS.write_text(render_diagram_hub(cal))
    SUMMARY_JSON.write_text(json.dumps(cal, indent=2))

    print(f"Wrote {PLAYBOOK}")
    print(f"Wrote {DIAGRAMS}")
    print(f"Wrote {SUMMARY_JSON}")

    factsheet = subprocess.run(
        [sys.executable, str(REPO / "scripts" / "generate_puzzle140_factsheet.py"), "--gpus", str(args.gpus)],
        capture_output=True,
        text=True,
    )
    if factsheet.returncode == 0:
        print(factsheet.stdout.strip())
    else:
        print("Fact sheet generation failed:", factsheet.stderr, file=sys.stderr)

    if args.export:
        tier = args.export
        out = REPO / f"output/ctheory_gpu_d1_p{PUZZLE}"
        preset = args.d1_preset if tier != "minimal" else "high_n_minmax"
        pwsk = 500_000 if tier == "anchor" else (10_000_000 if tier == "narrow" else None)
        cmd = [
            sys.executable,
            str(REPO / "scripts/compose_gpu_hunt_stack.py"),
            "--puzzle", str(PUZZLE),
            "--tier", tier,
            "--d1-preset", preset,
            "-o", str(out),
        ]
        if pwsk is not None:
            cmd += ["--pwsk-budget", str(pwsk)]
        print("Running:", " ".join(cmd))
        return subprocess.call(cmd)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
