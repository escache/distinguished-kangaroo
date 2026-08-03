"""Characterization agent — orchestrates file semantics annotation runs.

The agent gathers evidence (pytest, runstore, optional transcript), classifies
each file's empirical outcome, assigns SPEC-IDs from the registry, and injects
governed header blocks. Policy enforcement gates which paths may be written.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Iterable, Sequence

from .file_semantics import (
    CharacterizationReport,
    SemanticContext,
    bootstrap_characterization,
)


@dataclass
class CharacterizationAgentReport:
    """Aggregate result of a characterization sweep."""

    report: CharacterizationReport
    policy_environment: str = ""
    blocked_paths: list[str] = field(default_factory=list)

    @property
    def summary(self) -> str:
        total = len(self.report.files)
        written = self.report.written_count
        outcomes = {f.header.outcome.value for f in self.report.files}
        return (
            f"characterized {total} file(s), wrote {written} header(s), "
            f"outcomes: {', '.join(sorted(outcomes))}"
        )

    def to_dict(self) -> dict:
        return {
            "summary": self.summary,
            "policy_environment": self.policy_environment,
            "blocked_paths": self.blocked_paths,
            "report": self.report.to_dict(),
        }


class CharacterizationAgent:
    """Agent that reads files, checks evidence, and annotates semantics headers."""

    def __init__(self, ctx: SemanticContext | None = None) -> None:
        self.ctx = ctx or bootstrap_characterization()

    def expand_globs(self, patterns: Sequence[str]) -> list[str]:
        """Expand glob patterns relative to project root."""
        root = Path(self.ctx.config.project_root).resolve()
        paths: list[str] = []
        seen: set[str] = set()
        for pattern in patterns:
            if any(ch in pattern for ch in "*?[]"):
                for path in sorted(root.glob(pattern)):
                    if path.is_file():
                        rel = str(path.relative_to(root)).replace("\\", "/")
                        if rel not in seen:
                            seen.add(rel)
                            paths.append(rel)
            else:
                norm = pattern.replace("\\", "/")
                if norm not in seen:
                    seen.add(norm)
                    paths.append(norm)
        return paths

    def run(
        self,
        paths: Iterable[str],
        *,
        write: bool = False,
        updated_by: str = "agentflow.characterize",
    ) -> CharacterizationAgentReport:
        expanded = self.expand_globs(list(paths))
        blocked: list[str] = []
        allowed: list[str] = []
        for rel in expanded:
            if write and not self.ctx.char_policy.may_write(rel):
                blocked.append(rel)
            else:
                allowed.append(rel)

        char_report = self.ctx.engine.characterize_paths(
            allowed,
            write=write,
            updated_by=updated_by,
        )
        for rel in blocked:
            char_report.files.append(
                self.ctx.engine.characterize_one(
                    rel,
                    write=False,
                    updated_by=updated_by,
                )
            )
            if char_report.files:
                last = char_report.files[-1]
                last.skipped_reason = "write denied by characterization policy"
                last.wrote = False

        return CharacterizationAgentReport(
            report=char_report,
            policy_environment=self.ctx.policy.environment,
            blocked_paths=blocked,
        )


def run_characterization_cli(
    paths: Sequence[str],
    *,
    write: bool = False,
    json_output: bool = False,
    policy_path: str | None = None,
    registry_path: str | None = None,
    transcript_path: str | None = None,
) -> int:
    """CLI entry: characterize paths and optionally write headers."""
    ctx = bootstrap_characterization(
        policy_path=policy_path,
        registry_path=registry_path,
        transcript_path=transcript_path,
    )
    agent = CharacterizationAgent(ctx)
    result = agent.run(paths, write=write)

    if json_output:
        print(json.dumps(result.to_dict(), indent=2))
    else:
        print(result.summary)
        for item in result.report.files:
            h = item.header
            status = "WRITTEN" if item.wrote else ("SKIP" if item.skipped_reason else "dry-run")
            print(
                f"  [{status}] {item.path} → {h.spec_id.spec_id} "
                f"({h.outcome.value}, tier {h.tier.value})"
            )
            if item.skipped_reason:
                print(f"           reason: {item.skipped_reason}")
            print(f"           {h.summary}")

    if any(f.header.outcome.value == "REJECTED" for f in result.report.files):
        return 2
    return 0
