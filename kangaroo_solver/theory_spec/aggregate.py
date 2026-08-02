"""Merge theory harness phase artifacts into one report."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

DEFAULT_ARTIFACTS: dict[str, str] = {
    "unimath": "output/unimath_corpora.json",
    "revelation": "output/revelation_discovery.json",
    "creative": "output/creative_theories.json",
    "backtest": "output/ctheory_backtest.json",
    "hunt_pipeline": "output/ctheory_hunt_backtest.json",
    "seed_crack": "output/time_will_tell_seed_crack.json",
    "gpu_manifest": "output/ctheory_hunt_manifests/narrow_96slot_manifest.json",
    "gpu_gate": "output/tier_iii_deny_list.md",
}


def load_artifact(path: Path | str) -> dict[str, Any] | None:
    p = Path(path)
    if not p.is_file():
        return None
    return json.loads(p.read_text())


def aggregate_report(
    *,
    root: Path | None = None,
    puzzle: int = 135,
    phase_results: dict[str, dict[str, Any]] | None = None,
    artifacts: dict[str, str] | None = None,
) -> dict[str, Any]:
    """Build unified theory spec report from phase results and on-disk JSON."""
    root = root or Path(".")
    paths = {**DEFAULT_ARTIFACTS, **(artifacts or {})}
    phase_results = phase_results or {}

    def _load(key: str) -> dict[str, Any] | None:
        rel = paths.get(key)
        if not rel:
            return None
        p = Path(rel)
        if not p.is_absolute():
            p = root / p
        return load_artifact(p)

    unimath = _load("unimath")
    revelation = _load("revelation")
    creative = _load("creative")
    backtest = _load("backtest")
    hunt = _load("hunt_pipeline")
    seed = _load("seed_crack")
    manifest = _load("gpu_manifest")

    corpus_size = (
        (unimath or {}).get("corpus_size")
        or (revelation or {}).get("corpus_size")
        or (creative or {}).get("corpus_size")
    )

    hard_gates: dict[str, bool] = {}
    if "math" in phase_results:
        hard_gates["validate_math"] = bool(phase_results["math"].get("ok"))
    if unimath is not None:
        hard_gates["unimath_theorems"] = bool(unimath.get("all_ok"))
    elif "unimath" in phase_results:
        hard_gates["unimath_theorems"] = bool(phase_results["unimath"].get("ok"))
    if "structural" in phase_results:
        hard_gates["backtest_structural"] = bool(phase_results["structural"].get("ok"))

    advisory: dict[str, Any] = {}
    if unimath:
        advisory["unimath_insights"] = {
            "significant_insights": unimath.get("significant_insights") or [],
            "count": len(unimath.get("insights") or []),
        }
    if revelation:
        advisory["revelation"] = {
            "significant": revelation.get("significant") or [],
            "catalog_size": revelation.get("catalog_size"),
            "probes_run": revelation.get("probes_run"),
        }
    if creative:
        advisory["creative"] = {
            "significant": creative.get("significant") or [],
            "theories_run": creative.get("theories_run"),
        }

    optional: dict[str, Any] = {}
    if hunt:
        optional["hunt_pipeline"] = {
            "summary": f"blind_delta2_hit_rate={hunt.get('blind_delta2_hit_rate')}",
        }
    if seed:
        optional["seed_crack"] = {
            "summary": f"hits={len(seed.get('hits') or [])} seeds_swept={seed.get('stats', {}).get('seeds_swept')}",
        }
    if manifest:
        td = manifest.get("tier_discipline") or {}
        optional["gpu_manifest"] = {
            "summary": f"slots={manifest.get('count')} tier_ok={td.get('ok')}",
            "path": paths["gpu_manifest"],
        }

    phases_out = {
        pid: {
            "ok": row.get("ok"),
            "detail": row.get("detail", ""),
            "elapsed_s": row.get("elapsed_s"),
        }
        for pid, row in phase_results.items()
    }

    all_hard = all(hard_gates.values()) if hard_gates else False

    return {
        "puzzle": puzzle,
        "corpus_size": corpus_size,
        "hard_gates": hard_gates,
        "all_hard_gates_ok": all_hard,
        "phases": phases_out,
        "advisory": advisory,
        "optional": optional,
        "artifacts": {k: str(root / v) for k, v in paths.items() if (root / v).is_file()},
        "backtest_summary": {
            "keys": (backtest or {}).get("keys_tested"),
            "loo_r2_1pct": ((backtest or {}).get("loo_r2") or {}).get("in_1pct_window_rate"),
        }
        if backtest
        else None,
    }
