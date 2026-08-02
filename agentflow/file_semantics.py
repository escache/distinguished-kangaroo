"""File semantics: SPEC-ID headers, evidence-backed outcome classification.

Agents characterize research scripts and library modules by:

1. Assigning a **SPEC-ID** (``SYSTEM/SUBSYSTEM/ARTIFACT``) from the registry.
2. Collecting **evidence** from pytest, the audit RunStore, and optional transcripts.
3. Classifying an **outcome** (verified, falsified, rejected, …).
4. Injecting a structured header comment block at the top of each file.

Low-latency bootstrap for agents::

    from agentflow.file_semantics import bootstrap_characterization, SemanticContext

    ctx = bootstrap_characterization()  # policy + registry + store from agentflow.toml
    report = ctx.characterize_paths(["analyze_set_bits.py"], write=True)
"""

from __future__ import annotations

import fnmatch
import json
import re
import subprocess
import tomllib
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from pathlib import Path
from typing import Any, Iterable, Sequence

from .config import bootstrap, Config
from .policy import load_policy, PolicyDocument
from .runstore import RunStore

# Marker pair agents and parsers recognize for fast skip/refresh.
HEADER_BEGIN = "--- agentflow:file-semantics ---"
HEADER_END = "--- end:file-semantics ---"

# Whole-block regex (multiline comments / hash lines).
_HEADER_BLOCK_RE = re.compile(
    rf"(?:#?\s*{re.escape(HEADER_BEGIN)}.*?{re.escape(HEADER_END)}\s*\n?)",
    re.DOTALL,
)

# Inline field extraction inside an existing header.
_FIELD_RE = re.compile(r"^\s*#?\s*([A-Z][A-Z0-9_-]+)\s*:\s*(.+?)\s*$", re.MULTILINE)


class Outcome(str, Enum):
    """Semantically precise characterization of a file's empirical status."""

    VERIFIED = "VERIFIED"  # Tier I — reproducible, tests pass, method sound
    VERIFIED_METHOD = "VERIFIED_METHOD"  # Runs cleanly; suitable pipeline step
    WEAK = "WEAK"  # Heuristic / Tier II — works but not predictive
    FALSIFIED = "FALSIFIED"  # Tier III — logged zero-hit or explicit falsification
    REJECTED = "REJECTED"  # Tests fail or script errors
    SUPERSEDED = "SUPERSEDED"  # Retracted / replaced by newer work
    DEPRECATED = "DEPRECATED"  # Kept for audit trail only
    UNTESTED = "UNTESTED"  # No automated evidence gathered yet
    UNKNOWN = "UNKNOWN"  # Evidence inconclusive


class EvidenceTier(str, Enum):
    I = "I"
    II = "II"
    III = "III"
    NONE = "—"


@dataclass
class SpecIdentifier:
    """Hierarchical specification reference for quick file lookup."""

    system: str
    subsystem: str
    artifact: str

    @property
    def spec_id(self) -> str:
        return f"{self.system}/{self.subsystem}/{self.artifact}"

    def to_dict(self) -> dict[str, str]:
        return {
            "system": self.system,
            "subsystem": self.subsystem,
            "artifact": self.artifact,
            "spec_id": self.spec_id,
        }


@dataclass
class EvidenceRecord:
    """One piece of supporting evidence for an outcome classification."""

    source: str  # pytest | runstore | transcript | content | probe
    detail: str
    passed: bool = True
    metadata: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "source": self.source,
            "detail": self.detail,
            "passed": self.passed,
            "metadata": self.metadata,
        }


@dataclass
class SemanticHeader:
    """Structured semantics declaration written at the top of a file."""

    spec_id: SpecIdentifier
    outcome: Outcome
    tier: EvidenceTier
    summary: str
    evidence: list[EvidenceRecord] = field(default_factory=list)
    updated_at: str = ""
    updated_by: str = "agentflow.characterize"

    def to_dict(self) -> dict[str, Any]:
        return {
            "spec_id": self.spec_id.to_dict(),
            "outcome": self.outcome.value,
            "tier": self.tier.value,
            "summary": self.summary,
            "evidence": [e.to_dict() for e in self.evidence],
            "updated_at": self.updated_at,
            "updated_by": self.updated_by,
        }


@dataclass
class CharacterizationPolicy:
    """Write-guard and probe settings for the characterization agent."""

    allow_write_patterns: list[str] = field(default_factory=list)
    deny_write_patterns: list[str] = field(default_factory=list)
    dry_run_default: bool = False
    pytest_timeout: int = 120
    probe_cli_help: bool = True

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> CharacterizationPolicy:
        return cls(
            allow_write_patterns=[str(p) for p in data.get("allow_write_patterns", [])],
            deny_write_patterns=[str(p) for p in data.get("deny_write_patterns", [])],
            dry_run_default=bool(data.get("dry_run_default", False)),
            pytest_timeout=int(data.get("pytest_timeout", 120)),
            probe_cli_help=bool(data.get("probe_cli_help", True)),
        )

    def may_write(self, rel_path: str) -> bool:
        norm = rel_path.replace("\\", "/")
        for pattern in self.deny_write_patterns:
            if fnmatch.fnmatch(norm, pattern):
                return False
        if not self.allow_write_patterns:
            return True
        return any(fnmatch.fnmatch(norm, pattern) for pattern in self.allow_write_patterns)


@dataclass
class RegistryEntry:
    system_id: str
    system_name: str
    subsystem_id: str
    subsystem_name: str
    patterns: list[str]


@dataclass
class FileSemanticsRegistry:
    entries: list[RegistryEntry] = field(default_factory=list)
    version: int = 1

    @classmethod
    def load(cls, path: Path) -> FileSemanticsRegistry:
        raw = tomllib.loads(path.read_text(encoding="utf-8"))
        version = int(raw.get("version", 1))
        entries: list[RegistryEntry] = []
        for system in raw.get("systems", []):
            sys_id = str(system.get("id", "UNKNOWN"))
            sys_name = str(system.get("name", sys_id))
            subsystems = system.get("subsystems", [])
            if not subsystems and system.get("patterns"):
                subsystems = [
                    {
                        "id": "ROOT",
                        "name": sys_name,
                        "patterns": system.get("patterns", []),
                    }
                ]
            for sub in subsystems:
                entries.append(
                    RegistryEntry(
                        system_id=sys_id,
                        system_name=sys_name,
                        subsystem_id=str(sub.get("id", "ROOT")),
                        subsystem_name=str(sub.get("name", sub.get("id", "ROOT"))),
                        patterns=[str(p) for p in sub.get("patterns", [])],
                    )
                )
        return cls(entries=entries, version=version)

    def assign(self, rel_path: str) -> SpecIdentifier:
        norm = rel_path.replace("\\", "/")
        stem = Path(norm).stem.upper().replace("-", "_")
        for entry in self.entries:
            for pattern in entry.patterns:
                if fnmatch.fnmatch(norm, pattern):
                    return SpecIdentifier(
                        system=entry.system_id,
                        subsystem=entry.subsystem_id,
                        artifact=stem,
                    )
        return SpecIdentifier(system="UNCLASSIFIED", subsystem="ROOT", artifact=stem)


def _utc_now() -> str:
    return datetime.now(tz=timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _comment_prefix(path: Path) -> str:
    suffix = path.suffix.lower()
    if suffix in {".py", ".sh", ".yaml", ".yml", ".toml", ".af"}:
        return "#"
    if suffix in {".js", ".ts", ".tsx", ".cpp", ".c", ".h"}:
        return "//"
    return "#"


def format_header_block(header: SemanticHeader, comment: str = "#") -> str:
    """Render the governed template block agents should copy or call into."""
    lines = [
        f"{comment} ═══════════════════════════════════════════════════════════════",
        f"{comment} {HEADER_BEGIN}",
        f"{comment} SPEC-ID:     {header.spec_id.spec_id}",
        f"{comment} SYSTEM:      {header.spec_id.system} — registry subsystem {header.spec_id.subsystem}",
        f"{comment} OUTCOME:     {header.outcome.value}",
        f"{comment} TIER:        {header.tier.value}",
        f"{comment} SUMMARY:     {header.summary}",
    ]
    if header.evidence:
        lines.append(f"{comment} EVIDENCE:")
        for ev in header.evidence[:6]:
            mark = "PASS" if ev.passed else "FAIL"
            lines.append(f"{comment}   - [{mark}] {ev.source}: {ev.detail}")
        if len(header.evidence) > 6:
            lines.append(f"{comment}   - … {len(header.evidence) - 6} more")
    lines += [
        f"{comment} UPDATED:     {header.updated_at} by {header.updated_by}",
        f"{comment} {HEADER_END}",
        f"{comment} ═══════════════════════════════════════════════════════════════",
        "",
    ]
    return "\n".join(lines)


def parse_existing_header(text: str) -> dict[str, str]:
    """Extract fields from an existing semantics header if present."""
    match = _HEADER_BLOCK_RE.search(text)
    if not match:
        return {}
    block = match.group(0)
    fields: dict[str, str] = {}
    for key, value in _FIELD_RE.findall(block):
        fields[key] = value.strip()
    return fields


def apply_header(path: Path, header: SemanticHeader, root: Path) -> str:
    """Insert or replace the semantics block at the top of ``path``. Returns new text."""
    text = path.read_text(encoding="utf-8")
    prefix = _comment_prefix(path)
    block = format_header_block(header, comment=prefix)

    # Preserve shebang / encoding cookie before the semantics block.
    lines = text.splitlines(keepends=True)
    preserve: list[str] = []
    idx = 0
    while idx < len(lines):
        stripped = lines[idx].strip()
        if stripped.startswith("#!") or stripped in {"# -*- coding: utf-8 -*-", "# coding: utf-8"}:
            preserve.append(lines[idx])
            idx += 1
            continue
        break
    body = "".join(lines[idx:])
    body = _HEADER_BLOCK_RE.sub("", body, count=1)
    new_text = "".join(preserve) + block + body.lstrip("\n")
    return new_text


def load_characterization_policy(path: Path) -> tuple[PolicyDocument, CharacterizationPolicy]:
    raw = tomllib.loads(path.read_text(encoding="utf-8"))
    policy_doc = load_policy(path)
    char_section = raw.get("characterization", {})
    if not isinstance(char_section, dict):
        char_section = {}
    return policy_doc, CharacterizationPolicy.from_dict(char_section)


def _related_test_files(rel_path: str, root: Path) -> list[Path]:
    """Heuristic mapping from source file to pytest modules."""
    norm = rel_path.replace("\\", "/")
    stem = Path(norm).stem
    tests_dir = root / "tests"
    if not tests_dir.is_dir():
        return []

    candidates: list[Path] = []
    # Direct: tests/test_<stem>.py
    direct = tests_dir / f"test_{stem}.py"
    if direct.is_file():
        candidates.append(direct)

    # Partial stem tokens: analyze_set_bits -> test_set_bits
    parts = stem.split("_")
    if len(parts) > 1:
        partial = tests_dir / f"test_{'_'.join(parts[1:])}.py"
        if partial.is_file() and partial not in candidates:
            candidates.append(partial)
        partial2 = tests_dir / f"test_{'_'.join(parts[-2:])}.py"
        if partial2.is_file() and partial2 not in candidates:
            candidates.append(partial2)

    # Glob contains stem fragment
    fragment = stem.replace("analyze_", "").replace("backtest_", "")
    if fragment:
        for path in tests_dir.glob(f"test_*{fragment}*.py"):
            if path not in candidates:
                candidates.append(path)

    # Module path: kangaroo_solver/set_bits.py -> tests mentioning set_bits
    if "/" in norm:
        module_bit = Path(norm).stem
        for path in tests_dir.glob(f"test_*{module_bit}*.py"):
            if path not in candidates:
                candidates.append(path)

    return candidates[:5]


def _run_pytest(test_paths: Sequence[Path], root: Path, timeout: int) -> EvidenceRecord:
    if not test_paths:
        return EvidenceRecord(
            source="pytest",
            detail="no related test module found",
            passed=False,
            metadata={"tests": []},
        )
    rel_tests = [str(p.relative_to(root)) for p in test_paths]
    cmd = ["python3", "-m", "pytest", "-q", *rel_tests]
    try:
        proc = subprocess.run(
            cmd,
            cwd=str(root),
            capture_output=True,
            text=True,
            timeout=timeout,
        )
    except subprocess.TimeoutExpired:
        return EvidenceRecord(
            source="pytest",
            detail=f"timeout after {timeout}s on {', '.join(rel_tests)}",
            passed=False,
            metadata={"tests": rel_tests, "timeout": timeout},
        )
    except OSError as exc:
        return EvidenceRecord(
            source="pytest",
            detail=f"spawn failed: {exc}",
            passed=False,
            metadata={"tests": rel_tests},
        )

    output = (proc.stdout + proc.stderr).strip()
    tail = output.splitlines()[-1] if output else "no output"
    return EvidenceRecord(
        source="pytest",
        detail=f"{tail} ({', '.join(rel_tests)})",
        passed=proc.returncode == 0,
        metadata={
            "tests": rel_tests,
            "returncode": proc.returncode,
            "output_tail": tail,
        },
    )


def _probe_cli_help(path: Path, root: Path, timeout: int = 30) -> EvidenceRecord | None:
    if path.suffix != ".py":
        return None
    text = path.read_text(encoding="utf-8", errors="replace")
    if "argparse" not in text and "__main__" not in text:
        return None
    rel = str(path.relative_to(root))
    cmd = ["python3", rel, "--help"]
    try:
        proc = subprocess.run(
            cmd,
            cwd=str(root),
            capture_output=True,
            text=True,
            timeout=timeout,
        )
    except (subprocess.TimeoutExpired, OSError) as exc:
        return EvidenceRecord(
            source="probe",
            detail=f"--help probe failed: {exc}",
            passed=False,
            metadata={"cmd": " ".join(cmd)},
        )
    ok = proc.returncode == 0 or "usage:" in (proc.stdout + proc.stderr).lower()
    return EvidenceRecord(
        source="probe",
        detail=f"--help exit {proc.returncode}",
        passed=ok,
        metadata={"cmd": " ".join(cmd)},
    )


def _scan_content_signals(text: str) -> list[EvidenceRecord]:
    """Scan docstrings and line comments — not string literals in code bodies."""
    # Drop existing semantics header so we don't self-reference.
    body = _HEADER_BLOCK_RE.sub("", text, count=1)
    doc_match = re.search(r"^(\s*\"\"\"[\s\S]*?\"\"\"|^\s*'''[\s\S]*?''')", body, re.MULTILINE)
    comment_lines = [
        line for line in body.splitlines()[:60]
        if line.strip().startswith("#")
    ]
    scan_text = (doc_match.group(0) if doc_match else "") + "\n" + "\n".join(comment_lines)
    lower = scan_text.lower()
    records: list[EvidenceRecord] = []
    if re.search(r"\bfalsified\b", lower) and "tier iii" in lower:
        records.append(
            EvidenceRecord(
                source="content",
                detail="doc/comment documents Tier III falsification",
                passed=False,
            )
        )
    elif re.search(r"\boutcome:\s*falsified\b", lower):
        records.append(
            EvidenceRecord(
                source="content",
                detail="doc/comment declares OUTCOME: FALSIFIED",
                passed=False,
            )
        )
    if "superseded" in lower or "retracted" in lower:
        records.append(
            EvidenceRecord(
                source="content",
                detail="doc/comment mentions retraction/supersession",
                passed=False,
            )
        )
    if "tier iii" in lower or "tier 3" in lower:
        records.append(
            EvidenceRecord(
                source="content",
                detail="Tier III classification in doc/comment",
                passed=False,
            )
        )
    return records


def _scan_runstore(
    rel_path: str,
    store_path: str,
    limit: int = 200,
) -> list[EvidenceRecord]:
    if not Path(store_path).is_file():
        return []
    records: list[EvidenceRecord] = []
    store = RunStore(store_path)
    try:
        runs = store.list_runs(limit=limit)
    finally:
        store.close()

    needle = Path(rel_path).name
    for run in runs:
        run_id = run.get("id", "")
        store2 = RunStore(store_path)
        try:
            detail = store2.get_run(run_id)
        finally:
            store2.close()
        if not detail:
            continue
        for step in detail.get("steps", []):
            blob = json.dumps(step.get("output", ""), default=str)
            if needle not in blob and rel_path not in blob:
                continue
            status = step.get("status", "")
            records.append(
                EvidenceRecord(
                    source="runstore",
                    detail=f"run {run_id} step {step.get('action')}: {status}",
                    passed=status == "passed",
                    metadata={"run_id": run_id, "step": step.get("action")},
                )
            )
    return records[:10]


def _scan_transcript(path: Path, rel_path: str) -> list[EvidenceRecord]:
    if not path.is_file():
        return []
    text = path.read_text(encoding="utf-8", errors="replace")
    if rel_path not in text and Path(rel_path).name not in text:
        return []
    records: list[EvidenceRecord] = []
    if re.search(rf"pytest.*{re.escape(Path(rel_path).stem)}", text, re.I):
        if "passed" in text.lower() or "PASSED" in text:
            records.append(
                EvidenceRecord(
                    source="transcript",
                    detail="conversation references pytest pass",
                    passed=True,
                )
            )
        if "FAILED" in text or "failed" in text.lower():
            records.append(
                EvidenceRecord(
                    source="transcript",
                    detail="conversation references test failure",
                    passed=False,
                )
            )
    return records


def classify_outcome(evidence: list[EvidenceRecord]) -> tuple[Outcome, EvidenceTier, str]:
    """Derive outcome, tier, and one-line summary from collected evidence."""
    if not evidence:
        return Outcome.UNTESTED, EvidenceTier.NONE, "No automated or conversational evidence collected."

    by_source = {e.source: e for e in evidence}
    any_fail_pytest = any(e.source == "pytest" and not e.passed for e in evidence)
    any_pass_pytest = any(e.source == "pytest" and e.passed for e in evidence)
    content_falsified = any(e.source == "content" and "falsified" in e.detail.lower() for e in evidence)
    content_superseded = any(
        e.source == "content" and ("superseded" in e.detail.lower() or "retraction" in e.detail.lower())
        for e in evidence
    )
    tier_iii = any("tier iii" in e.detail.lower() for e in evidence if e.source == "content")
    probe_fail = any(e.source == "probe" and not e.passed for e in evidence)
    probe_ok = any(e.source == "probe" and e.passed for e in evidence)

    if content_superseded:
        return Outcome.SUPERSEDED, EvidenceTier.III, "Marked superseded or retracted in source or conversation."

    if content_falsified or tier_iii:
        return Outcome.FALSIFIED, EvidenceTier.III, "Logged falsification or Tier III signal in evidence."

    if any_fail_pytest:
        return Outcome.REJECTED, EvidenceTier.NONE, "Related pytest module failed or missing."

    if any_pass_pytest and probe_ok:
        return Outcome.VERIFIED_METHOD, EvidenceTier.I, "Pytest passed and CLI --help probe succeeded."

    if any_pass_pytest:
        return Outcome.VERIFIED, EvidenceTier.I, "Related pytest module passed."

    if probe_ok:
        return Outcome.VERIFIED_METHOD, EvidenceTier.II, "CLI script runs (--help); no pytest module linked."

    if probe_fail:
        return Outcome.REJECTED, EvidenceTier.NONE, "CLI probe failed."

    runstore_pass = [e for e in evidence if e.source == "runstore" and e.passed]
    if runstore_pass:
        return Outcome.VERIFIED_METHOD, EvidenceTier.II, "Audit ledger shows passing runbook/harness steps."

    return Outcome.UNKNOWN, EvidenceTier.NONE, "Evidence present but inconclusive for tier assignment."


@dataclass
class FileCharacterization:
    path: str
    header: SemanticHeader
    wrote: bool = False
    skipped_reason: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "path": self.path,
            "wrote": self.wrote,
            "skipped_reason": self.skipped_reason,
            "header": self.header.to_dict(),
        }


@dataclass
class CharacterizationReport:
    root: str
    files: list[FileCharacterization] = field(default_factory=list)
    dry_run: bool = False

    @property
    def written_count(self) -> int:
        return sum(1 for f in self.files if f.wrote)

    def to_dict(self) -> dict[str, Any]:
        return {
            "root": self.root,
            "dry_run": self.dry_run,
            "written_count": self.written_count,
            "files": [f.to_dict() for f in self.files],
        }


class EvidenceCollector:
    """Gather pytest, runstore, transcript, and content signals for one file."""

    def __init__(
        self,
        root: Path,
        store_path: str,
        char_policy: CharacterizationPolicy,
        transcript_path: Path | None = None,
    ) -> None:
        self.root = root
        self.store_path = store_path
        self.char_policy = char_policy
        self.transcript_path = transcript_path

    def collect(self, rel_path: str) -> list[EvidenceRecord]:
        path = self.root / rel_path
        if not path.is_file():
            return [
                EvidenceRecord(
                    source="content",
                    detail="file not found",
                    passed=False,
                )
            ]

        text = path.read_text(encoding="utf-8", errors="replace")
        evidence: list[EvidenceRecord] = []

        tests = _related_test_files(rel_path, self.root)
        evidence.append(
            _run_pytest(tests, self.root, self.char_policy.pytest_timeout)
        )

        if self.char_policy.probe_cli_help:
            probe = _probe_cli_help(path, self.root)
            if probe:
                evidence.append(probe)

        evidence.extend(_scan_content_signals(text))
        evidence.extend(_scan_runstore(rel_path, self.store_path))
        if self.transcript_path:
            evidence.extend(_scan_transcript(self.transcript_path, rel_path))

        return evidence


class CharacterizationEngine:
    """Classify files and optionally inject governed header blocks."""

    def __init__(
        self,
        root: Path,
        registry: FileSemanticsRegistry,
        char_policy: CharacterizationPolicy,
        store_path: str,
        transcript_path: Path | None = None,
    ) -> None:
        self.root = root.resolve()
        self.registry = registry
        self.char_policy = char_policy
        self.store_path = store_path
        self.transcript_path = transcript_path
        self.collector = EvidenceCollector(
            self.root, store_path, char_policy, transcript_path
        )

    def characterize_one(
        self,
        rel_path: str,
        *,
        write: bool = False,
        updated_by: str = "agentflow.characterize",
    ) -> FileCharacterization:
        norm = rel_path.replace("\\", "/")
        spec = self.registry.assign(norm)
        evidence = self.collector.collect(norm)
        outcome, tier, summary = classify_outcome(evidence)
        header = SemanticHeader(
            spec_id=spec,
            outcome=outcome,
            tier=tier,
            summary=summary,
            evidence=evidence,
            updated_at=_utc_now(),
            updated_by=updated_by,
        )

        wrote = False
        skipped = ""
        if write:
            if not self.char_policy.may_write(norm):
                skipped = "path denied by characterization policy"
            else:
                path = self.root / norm
                if path.is_file():
                    new_text = apply_header(path, header, self.root)
                    path.write_text(new_text, encoding="utf-8")
                    wrote = True
                else:
                    skipped = "file not found"
        return FileCharacterization(path=norm, header=header, wrote=wrote, skipped_reason=skipped)

    def characterize_paths(
        self,
        paths: Iterable[str],
        *,
        write: bool = False,
        updated_by: str = "agentflow.characterize",
    ) -> CharacterizationReport:
        report = CharacterizationReport(root=str(self.root), dry_run=not write)
        for rel in paths:
            report.files.append(
                self.characterize_one(rel, write=write, updated_by=updated_by)
            )
        return report


@dataclass
class SemanticContext:
    """Low-latency initialization bundle for characterization agents."""

    config: Config
    policy: PolicyDocument
    char_policy: CharacterizationPolicy
    registry: FileSemanticsRegistry
    engine: CharacterizationEngine

    def assign_spec_id(self, rel_path: str) -> SpecIdentifier:
        return self.registry.assign(rel_path.replace("\\", "/"))

    def characterize_paths(
        self,
        paths: Sequence[str],
        *,
        write: bool = False,
    ) -> CharacterizationReport:
        return self.engine.characterize_paths(paths, write=write)

    def format_template(self, header: SemanticHeader, path: str) -> str:
        return format_header_block(header, comment=_comment_prefix(Path(path)))


def bootstrap_characterization(
    *,
    config: Config | None = None,
    policy_path: str | None = None,
    registry_path: str | None = None,
    transcript_path: str | None = None,
) -> SemanticContext:
    """Policy-enforced fast init: registry + store + engine in one call.

    Contingency recognition: if the characterization policy file is missing,
    falls back to ``examples/policies/characterization.toml`` then default policy.
    """
    cfg = config or bootstrap()
    root = Path(cfg.project_root).resolve()

    policy_file = Path(
        policy_path or cfg.resolve("examples/policies/characterization.toml")
    )
    if not policy_file.is_file():
        policy_file = Path(cfg.resolve(cfg.policy_path or "examples/policies/default.toml"))

    policy_doc, char_policy = load_characterization_policy(policy_file)

    registry_file = Path(
        registry_path or cfg.resolve("specs/file_semantics_registry.toml")
    )
    registry = (
        FileSemanticsRegistry.load(registry_file)
        if registry_file.is_file()
        else FileSemanticsRegistry()
    )

    transcript = Path(transcript_path) if transcript_path else None
    if transcript and not transcript.is_file():
        env_transcript = __import__("os").environ.get("AGENTFLOW_TRANSCRIPT_PATH", "")
        if env_transcript:
            transcript = Path(env_transcript)

    engine = CharacterizationEngine(
        root=root,
        registry=registry,
        char_policy=char_policy,
        store_path=cfg.store_abs(),
        transcript_path=transcript if transcript and transcript.is_file() else None,
    )

    return SemanticContext(
        config=cfg,
        policy=policy_doc,
        char_policy=char_policy,
        registry=registry,
        engine=engine,
    )


# Governed template snippet for agent copy/paste (documented constant).
INIT_TEMPLATE = """
# Call into the characterization stack (low-latency bootstrap):
#
#   from agentflow.file_semantics import bootstrap_characterization
#   ctx = bootstrap_characterization()
#   spec = ctx.assign_spec_id("analyze_set_bits.py")
#   report = ctx.characterize_paths([spec.spec_id.split("/")[-1] + ".py"], write=False)
#
# Policy enforcement: writes require path allow-list in
# examples/policies/characterization.toml [characterization] section.
"""
