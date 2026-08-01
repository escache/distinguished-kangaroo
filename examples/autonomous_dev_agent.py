#!/usr/bin/env python3
"""
Autonomous Development Agent — coding patterns reference
=========================================================

A self-contained example of **governed autonomous coding loops**:

1. **AgentComponent** — every subsystem implements ``initialize()`` + ``validate()``
2. **Analyze → fix → verify → revert** — never trust a fix until the compiler agrees
3. **Batch writes, single verification** — apply N file edits, one ``tsc`` gate, revert all if worse
4. **Git safety net** — branch per session, commit fixes, hard-reset if errors increase
5. **CycleEngine** — orchestrates the pipeline with structured ``CycleResult`` reporting
6. **State persistence** — error trends and fix counts survive restarts
7. **Exponential backoff** — when mechanical fixes stall, back off instead of spinning

Stdlib + subprocess only (``npm``/``npx``/``git`` must be on PATH).

Usage::

    export DEV_AGENT_WORKSPACE=/path/to/your/ts/project
    python3 examples/autonomous_dev_agent.py --once
    python3 examples/autonomous_dev_agent.py --analyze
"""

from __future__ import annotations

import argparse
import json
import os
import re
import signal
import subprocess
import sys
import textwrap
import time
from abc import ABC, abstractmethod
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any

# -----------------------------------------------------------------------------
# Configuration (override via env or CLI)
# -----------------------------------------------------------------------------
WORKSPACE = os.environ.get("DEV_AGENT_WORKSPACE", str(Path.cwd()))
AGENT_DIR = Path(__file__).resolve().parent / ".dev_agent"
STATE_FILE = AGENT_DIR / "state.json"
CYCLES_DIR = AGENT_DIR / "cycles"
CYCLE_INTERVAL = 0
MAX_ERRORS_BEFORE_PAUSE = 10
MODEL = os.environ.get("DEV_AGENT_MODEL", "default")
QUIET = False

ERROR_CATEGORIES = {
    "unused_var": ["TS6133", "TS6196", "TS6192"],
    "missing_import": ["TS2307", "TS2305", "TS2304"],
    "type_error": ["TS2322", "TS2345", "TS2339", "TS2769", "TS2741", "TS2352", "TS2353"],
    "implicit_any": ["TS7006", "TS7031", "TS7053"],
    "null_check": ["TS18046", "TS18048", "TS2454"],
    "misc": [
        "TS2308", "TS2536", "TS2554", "TS2559", "TS2561", "TS2677", "TS2686",
        "TS2698", "TS2719", "TS2739", "TS2488", "TS2366", "TS2459", "TS2552",
        "TS4104", "TS1064",
    ],
}

CODE_TO_CATEGORY: dict[str, str] = {}
for _cat, _codes in ERROR_CATEGORIES.items():
    for _code in _codes:
        CODE_TO_CATEGORY[_code] = _cat


def log(msg: str, level: str = "INFO") -> None:
    if QUIET and level == "DEBUG":
        return
    ts = datetime.now().strftime("%H:%M:%S")
    print(f"[{ts}] [{level}] {msg}", flush=True)


def log_debug(msg: str) -> None:
    log(msg, "DEBUG")


# -----------------------------------------------------------------------------
# Data classes
# -----------------------------------------------------------------------------


@dataclass
class TSError:
    file: str
    line: int
    col: int
    code: str
    message: str
    category: str = ""

    def __post_init__(self) -> None:
        self.category = CODE_TO_CATEGORY.get(self.code, "other")

    @property
    def location(self) -> str:
        return f"{self.file}:{self.line}:{self.col}"


@dataclass
class FixResult:
    file: str
    fix_type: str
    success: bool
    error_code: str = ""
    detail: str = ""


@dataclass
class CycleResult:
    cycle_number: int
    timestamp: str
    start_errors: int
    end_errors: int
    fixes_attempted: int
    fixes_applied: int
    fixes_reverted: int
    build_passed: bool
    duration_secs: float
    error_breakdown: dict[str, int] = field(default_factory=dict)
    top_remaining: list[str] = field(default_factory=list)
    trend: str = "→"

    def to_dict(self) -> dict[str, Any]:
        return {
            "cycle": self.cycle_number,
            "timestamp": self.timestamp,
            "start_errors": self.start_errors,
            "end_errors": self.end_errors,
            "fixes_attempted": self.fixes_attempted,
            "fixes_applied": self.fixes_applied,
            "fixes_reverted": self.fixes_reverted,
            "build_passed": self.build_passed,
            "duration_secs": round(self.duration_secs, 1),
            "error_breakdown": self.error_breakdown,
            "top_remaining": self.top_remaining,
            "trend": self.trend,
        }


# -----------------------------------------------------------------------------
# Agent component protocol
# -----------------------------------------------------------------------------


class AgentComponent(ABC):
    """Lifecycle hooks every subsystem shares — same pattern as agentflow harness pieces."""

    @abstractmethod
    def initialize(self) -> bool:
        ...

    @abstractmethod
    def validate(self) -> bool:
        ...


def run_cmd(
    cmd: list[str],
    cwd: str = WORKSPACE,
    timeout: int = 180,
) -> tuple[bool, str, str, float]:
    start = time.time()
    try:
        result = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, timeout=timeout)
        return result.returncode == 0, result.stdout, result.stderr, time.time() - start
    except subprocess.TimeoutExpired:
        return False, "", "timeout", time.time() - start
    except OSError as exc:
        return False, "", str(exc), time.time() - start


# -----------------------------------------------------------------------------
# TypeScript analyzer
# -----------------------------------------------------------------------------


class TypeScriptAnalyzer(AgentComponent):
    """Run ``npx tsc --noEmit`` and bucket errors by code, file, and category."""

    ERROR_RE = re.compile(r"^(.+?)\((\d+),(\d+)\):\s+error\s+(TS\d+):\s+(.+)$")

    def __init__(self) -> None:
        self.errors: list[TSError] = []
        self.error_counts: dict[str, int] = defaultdict(int)
        self.errors_by_file: dict[str, list[TSError]] = defaultdict(list)
        self.errors_by_category: dict[str, list[TSError]] = defaultdict(list)
        self.last_total: int = -1

    def initialize(self) -> bool:
        return True

    def validate(self) -> bool:
        return Path(WORKSPACE).exists()

    def analyze(self) -> list[TSError]:
        log_debug("Running npx tsc --noEmit...")
        ok, stdout, stderr, duration = run_cmd(["npx", "tsc", "--noEmit"], timeout=120)
        output = stdout + stderr
        log_debug(f"tsc completed in {duration:.1f}s (success={ok})")

        self.errors = []
        self.error_counts = defaultdict(int)
        self.errors_by_file = defaultdict(list)
        self.errors_by_category = defaultdict(list)

        for line in output.splitlines():
            match = self.ERROR_RE.match(line.strip())
            if not match:
                continue
            filepath, lineno, col, code, message = match.groups()
            err = TSError(
                file=filepath,
                line=int(lineno),
                col=int(col),
                code=code,
                message=message.strip(),
            )
            self.errors.append(err)
            self.error_counts[code] += 1
            self.errors_by_file[filepath].append(err)
            self.errors_by_category[err.category].append(err)

        return self.errors

    @property
    def total_errors(self) -> int:
        return len(self.errors)

    def get_trend(self) -> str:
        if self.last_total < 0:
            return "→"
        if self.total_errors < self.last_total:
            return "↓"
        if self.total_errors > self.last_total:
            return "↑"
        return "→"

    def get_category_summary(self) -> dict[str, int]:
        summary: dict[str, int] = defaultdict(int)
        for err in self.errors:
            summary[err.category] += 1
        return dict(summary)

    def get_top_files(self, n: int = 10) -> list[tuple[str, int]]:
        counts = [(f, len(errs)) for f, errs in self.errors_by_file.items()]
        counts.sort(key=lambda item: -item[1])
        return counts[:n]

    def print_error_report(self) -> None:
        print(f"\n{'=' * 70}")
        print(f"  TypeScript Error Report — {self.total_errors} errors")
        print(f"{'=' * 70}")
        print("\n  By Category:")
        for cat, errs in sorted(self.errors_by_category.items(), key=lambda x: -len(x[1])):
            print(f"    {cat:20s}  {len(errs):4d}")
        print("\n  By Error Code (top 15):")
        for code, count in sorted(self.error_counts.items(), key=lambda x: -x[1])[:15]:
            print(f"    {code}  {count:4d}  ({CODE_TO_CATEGORY.get(code, 'other')})")
        print("\n  Top Files by Errors:")
        for filepath, count in self.get_top_files(10):
            short = filepath.replace("src/", "")
            print(f"    {count:4d}  {short}")
        print(f"{'=' * 70}\n")


# -----------------------------------------------------------------------------
# Smart fixer — batch edit, single gate, revert on regression
# -----------------------------------------------------------------------------


class SmartFixer(AgentComponent):
    """Mechanical fixers with a verify-or-revert contract."""

    def __init__(self) -> None:
        self.fixes_applied: list[FixResult] = []
        self.fixes_reverted: list[FixResult] = []
        self.fixes_skipped = 0
        self._shutting_down = False
        self._baseline_errors = 0

    def initialize(self) -> bool:
        return True

    def validate(self) -> bool:
        return Path(WORKSPACE).exists()

    def request_shutdown(self) -> None:
        self._shutting_down = True

    @staticmethod
    def _resolve(filepath: str) -> Path:
        path = Path(filepath)
        return path if path.is_absolute() else Path(WORKSPACE) / path

    @staticmethod
    def _read_file(filepath: str) -> str | None:
        try:
            return SmartFixer._resolve(filepath).read_text(encoding="utf-8")
        except OSError:
            return None

    @staticmethod
    def _write_file(filepath: str, content: str) -> bool:
        try:
            SmartFixer._resolve(filepath).write_text(content, encoding="utf-8")
            return True
        except OSError:
            return False

    @staticmethod
    def _tsc_check() -> tuple[bool, int]:
        ok, stdout, stderr, _ = run_cmd(["npx", "tsc", "--noEmit"], timeout=120)
        count = len(re.findall(r"error TS\d+", stdout + stderr))
        return ok, count

    def _batch_verify(
        self,
        originals: dict[str, str],
        modified_files: dict[str, str],
        fix_type: str,
        by_file: dict[str, list[TSError]],
    ) -> int:
        """Write all edits, run one tsc gate, revert entire batch if errors increase."""
        if not modified_files:
            return 0

        for filepath, content in modified_files.items():
            self._write_file(filepath, content)

        log(f"  Wrote {len(modified_files)} files, verifying with tsc...", "FIX")
        _, new_count = self._tsc_check()
        baseline = self._baseline_errors

        if new_count <= baseline:
            for filepath in modified_files:
                short = Path(filepath).name
                self.fixes_applied.append(
                    FixResult(
                        file=filepath,
                        fix_type=fix_type,
                        success=True,
                        detail=f"{len(by_file.get(filepath, []))} fixes in {short}",
                    )
                )
                log(f"  ✓ {fix_type}: {short}", "FIX")
            log(f"  Batch verified: {baseline}→{new_count} errors", "FIX")
            return sum(len(v) for v in by_file.values())

        for filepath, original in originals.items():
            self._write_file(filepath, original)
        log(f"  ✗ Batch reverted: errors increased {baseline}→{new_count}", "REVERT")
        for filepath in modified_files:
            self.fixes_reverted.append(
                FixResult(file=filepath, fix_type=fix_type, success=False, detail="batch revert")
            )
        return 0

    def fix_unused_vars(self, errors: list[TSError]) -> int:
        by_file: dict[str, list[TSError]] = defaultdict(list)
        for err in errors:
            if err.code in ("TS6133", "TS6196", "TS6192"):
                by_file[err.file].append(err)

        originals: dict[str, str] = {}
        modified_files: dict[str, str] = {}

        for filepath, file_errors in by_file.items():
            if self._shutting_down:
                break
            original = self._read_file(filepath)
            if original is None:
                continue

            lines = original.split("\n")
            removed_lines: set[int] = set()
            modified = False
            file_errors.sort(key=lambda e: -e.line)

            for err in file_errors:
                name_match = re.match(
                    r"'([^']+)' is declared but (?:its value is )?never read", err.message
                )
                if not name_match:
                    continue
                var_name = name_match.group(1)
                line_idx = err.line - 1
                if line_idx < 0 or line_idx >= len(lines):
                    continue

                if self._try_remove_from_import(lines, line_idx, var_name, removed_lines):
                    modified = True
                elif self._try_remove_destructured(lines, line_idx, var_name, removed_lines):
                    modified = True
                elif self._try_prefix_underscore(lines, line_idx, var_name):
                    modified = True

            if modified:
                new_lines = [line for i, line in enumerate(lines) if i not in removed_lines]
                new_content = "\n".join(new_lines)
                if new_content != original:
                    originals[filepath] = original
                    modified_files[filepath] = new_content

        return self._batch_verify(originals, modified_files, "unused_var", by_file)

    @staticmethod
    def _try_remove_from_import(
        lines: list[str], line_idx: int, var_name: str, removed_lines: set[int]
    ) -> bool:
        line = lines[line_idx]
        if not re.match(r"\s*import\s", line):
            return False

        start_idx = line_idx
        while start_idx > 0 and "import" not in lines[start_idx]:
            start_idx -= 1
        end_idx = line_idx
        while end_idx < len(lines) - 1 and "from" not in lines[end_idx]:
            end_idx += 1

        full_import = "\n".join(lines[start_idx : end_idx + 1])
        named_match = re.search(r"\{([^}]+)\}", full_import)
        if not named_match:
            if re.match(r"\s*import\s+" + re.escape(var_name) + r"\s+from\s", line):
                for i in range(start_idx, end_idx + 1):
                    removed_lines.add(i)
                return True
            return False

        imports = [part.strip() for part in named_match.group(1).split(",") if part.strip()]
        new_imports = []
        found = False
        for imp in imports:
            parts = imp.split(" as ")
            alias = parts[-1].strip() if len(parts) > 1 else parts[0].strip()
            base = parts[0].strip()
            if alias == var_name or base == var_name:
                found = True
            else:
                new_imports.append(imp)

        if not found:
            return False

        if not new_imports:
            for i in range(start_idx, end_idx + 1):
                removed_lines.add(i)
            return True

        from_match = re.search(r"from\s+['\"][^'\"]+['\"]", full_import)
        from_clause = from_match.group(0) if from_match else ""
        prefix = "import type " if re.match(r"\s*import\s+type\s", full_import) else "import "
        lines[start_idx] = f"{prefix}{{ {', '.join(new_imports)} }} {from_clause}"
        for i in range(start_idx + 1, end_idx + 1):
            removed_lines.add(i)
        return True

    @staticmethod
    def _try_remove_destructured(
        lines: list[str], line_idx: int, var_name: str, removed_lines: set[int]
    ) -> bool:
        line = lines[line_idx]
        match = re.match(r"(\s*(?:const|let|var)\s+)\{([^}]+)\}(\s*=\s*.+)", line)
        if not match:
            return False

        prefix, vars_str, suffix = match.groups()
        vars_list = [v.strip() for v in vars_str.split(",") if v.strip()]
        new_vars = []
        found = False
        for var in vars_list:
            actual = var.split(":")[-1].strip()
            if actual == var_name:
                found = True
            else:
                new_vars.append(var)

        if not found:
            return False
        if not new_vars:
            removed_lines.add(line_idx)
            return True
        lines[line_idx] = f"{prefix}{{ {', '.join(new_vars)} }}{suffix}"
        return True

    @staticmethod
    def _try_prefix_underscore(lines: list[str], line_idx: int, var_name: str) -> bool:
        if var_name.startswith("_"):
            return False
        line = lines[line_idx]
        patterns = [
            (
                r"(\b(?:const|let|var)\s+)(" + re.escape(var_name) + r")(\s*[=:;])",
                lambda m: m.group(1) + "_" + m.group(2) + m.group(3),
            ),
            (
                r"(\((?:[^)]*,\s*)?)(" + re.escape(var_name) + r")(\s*[:,)\]])",
                lambda m: m.group(1) + "_" + m.group(2) + m.group(3),
            ),
        ]
        for pattern, repl in patterns:
            new_line = re.sub(pattern, repl, line, count=1)
            if new_line != line:
                lines[line_idx] = new_line
                return True
        return False

    def fix_implicit_any(self, errors: list[TSError]) -> int:
        by_file: dict[str, list[TSError]] = defaultdict(list)
        for err in errors:
            if err.code == "TS7006":
                by_file[err.file].append(err)

        originals: dict[str, str] = {}
        modified_files: dict[str, str] = {}

        for filepath, file_errors in by_file.items():
            if self._shutting_down:
                break
            original = self._read_file(filepath)
            if original is None:
                continue

            lines = original.split("\n")
            modified = False
            file_errors.sort(key=lambda e: -e.line)

            for err in file_errors:
                name_match = re.match(
                    r"Parameter '([^']+)' implicitly has an 'any' type", err.message
                )
                if not name_match:
                    continue
                param_name = name_match.group(1)
                line_idx = err.line - 1
                if line_idx < 0 or line_idx >= len(lines):
                    continue

                line = lines[line_idx]
                type_hint = "any"
                lower = param_name.lower()
                if lower in ("e", "event", "ev"):
                    type_hint = "React.SyntheticEvent"
                elif lower in ("err", "error"):
                    type_hint = "Error"
                elif lower in ("index", "idx", "i"):
                    type_hint = "number"
                elif lower in ("key", "name", "label", "text", "title", "id"):
                    type_hint = "string"

                escaped = re.escape(param_name)
                if re.search(escaped + r"\s*:", line):
                    continue

                new_line = re.sub(
                    r"(\b)" + escaped + r"(\s*[,)\]])",
                    r"\1" + param_name + ": " + type_hint + r"\2",
                    line,
                    count=1,
                )
                if new_line == line:
                    new_line = re.sub(
                        r"(\b)" + escaped + r"(\s*=>)",
                        r"(\1" + param_name + ": " + type_hint + r")\2",
                        line,
                        count=1,
                    )
                if new_line != line:
                    lines[line_idx] = new_line
                    modified = True

            if modified:
                new_content = "\n".join(lines)
                if new_content != original:
                    originals[filepath] = original
                    modified_files[filepath] = new_content

        return self._batch_verify(originals, modified_files, "implicit_any", by_file)

    def fix_unused_react_import(self, errors: list[TSError]) -> int:
        fixed = 0
        for err in errors:
            if self._shutting_down or err.code != "TS6133" or "'React'" not in err.message:
                continue
            original = self._read_file(err.file)
            if original is None:
                continue
            lines = original.split("\n")
            line_idx = err.line - 1
            if 0 <= line_idx < len(lines) and re.match(
                r"\s*import\s+React\s+from\s+['\"]react['\"];?\s*$", lines[line_idx]
            ):
                lines[line_idx] = ""
                self._write_file(err.file, "\n".join(lines))
                self.fixes_applied.append(
                    FixResult(
                        file=err.file,
                        fix_type="unused_react",
                        success=True,
                        error_code="TS6133",
                        detail="removed unused React import",
                    )
                )
                fixed += 1
        return fixed

    def fix_all(self, errors: list[TSError], max_files: int = 30) -> dict[str, int]:
        self.fixes_applied = []
        self.fixes_reverted = []
        self.fixes_skipped = 0
        results: dict[str, int] = {}

        react_errs = [e for e in errors if e.code == "TS6133" and "'React'" in e.message]
        if react_errs and not self._shutting_down:
            results["unused_react"] = self.fix_unused_react_import(react_errs)

        unused_errs = [e for e in errors if e.code in ("TS6133", "TS6196", "TS6192")]
        if unused_errs and not self._shutting_down:
            files_seen: set[str] = set()
            limited: list[TSError] = []
            for err in unused_errs:
                if err.file not in files_seen:
                    files_seen.add(err.file)
                    if len(files_seen) > max_files:
                        break
                limited.append(err)
            results["unused_var"] = self.fix_unused_vars(limited)

        any_errs = [e for e in errors if e.code == "TS7006"]
        if any_errs and not self._shutting_down:
            files_seen = set()
            limited = []
            for err in any_errs:
                if err.file not in files_seen:
                    files_seen.add(err.file)
                    if len(files_seen) > max_files:
                        break
                limited.append(err)
            results["implicit_any"] = self.fix_implicit_any(limited)

        return results


# -----------------------------------------------------------------------------
# UX analyzer (frontend quality gates)
# -----------------------------------------------------------------------------


class UXAnalyzer(AgentComponent):
    """Static heuristics for a11y, loading, and error states in TSX."""

    def __init__(self) -> None:
        self.issues: list[dict[str, str]] = []

    def initialize(self) -> bool:
        return True

    def validate(self) -> bool:
        return Path(WORKSPACE, "src").exists()

    def analyze(self) -> list[dict[str, str]]:
        self.issues = []
        src = Path(WORKSPACE, "src")
        for filepath in src.rglob("*.tsx"):
            try:
                content = filepath.read_text(encoding="utf-8")
            except OSError:
                continue
            rel = str(filepath.relative_to(WORKSPACE))
            self._check_accessibility(rel, content)
            self._check_loading_states(rel, content)
            self._check_error_handling(rel, content)
        return self.issues

    def _check_accessibility(self, filepath: str, content: str) -> None:
        if re.findall(r"<img\s+(?![^>]*alt=)[^>]*>", content):
            self.issues.append(
                {"file": filepath, "category": "a11y", "severity": "HIGH", "issue": "img without alt"}
            )
        for div in re.findall(r"<div[^>]*onClick[^>]*>", content):
            if "role=" not in div and "tabIndex" not in div:
                self.issues.append(
                    {
                        "file": filepath,
                        "category": "a11y",
                        "severity": "MEDIUM",
                        "issue": "clickable div without role/tabIndex",
                    }
                )
                break

    def _check_loading_states(self, filepath: str, content: str) -> None:
        has_query = "useQuery" in content or "useMutation" in content
        has_loading = any(k in content for k in ("isLoading", "isPending", "Skeleton", "Spinner"))
        if has_query and not has_loading:
            self.issues.append(
                {
                    "file": filepath,
                    "category": "loading",
                    "severity": "MEDIUM",
                    "issue": "query hook without loading UI",
                }
            )

    def _check_error_handling(self, filepath: str, content: str) -> None:
        has_query = "useQuery" in content or "useMutation" in content
        has_error = any(k in content for k in ("isError", "error", "ErrorBoundary"))
        if has_query and not has_error:
            self.issues.append(
                {
                    "file": filepath,
                    "category": "error",
                    "severity": "MEDIUM",
                    "issue": "query hook without error UI",
                }
            )

    def print_report(self) -> None:
        if not self.issues:
            print("\n  No UX issues found.")
            return
        print(f"\n{'=' * 70}\n  UX Analysis — {len(self.issues)} issues\n{'=' * 70}")
        by_cat: dict[str, list[dict[str, str]]] = defaultdict(list)
        for issue in self.issues:
            by_cat[issue["category"]].append(issue)
        for cat, items in sorted(by_cat.items()):
            print(f"\n  [{cat.upper()}] {len(items)}")
            for item in items[:10]:
                print(f"    [{item['severity']}] {item['file']}: {item['issue']}")
        print(f"{'=' * 70}\n")


# -----------------------------------------------------------------------------
# Build verifier
# -----------------------------------------------------------------------------


class BuildVerifier(AgentComponent):
    def __init__(self) -> None:
        self.history: list[dict[str, Any]] = []

    def initialize(self) -> bool:
        return True

    def validate(self) -> bool:
        return Path(WORKSPACE, "package.json").exists()

    def verify(self) -> tuple[bool, str, float]:
        ok, stdout, stderr, duration = run_cmd(["npm", "run", "build"], timeout=180)
        output = stdout + stderr
        self.history.append(
            {
                "timestamp": datetime.now().isoformat(),
                "passed": ok,
                "duration": round(duration, 1),
            }
        )
        log(f"Build {'PASSED' if ok else 'FAILED'} ({duration:.1f}s)", "BUILD")
        return ok, output, duration


# -----------------------------------------------------------------------------
# Git safety net
# -----------------------------------------------------------------------------


class GitManager(AgentComponent):
    """Branch-per-session with hard reset if the cycle makes things worse."""

    def __init__(self) -> None:
        self.current_branch = ""
        self.cycle_branch = ""
        self.cycle_start_sha = ""

    def initialize(self) -> bool:
        ok, stdout, _, _ = run_cmd(["git", "rev-parse", "--abbrev-ref", "HEAD"])
        if ok:
            self.current_branch = stdout.strip()
        return ok

    def validate(self) -> bool:
        ok, _, _, _ = run_cmd(["git", "status", "--short"])
        return ok

    def create_cycle_branch(self) -> bool:
        ts = datetime.now().strftime("%Y-%m-%d-%H%M%S")
        ok, stdout, _, _ = run_cmd(["git", "rev-parse", "HEAD"])
        if ok:
            self.cycle_start_sha = stdout.strip()

        ok, current, _, _ = run_cmd(["git", "branch", "--show-current"])
        current = current.strip() if ok else ""
        if current.startswith("auto-improve/"):
            self.cycle_branch = current
            log(f"Continuing on branch: {self.cycle_branch}", "GIT")
            return True

        self.cycle_branch = f"auto-improve/{ts}"
        run_cmd(["git", "stash", "push", "-m", f"pre-auto-improve-{ts}"])
        ok, _, stderr, _ = run_cmd(["git", "checkout", "-b", self.cycle_branch])
        if not ok:
            log(f"Failed to create branch: {stderr}", "GIT")
            run_cmd(["git", "stash", "pop"])
            return False
        run_cmd(["git", "stash", "pop"])
        log(f"Created branch: {self.cycle_branch}", "GIT")
        return True

    def commit(self, message: str) -> bool:
        run_cmd(["git", "add", "-A"])
        ok, _, _, _ = run_cmd(["git", "commit", "-m", message, "--no-verify"])
        return ok

    def revert_cycle(self) -> bool:
        if not self.cycle_start_sha:
            return False
        ok, _, _, _ = run_cmd(["git", "reset", "--hard", self.cycle_start_sha])
        if ok:
            log("Reverted cycle — errors increased", "GIT")
        return ok

    def return_to_original(self) -> None:
        if self.current_branch and self.current_branch != self.cycle_branch:
            run_cmd(["git", "checkout", self.current_branch])


# -----------------------------------------------------------------------------
# Reporter + state
# -----------------------------------------------------------------------------


class Reporter(AgentComponent):
    def initialize(self) -> bool:
        CYCLES_DIR.mkdir(parents=True, exist_ok=True)
        return True

    def validate(self) -> bool:
        return True

    @staticmethod
    def print_summary(result: CycleResult) -> None:
        if result.end_errors < result.start_errors:
            trend = f"↓ ({result.start_errors - result.end_errors} fixed)"
        elif result.end_errors > result.start_errors:
            trend = f"↑ ({result.end_errors - result.start_errors} new)"
        else:
            trend = "→ (no change)"

        print(f"\n{'━' * 70}\n  CYCLE {result.cycle_number} SUMMARY\n{'━' * 70}")
        print(f"  Duration:        {result.duration_secs:.1f}s")
        print(f"  Errors:          {result.start_errors} → {result.end_errors}  {trend}")
        print(f"  Fixes applied:   {result.fixes_applied}  reverted: {result.fixes_reverted}")
        print(f"  Build:           {'✅ PASSED' if result.build_passed else '❌ FAILED'}")
        print(f"{'━' * 70}\n")

    @staticmethod
    def write_cycle_json(result: CycleResult) -> None:
        CYCLES_DIR.mkdir(parents=True, exist_ok=True)
        path = CYCLES_DIR / f"{datetime.now().strftime('%Y-%m-%d-%H%M%S')}.json"
        path.write_text(json.dumps(result.to_dict(), indent=2), encoding="utf-8")


class StatePersistence:
    def __init__(self) -> None:
        self.cycle_count = 0
        self.total_fixes = 0
        self.error_history: list[int] = []
        self.implemented_features: list[str] = []
        self.last_run = ""
        self._load()

    def _load(self) -> None:
        if not STATE_FILE.exists():
            return
        try:
            data = json.loads(STATE_FILE.read_text(encoding="utf-8"))
            self.cycle_count = data.get("cycle_count", 0)
            self.total_fixes = data.get("total_fixes", 0)
            self.error_history = data.get("error_history", [])
            self.implemented_features = data.get("implemented_features", [])
            self.last_run = data.get("last_run", "")
        except (json.JSONDecodeError, OSError):
            pass

    def save(self) -> None:
        AGENT_DIR.mkdir(parents=True, exist_ok=True)
        STATE_FILE.write_text(
            json.dumps(
                {
                    "cycle_count": self.cycle_count,
                    "total_fixes": self.total_fixes,
                    "error_history": self.error_history[-100:],
                    "implemented_features": self.implemented_features,
                    "last_run": datetime.now().isoformat(),
                },
                indent=2,
            ),
            encoding="utf-8",
        )

    def record_cycle(self, errors: int, fixes: int) -> None:
        self.cycle_count += 1
        self.total_fixes += fixes
        self.error_history.append(errors)
        self.save()

    def print_status(self) -> None:
        print(f"\n{'=' * 50}\n  Agent Status\n{'=' * 50}")
        print(f"  Cycles:     {self.cycle_count}")
        print(f"  Fixes:      {self.total_fixes}")
        print(f"  Last run:   {self.last_run or 'never'}")
        if self.error_history:
            print(f"  Recent errors: {self.error_history[-5:]}")
        print(f"{'=' * 50}\n")


# -----------------------------------------------------------------------------
# AgentFlow ledger integration
# -----------------------------------------------------------------------------


def persist_cycle_to_ledger(result: CycleResult) -> str:
    """Persist a dev-agent cycle to the AgentFlow tamper-evident RunStore."""
    try:
        from agentflow.runstore import RunStore
    except ImportError:
        return ""
    store_path = os.environ.get("AGENTFLOW_STORE", str(AGENT_DIR / "runs.db"))
    store = RunStore(store_path)
    run_id = store.start_run(
        "dev_agent",
        goal=f"cycle {result.cycle_number}",
        run_type="dev_agent",
    )
    status = (
        "passed"
        if result.end_errors <= result.start_errors and result.build_passed
        else "failed"
    )
    store.record_step(
        run_id,
        0,
        "analyze",
        "passed",
        output={"start_errors": result.start_errors},
    )
    store.record_step(
        run_id,
        1,
        "fix",
        "passed" if result.fixes_applied else "skipped",
        output={"fixes_applied": result.fixes_applied},
    )
    store.record_step(
        run_id,
        2,
        "verify",
        status,
        output={
            "end_errors": result.end_errors,
            "build_passed": result.build_passed,
        },
        error=None if status == "passed" else f"errors={result.end_errors}",
    )
    store.finish_run(run_id, status)
    store.close()
    return run_id


# -----------------------------------------------------------------------------
# Cycle engine — the orchestration pattern
# -----------------------------------------------------------------------------


class CycleEngine:
    """Analyze → branch → fix → re-analyze → build → report → revert-if-worse."""

    def __init__(self, fix_only: bool = False) -> None:
        self.analyzer = TypeScriptAnalyzer()
        self.fixer = SmartFixer()
        self.ux = UXAnalyzer()
        self.builder = BuildVerifier()
        self.git = GitManager()
        self.reporter = Reporter()
        self.state = StatePersistence()
        self.fix_only = fix_only
        self._running = True
        self._consecutive_errors = 0

    def initialize(self) -> bool:
        for comp in (
            self.analyzer,
            self.fixer,
            self.ux,
            self.builder,
            self.git,
            self.reporter,
        ):
            if not comp.initialize():
                log(f"Failed to initialize {comp.__class__.__name__}", "ERROR")
                return False
        return True

    def stop(self) -> None:
        self._running = False
        self.fixer.request_shutdown()

    def run_cycle(self) -> CycleResult | None:
        started = time.time()
        cycle_num = self.state.cycle_count + 1
        ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

        log(f"CYCLE {cycle_num} — {ts}", "CYCLE")
        errors = self.analyzer.analyze()
        start_errors = self.analyzer.total_errors
        category_summary = self.analyzer.get_category_summary()
        log(f"  {start_errors} errors in {len(self.analyzer.errors_by_file)} files")

        branch_ok = self.git.create_cycle_branch()
        self.fixer._baseline_errors = start_errors
        fix_results = self.fixer.fix_all(errors, max_files=30)
        total_fixed = sum(fix_results.values())

        if total_fixed > 0 and branch_ok:
            summary = ", ".join(f"{k}:{v}" for k, v in fix_results.items() if v > 0)
            self.git.commit(f"auto-fix cycle {cycle_num}: {summary}")

        errors_after = self.analyzer.analyze()
        end_errors = self.analyzer.total_errors
        self.analyzer.last_total = end_errors

        build_ok, _, _ = self.builder.verify()

        if not self.fix_only and not QUIET:
            ux_count = len(self.ux.analyze())
            if ux_count:
                log(f"  {ux_count} UX heuristic issues", "DEBUG")

        if end_errors > start_errors and branch_ok:
            log(f"Errors increased {start_errors}→{end_errors}, reverting", "WARN")
            self.git.revert_cycle()
            end_errors = start_errors

        self.state.record_cycle(end_errors, total_fixed)

        result = CycleResult(
            cycle_number=cycle_num,
            timestamp=ts,
            start_errors=start_errors,
            end_errors=end_errors,
            fixes_attempted=total_fixed + len(self.fixer.fixes_reverted),
            fixes_applied=total_fixed,
            fixes_reverted=len(self.fixer.fixes_reverted),
            build_passed=build_ok,
            duration_secs=time.time() - started,
            error_breakdown=category_summary,
            top_remaining=[f"{e.location}: {e.code}" for e in errors_after[:5]],
            trend=self.analyzer.get_trend(),
        )
        self.reporter.print_summary(result)
        self.reporter.write_cycle_json(result)

        if os.environ.get("AGENTFLOW_PERSIST_DEV_AGENT") or getattr(self, "persist", False):
            run_id = persist_cycle_to_ledger(result)
            if run_id:
                log(f"  persisted to ledger: run_id={run_id}", "INFO")

        if branch_ok:
            self.git.return_to_original()

        if end_errors >= start_errors and total_fixed == 0:
            self._consecutive_errors += 1
            if self._consecutive_errors >= MAX_ERRORS_BEFORE_PAUSE:
                backoff = min(2**self._consecutive_errors, 300)
                log(f"No progress — backing off {backoff}s", "WARN")
                time.sleep(backoff)
        else:
            self._consecutive_errors = 0

        return result

    def run_continuous(self) -> None:
        log(f"Continuous mode — workspace: {WORKSPACE}", "ENGINE")
        while self._running:
            try:
                result = self.run_cycle()
                if result and result.fixes_applied == 0 and result.start_errors == result.end_errors:
                    log("No mechanical fixes left. Stopping.", "ENGINE")
                    break
            except KeyboardInterrupt:
                break
            except Exception as exc:
                log(f"Cycle error: {exc}", "ERROR")
                self._consecutive_errors += 1


# -----------------------------------------------------------------------------
# External implementer hook (pluggable — no vendor lock-in)
# -----------------------------------------------------------------------------


def cmd_implement(task: str) -> None:
    """Delegate a non-mechanical task to an external agent process.

    Set ``DEV_AGENT_SPAWN_CMD`` to a shell command that receives the task on stdin
    or via ``$DEV_AGENT_TASK``. Example::

        export DEV_AGENT_SPAWN_CMD='my-agent-cli --workspace "$DEV_AGENT_WORKSPACE"'
    """
    spawn = os.environ.get("DEV_AGENT_SPAWN_CMD")
    if not spawn:
        log("Set DEV_AGENT_SPAWN_CMD to plug in an external implementer", "WARN")
        log(f"Task queued locally: {task[:120]}", "INFO")
        state = StatePersistence()
        state.implemented_features.append(task)
        state.save()
        return

    env = {
        **os.environ,
        "DEV_AGENT_WORKSPACE": WORKSPACE,
        "DEV_AGENT_TASK": task,
        "DEV_AGENT_MODEL": MODEL,
    }
    try:
        proc = subprocess.run(
            spawn,
            shell=True,
            cwd=WORKSPACE,
            env=env,
            input=task,
            text=True,
            timeout=600,
            capture_output=True,
        )
        if proc.returncode == 0:
            log(f"External implementer finished: {task[:80]}", "SUCCESS")
            state = StatePersistence()
            state.implemented_features.append(task)
            state.save()
        else:
            log(f"External implementer failed: {proc.stderr[:200]}", "ERROR")
    except Exception as exc:
        log(f"Spawn failed: {exc}", "ERROR")


# -----------------------------------------------------------------------------
# CLI
# -----------------------------------------------------------------------------


def main() -> None:
    global QUIET, WORKSPACE

    parser = argparse.ArgumentParser(
        description="Autonomous development agent — TypeScript improvement loops",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=textwrap.dedent(
            """\
            Patterns demonstrated:
              • AgentComponent lifecycle (initialize / validate)
              • Batch fix → single compiler gate → revert on regression
              • Git branch safety net per cycle
              • Structured CycleResult JSON for observability
              • State persistence across restarts

            Examples:
              python3 autonomous_dev_agent.py --workspace ./my-app --once
              python3 autonomous_dev_agent.py --analyze
              python3 autonomous_dev_agent.py --implement "add pagination to users table"
            """
        ),
    )
    parser.add_argument("--workspace", default=WORKSPACE, help="Project root (TS/npm)")
    parser.add_argument("--once", action="store_true", help="Single cycle")
    parser.add_argument("--fix-only", action="store_true", help="Skip UX pass")
    parser.add_argument("--analyze", action="store_true", help="Report only")
    parser.add_argument("--status", action="store_true", help="Show persisted state")
    parser.add_argument("--errors", action="store_true", help="TS error report")
    parser.add_argument("--implement", metavar="TASK", help="Delegate to external agent")
    parser.add_argument("--persist", action="store_true", help="Write each cycle to AgentFlow RunStore")
    parser.add_argument("-q", "--quiet", action="store_true")
    args = parser.parse_args()

    WORKSPACE = str(Path(args.workspace).resolve())
    QUIET = args.quiet

    if not QUIET:
        print("Autonomous Development Agent")
        print(f"Workspace: {WORKSPACE}\n")

    if args.analyze:
        analyzer = TypeScriptAnalyzer()
        analyzer.initialize()
        analyzer.analyze()
        analyzer.print_error_report()
        ux = UXAnalyzer()
        if ux.validate():
            ux.analyze()
            ux.print_report()
    elif args.errors:
        analyzer = TypeScriptAnalyzer()
        analyzer.initialize()
        analyzer.analyze()
        analyzer.print_error_report()
    elif args.status:
        StatePersistence().print_status()
        analyzer = TypeScriptAnalyzer()
        analyzer.initialize()
        analyzer.analyze()
        print(f"  Current TS errors: {analyzer.total_errors}")
    elif args.once:
        engine = CycleEngine()
        engine.persist = args.persist
        if engine.initialize():
            engine.run_cycle()
    elif args.fix_only:
        engine = CycleEngine(fix_only=True)
        engine.persist = args.persist
        if engine.initialize():
            engine.run_cycle()
    elif args.implement:
        cmd_implement(args.implement)
    else:
        engine = CycleEngine()
        engine.persist = args.persist
        if not engine.initialize():
            sys.exit(1)

        def handle_sigint(_signum, _frame):
            engine.stop()

        signal.signal(signal.SIGINT, handle_sigint)
        engine.run_continuous()


if __name__ == "__main__":
    main()
