#!/usr/bin/env python3
"""Unified CLI for running RCKangaroo / PSCKangaroo GPU solver jobs."""

from __future__ import annotations

import argparse
import math
import os
import re
import subprocess
import sys
import time
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path
from typing import Iterable


def detect_repo() -> Path:
    """Return the project/package root.

    If this script is in a ``vultr/`` directory, the root is its parent.
    Otherwise the root is the directory containing this script (package layout).
    """
    script = Path(__file__).resolve()
    if script.parent.name == "vultr":
        return script.parent.parent
    return script.parent


REPO = detect_repo()
VENV_DIR = REPO / ".venv"
BIN_DIR = REPO / "bin"
VENDOR_DIR = REPO / "vendor"
OUTPUT_DIR = REPO / "output"
VULTR_DIR = REPO / "vultr"
SCRIPTS_DIR = REPO / "scripts"


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def log(msg: str) -> None:
    print(f"[{time.strftime('%H:%M:%S')}] {msg}", flush=True)


def sh(cmd: list[str] | str, cwd: Path | None = None, check: bool = True, capture: bool = False) -> str:
    """Run a shell command."""
    kwargs = {"cwd": cwd, "check": check}
    if capture:
        kwargs["capture_output"] = True
        kwargs["text"] = True
    return subprocess.run(cmd, shell=isinstance(cmd, str), **kwargs).stdout or ""


def venv_python() -> Path:
    return VENV_DIR / "bin" / "python"


def ensure_venv() -> None:
    if not VENV_DIR.exists():
        log(f"Creating Python venv at {VENV_DIR}")
        sh([sys.executable, "-m", "venv", str(VENV_DIR)])
    req = VULTR_DIR / "requirements-gpu.txt"
    if not req.exists():
        req = REPO / "vultr" / "requirements-gpu.txt" if REPO.name == "cloud-gpu-solver" else REPO / "vultr" / "requirements-gpu.txt"
    log("Installing/upgrading Python runtime deps")
    sh([str(venv_python()), "-m", "pip", "install", "-q", "--upgrade", "pip"])
    sh([str(venv_python()), "-m", "pip", "install", "-q", "-r", str(req)])


def solver_dir(solver: str) -> Path:
    """Directory where the solver writes RESULTS.TXT."""
    name = {"psckangaroo": "PSCKangaroo", "rckangaroo": "RCKangaroo"}.get(solver, solver)
    return VENDOR_DIR / name


def solver_setup_script(solver: str) -> Path:
    script = f"setup_{solver}_local.sh"
    return SCRIPTS_DIR / script


def ensure_solver(solver: str, gpu_arch: str | None = None) -> None:
    """Build the selected solver if it is not on PATH."""
    if (BIN_DIR / solver).exists() or sh(["which", solver], check=False, capture=True).strip():
        log(f"{solver} already available")
        return
    script = solver_setup_script(solver)
    if not script.exists():
        log(f"ERROR: setup script not found: {script}")
        sys.exit(1)
    env = os.environ.copy()
    env["REPO"] = str(REPO)
    env["PSC_DIR"] = str(VENDOR_DIR / "PSCKangaroo")
    env["RC_DIR"] = str(VENDOR_DIR / "RCKangaroo")
    if gpu_arch:
        env["GPU_ARCH"] = gpu_arch
    log(f"Building {solver} ...")
    sh(["bash", str(script)], cwd=REPO, check=True)


def parse_config(path: Path) -> tuple[int, int, str] | None:
    text = path.read_text().strip()
    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
    if len(lines) < 3:
        return None
    try:
        lo = int(lines[0], 16)
        hi = int(lines[1], 16)
    except ValueError:
        return None
    return lo, hi, lines[2]


def bit_range(lo: int, hi: int) -> int:
    width = hi - lo + 1
    if width <= 1:
        return 1
    return max(32, min(170, int(math.ceil(math.log2(width)))))


def find_results(solver: str) -> Path | None:
    dirs = [solver_dir(solver), REPO, Path(f"/root/{solver_dir(solver).name}")]
    for d in dirs:
        candidate = d / "RESULTS.TXT"
        try:
            if candidate.exists():
                return candidate
        except OSError:
            continue
    return None


def recover_or_verify(results: Path, solved: Path | None = None) -> bool:
    """Try D1 recovery for puzzle #135, otherwise just copy the result."""
    solved = solved or (OUTPUT_DIR / "SOLVED.txt")
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    recover = SCRIPTS_DIR / "recover_k135_from_d1.py"
    verify = VULTR_DIR / "verify_solution.py"
    if recover.exists():
        rc = sh([str(venv_python()), str(recover), "-f", str(results), "-o", str(solved)], check=False, capture=True)
        if rc and "PASS" in rc:
            log("Recovered k135")
            if verify.exists():
                sh([str(venv_python()), str(verify), str(solved)], check=False)
            return True
    log(f"Saving raw result to {solved}")
    solved.write_text(results.read_text())
    return True


def build_command(config: Path, solver: str, gpu: str, ramlimit: int, dp: int) -> str:
    cmd = [
        str(venv_python()),
        str(VULTR_DIR / "rckangaroo_cmd.py"),
        str(config),
        "--solver",
        solver,
        "--gpu",
        gpu,
    ]
    if dp > 0:
        cmd += ["--dp", str(dp)]
    if solver == "psckangaroo":
        cmd += ["--ramlimit", str(ramlimit)]
    return sh(cmd, capture=True, check=True).strip()


# ---------------------------------------------------------------------------
# Subcommands
# ---------------------------------------------------------------------------

def cmd_setup(args: argparse.Namespace) -> int:
    if not sh(["which", "nvidia-smi"], check=False, capture=True).strip():
        log("ERROR: nvidia-smi not found. Use a CUDA GPU image.")
        return 1
    sh(["nvidia-smi", "--query-gpu=index,name,memory.total", "--format=csv,noheader"])
    log("Installing system packages")
    env = os.environ.get("DEBIAN_FRONTEND", "noninteractive")
    sh("apt-get update -qq && DEBIAN_FRONTEND=noninteractive apt-get install -y -qq git build-essential wget python3-venv")
    ensure_venv()
    ensure_solver(args.solver, gpu_arch=args.gpu_arch)
    log("Setup complete")
    return 0


def cmd_list(args: argparse.Namespace) -> int:
    d = Path(args.dir)
    if not d.is_dir():
        log(f"ERROR: not a directory: {d}")
        return 1
    print(f"{'#':<4} {'file':<45} {'bits':>5} {'range_min':>66} {'range_max':>66}")
    idx = 0
    for f in sorted(d.glob("*.txt")):
        parsed = parse_config(f)
        if not parsed:
            continue
        lo, hi, pk = parsed
        bits = bit_range(lo, hi)
        print(f"{idx:<4} {f.name:<45} {bits:>5} {lo:064x} {hi:064x}")
        idx += 1
    if idx == 0:
        log("No 3-line config files found")
        return 1
    return 0


def cmd_run(args: argparse.Namespace) -> int:
    config = Path(args.config)
    if not config.is_file():
        log(f"ERROR: config not found: {config}")
        return 1
    if not parse_config(config):
        log(f"ERROR: {config} is not a valid 3-line config")
        return 1

    if not args.dry_run:
        if not sh(["which", "nvidia-smi"], check=False, capture=True).strip():
            log("ERROR: nvidia-smi not found. Use a CUDA GPU image or --dry-run.")
            return 1
        ensure_venv()
        ensure_solver(args.solver, gpu_arch=args.gpu_arch)

    cmd = build_command(config, args.solver, args.gpu, args.ramlimit, args.dp)
    sdir = solver_dir(args.solver)
    sdir.mkdir(parents=True, exist_ok=True)

    log(f"CMD: {cmd}")
    if args.dry_run:
        return 0

    sh("rm -f RESULTS.TXT", cwd=sdir, check=False)
    sh("rm -f RESULTS.TXT", cwd=REPO, check=False)
    sh(cmd, cwd=sdir)

    results = find_results(args.solver)
    if results:
        log(f"RESULTS: {results}")
        recover_or_verify(results, solved=Path(args.output) if args.output else None)
        return 0
    log("No RESULTS.TXT found")
    return 1


def _run_one_config(cfg: Path, args: argparse.Namespace) -> tuple[Path, int]:
    """Worker for batch mode."""
    # Each worker must recompute on its own process (solvers are separate binaries anyway)
    ns = argparse.Namespace(
        config=str(cfg),
        solver=args.solver,
        gpu=args.gpu,
        ramlimit=args.ramlimit,
        dp=args.dp,
        dry_run=args.dry_run,
        output=args.output,
        gpu_arch=args.gpu_arch,
    )
    return cfg, cmd_run(ns)


def cmd_batch(args: argparse.Namespace) -> int:
    d = Path(args.dir)
    if not d.is_dir():
        log(f"ERROR: not a directory: {d}")
        return 1
    configs = [f for f in sorted(d.glob("*.txt")) if parse_config(f)]
    if not configs:
        log("No valid configs found")
        return 1
    log(f"Batch: {len(configs)} configs, solver={args.solver}")

    if args.workers and args.workers > 1 and len(configs) > 1:
        # Use process pool; each run is independent.
        with ProcessPoolExecutor(max_workers=args.workers) as ex:
            futures = {ex.submit(_run_one_config, cfg, args): cfg for cfg in configs}
            for future in as_completed(futures):
                cfg, rc = future.result()
                log(f"{cfg.name}: exit {rc}")
                if rc == 0 and not args.dry_run and find_results(args.solver):
                    log("Hit found, stopping batch")
                    for f in futures:
                        f.cancel()
                    return 0
    else:
        for cfg in configs:
            log(f"--- {cfg.name} ---")
            rc = cmd_run(argparse.Namespace(
                config=str(cfg),
                solver=args.solver,
                gpu=args.gpu,
                ramlimit=args.ramlimit,
                dp=args.dp,
                dry_run=args.dry_run,
                output=args.output,
                gpu_arch=args.gpu_arch,
            ))
            if rc == 0 and not args.dry_run:
                log("Hit found, stopping batch")
                return 0
    return 0 if args.dry_run else 1


def cmd_status(args: argparse.Namespace) -> int:
    results = find_results(args.solver) if args.solver else None
    if results:
        print(f"RESULTS.TXT: {results}")
        print(results.read_text())
    else:
        log("No RESULTS.TXT found")
    log_dir = OUTPUT_DIR
    logs = sorted(log_dir.glob("*.log")) if log_dir.exists() else []
    if logs:
        latest = logs[-1]
        print(f"\nLatest log: {latest}")
        sh(["tail", "-n", str(args.tail), str(latest)])
    return 0


def cmd_recover(args: argparse.Namespace) -> int:
    results = Path(args.results)
    if not results.is_file():
        log(f"ERROR: file not found: {results}")
        return 1
    recover_or_verify(results, solved=Path(args.output) if args.output else None)
    return 0


# ---------------------------------------------------------------------------
# CLI entry point
# ---------------------------------------------------------------------------

def main() -> int:
    ap = argparse.ArgumentParser(prog="gpu_solve", description="Run RCKangaroo/PSCKangaroo GPU hunts from one CLI.")
    ap.add_argument("--repo", type=Path, default=REPO, help="Project/package root (auto-detected)")
    sub = ap.add_subparsers(dest="cmd", required=True)

    # setup
    p_setup = sub.add_parser("setup", help="Install deps and build the selected solver")
    p_setup.add_argument("--solver", default="psckangaroo", choices=["rckangaroo", "psckangaroo"])
    p_setup.add_argument("--gpu-arch", default=os.environ.get("GPU_ARCH"), help="CUDA arch override")
    p_setup.set_defaults(func=cmd_setup)

    # list
    p_list = sub.add_parser("list", help="List 3-line kangaroo configs in a directory")
    p_list.add_argument("dir", default="output/forward/reduction_windows/block1")
    p_list.set_defaults(func=cmd_list)

    # run
    p_run = sub.add_parser("run", help="Run one config")
    p_run.add_argument("config", help="3-line config file")
    p_run.add_argument("--solver", default="psckangaroo", choices=["rckangaroo", "psckangaroo"])
    p_run.add_argument("--gpu", default="0", help="GPU index")
    p_run.add_argument("--ramlimit", type=int, default=4, help="PSCKangaroo RAM limit in GB")
    p_run.add_argument("--dp", type=int, default=0, help="Override DP bits")
    p_run.add_argument("--dry-run", action="store_true", help="Print command but do not execute")
    p_run.add_argument("--output", default=None, help="SOLVED.txt output path")
    p_run.add_argument("--gpu-arch", default=os.environ.get("GPU_ARCH"))
    p_run.set_defaults(func=cmd_run)

    # batch
    p_batch = sub.add_parser("batch", help="Run all configs in a directory")
    p_batch.add_argument("dir", help="Directory containing 3-line config files")
    p_batch.add_argument("--solver", default="psckangaroo", choices=["rckangaroo", "psckangaroo"])
    p_batch.add_argument("--gpu", default="0", help="GPU index")
    p_batch.add_argument("--ramlimit", type=int, default=4, help="PSCKangaroo RAM limit in GB")
    p_batch.add_argument("--dp", type=int, default=0, help="Override DP bits")
    p_batch.add_argument("--workers", type=int, default=0, help="Parallel workers (0=sequential)")
    p_batch.add_argument("--dry-run", action="store_true")
    p_batch.add_argument("--output", default=None)
    p_batch.add_argument("--gpu-arch", default=os.environ.get("GPU_ARCH"))
    p_batch.set_defaults(func=cmd_batch)

    # status
    p_status = sub.add_parser("status", help="Show RESULTS.TXT and latest log tail")
    p_status.add_argument("--solver", default="psckangaroo", choices=["rckangaroo", "psckangaroo", ""], nargs="?")
    p_status.add_argument("--tail", type=int, default=20)
    p_status.set_defaults(func=cmd_status)

    # recover
    p_recover = sub.add_parser("recover", help="Recover/verify a RESULTS.TXT")
    p_recover.add_argument("results", help="Path to RESULTS.TXT")
    p_recover.add_argument("--output", default=None)
    p_recover.set_defaults(func=cmd_recover)

    args = ap.parse_args()

    # Recompute paths if a custom --repo was supplied
    if Path(args.repo).resolve() != REPO:
        new_repo = Path(args.repo).resolve()
        globals()["REPO"] = new_repo
        globals()["VENV_DIR"] = new_repo / ".venv"
        globals()["BIN_DIR"] = new_repo / "bin"
        globals()["VENDOR_DIR"] = new_repo / "vendor"
        globals()["OUTPUT_DIR"] = new_repo / "output"
        globals()["VULTR_DIR"] = new_repo / "vultr"
        globals()["SCRIPTS_DIR"] = new_repo / "scripts"

    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
