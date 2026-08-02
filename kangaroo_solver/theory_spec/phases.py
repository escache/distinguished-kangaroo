"""Theory harness phase runners."""

from __future__ import annotations

import json
import subprocess
import sys
import time
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Literal

from kangaroo_solver.creative_theories import run_creative_theories
from kangaroo_solver.revelation_discovery import run_discovery
from kangaroo_solver.theory_spec.aggregate import aggregate_report
from kangaroo_solver.theory_spec.report import render_markdown
from kangaroo_solver.unimath_corpora import run_all as run_unimath_all

PhaseId = Literal[
    "math",
    "unimath",
    "revelation",
    "creative",
    "structural",
    "hunt_sim",
    "aggregate",
]

PHASE_ORDER: tuple[PhaseId, ...] = (
    "math",
    "unimath",
    "structural",
    "revelation",
    "creative",
    "hunt_sim",
    "aggregate",
)

FAST_PHASES: tuple[PhaseId, ...] = ("math", "unimath", "revelation", "creative", "aggregate")
FULL_PHASES: tuple[PhaseId, ...] = PHASE_ORDER


@dataclass
class PhaseResult:
    phase: str
    ok: bool
    detail: str = ""
    elapsed_s: float = 0.0
    artifacts: dict[str, str] = field(default_factory=dict)
    data: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        return asdict(self)


def _root() -> Path:
    return Path(__file__).resolve().parents[2]


def _run_subprocess(cmd: list[str], *, cwd: Path | None = None) -> tuple[int, str]:
    r = subprocess.run(
        cmd,
        cwd=cwd or _root(),
        capture_output=True,
        text=True,
    )
    out = (r.stdout or "") + (r.stderr or "")
    return r.returncode, out.strip()[-500:] if out else ""


def run_math(*, write: bool = True) -> PhaseResult:
    t0 = time.time()
    code, tail = _run_subprocess([sys.executable, "scripts/validate_ctheory_math.py"])
    return PhaseResult(
        phase="math",
        ok=code == 0,
        detail="ALL CHECKS PASSED" if code == 0 else tail or "math validation failed",
        elapsed_s=round(time.time() - t0, 2),
    )


def run_unimath(*, write: bool = True, out_dir: Path | None = None) -> PhaseResult:
    t0 = time.time()
    report = run_unimath_all()
    out = out_dir or _root() / "output"
    out.mkdir(parents=True, exist_ok=True)
    json_path = out / "unimath_corpora.json"
    if write:
        json_path.write_text(json.dumps(report, indent=2) + "\n")
    failed = [t["theorem"] for t in report["theorems"] if not t["ok"]]
    return PhaseResult(
        phase="unimath",
        ok=report["all_ok"],
        detail=f"{report['corpus_size']} keys; theorems ok={report['all_ok']}"
        + (f"; failed={failed}" if failed else ""),
        elapsed_s=round(time.time() - t0, 2),
        artifacts={"json": str(json_path)},
        data={"significant_insights": report.get("significant_insights") or []},
    )


def run_revelation(*, write: bool = True, out_dir: Path | None = None) -> PhaseResult:
    t0 = time.time()
    report = run_discovery()
    out = out_dir or _root() / "output"
    out.mkdir(parents=True, exist_ok=True)
    json_path = out / "revelation_discovery.json"
    if write:
        json_path.write_text(json.dumps(report, indent=2) + "\n")
    sig = report.get("significant") or []
    return PhaseResult(
        phase="revelation",
        ok=True,
        detail=f"probes={report.get('probes_run')} significant={sig or 'none'}",
        elapsed_s=round(time.time() - t0, 2),
        artifacts={"json": str(json_path)},
        data={"significant": sig},
    )


def run_creative(*, write: bool = True, out_dir: Path | None = None) -> PhaseResult:
    t0 = time.time()
    report = run_creative_theories()
    out = out_dir or _root() / "output"
    out.mkdir(parents=True, exist_ok=True)
    json_path = out / "creative_theories.json"
    if write:
        json_path.write_text(json.dumps(report, indent=2) + "\n")
    sig = report.get("significant") or []
    return PhaseResult(
        phase="creative",
        ok=True,
        detail=f"theories={report.get('theories_run')} significant={sig or 'none'}",
        elapsed_s=round(time.time() - t0, 2),
        artifacts={"json": str(json_path)},
        data={"significant": sig},
    )


def run_structural(*, write: bool = True) -> PhaseResult:
    t0 = time.time()
    code, tail = _run_subprocess([sys.executable, "backtest_ctheory.py"])
    return PhaseResult(
        phase="structural",
        ok=code == 0,
        detail=tail.splitlines()[-1] if tail else ("ok" if code == 0 else "backtest failed"),
        elapsed_s=round(time.time() - t0, 2),
        artifacts={"json": str(_root() / "output/ctheory_backtest.json")},
    )


def run_hunt_sim(*, write: bool = True) -> PhaseResult:
    t0 = time.time()
    code, tail = _run_subprocess([sys.executable, "backtest_hunt_pipeline.py"])
    return PhaseResult(
        phase="hunt_sim",
        ok=code == 0,
        detail=tail.splitlines()[-1] if tail else ("ok" if code == 0 else "hunt sim failed"),
        elapsed_s=round(time.time() - t0, 2),
        artifacts={"json": str(_root() / "output/ctheory_hunt_backtest.json")},
    )


def run_aggregate(
    phase_results: dict[str, PhaseResult],
    *,
    write: bool = True,
    out_dir: Path | None = None,
    puzzle: int = 135,
) -> PhaseResult:
    t0 = time.time()
    pr = {k: v.as_dict() for k, v in phase_results.items()}
    root = _root()
    out = out_dir or root / "output"
    art = None
    if out_dir:
        from kangaroo_solver.theory_spec.aggregate import DEFAULT_ARTIFACTS

        art = {
            k: str(out_dir / Path(v).name) if "/" in v else str(out_dir / v)
            for k, v in DEFAULT_ARTIFACTS.items()
            if k in ("unimath", "revelation", "creative")
        }
    report = aggregate_report(root=root, puzzle=puzzle, phase_results=pr, artifacts=art)
    out.mkdir(parents=True, exist_ok=True)
    json_path = out / "theory_spec_report.json"
    md_path = out / "theory_spec_report.md"
    if write:
        json_path.write_text(json.dumps(report, indent=2) + "\n")
        md_path.write_text(render_markdown(report) + "\n")
    return PhaseResult(
        phase="aggregate",
        ok=report["all_hard_gates_ok"],
        detail=f"hard_gates={report['hard_gates']}",
        elapsed_s=round(time.time() - t0, 2),
        artifacts={"json": str(json_path), "md": str(md_path)},
        data=report,
    )


_DISPATCH: dict[str, Any] = {
    "math": run_math,
    "unimath": run_unimath,
    "revelation": run_revelation,
    "creative": run_creative,
    "structural": run_structural,
    "hunt_sim": run_hunt_sim,
}


def run_phase(phase: str, *, write: bool = True, out_dir: Path | None = None, **kwargs: Any) -> PhaseResult:
    if phase == "aggregate":
        raise ValueError("use run_phases() or run_aggregate() with prior results")
    fn = _DISPATCH.get(phase)
    if fn is None:
        raise ValueError(f"unknown phase {phase!r}; choose from {list(_DISPATCH)}")
    if phase in ("unimath", "revelation", "creative"):
        return fn(write=write, out_dir=out_dir)
    return fn(write=write)


def run_phases(
    phases: tuple[str, ...] | None = None,
    *,
    write: bool = True,
    puzzle: int = 135,
    stop_on_hard_fail: bool = True,
    out_dir: Path | None = None,
) -> tuple[dict[str, PhaseResult], int]:
    """Run phases in order; return results and exit code (0 if all hard gates pass)."""
    order = phases or FAST_PHASES
    results: dict[str, PhaseResult] = {}
    kw = {"write": write, "out_dir": out_dir}
    for pid in order:
        if pid == "aggregate":
            continue
        res = run_phase(pid, **kw)
        results[pid] = res
        if stop_on_hard_fail and pid in ("math", "unimath", "structural") and not res.ok:
            break
    if "aggregate" in order:
        agg = run_aggregate(results, write=write, puzzle=puzzle, out_dir=out_dir)
        results["aggregate"] = agg
        return results, 0 if agg.ok else 1
    hard = ("math", "unimath", "structural")
    ok = all(results[k].ok for k in hard if k in results)
    return results, 0 if ok else 1
