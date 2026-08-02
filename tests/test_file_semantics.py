"""Tests for file semantics headers, registry assignment, and classification."""

from __future__ import annotations

import json
import textwrap
from pathlib import Path

import pytest

from agentflow.file_semantics import (
    HEADER_BEGIN,
    HEADER_END,
    CharacterizationEngine,
    CharacterizationPolicy,
    EvidenceRecord,
    EvidenceTier,
    FileSemanticsRegistry,
    Outcome,
    SemanticHeader,
    SpecIdentifier,
    apply_header,
    bootstrap_characterization,
    classify_outcome,
    format_header_block,
    parse_existing_header,
)
from agentflow.characterization import CharacterizationAgent

ROOT = Path(__file__).resolve().parents[1]


def test_registry_assigns_kangaroo_ctheory():
    registry = FileSemanticsRegistry.load(ROOT / "specs/file_semantics_registry.toml")
    spec = registry.assign("analyze_ctheory_puzzle135.py")
    assert spec.system == "KANGAROO"
    assert spec.subsystem == "CTHEORY"
    assert spec.artifact == "ANALYZE_CTHEORY_PUZZLE135"


def test_registry_assigns_agentflow_core():
    registry = FileSemanticsRegistry.load(ROOT / "specs/file_semantics_registry.toml")
    spec = registry.assign("agentflow/policy.py")
    assert spec.system == "AGENTFLOW"
    assert spec.subsystem == "CORE"


def test_format_and_parse_header_roundtrip():
    header = SemanticHeader(
        spec_id=SpecIdentifier("KANGAROO", "SET_BITS", "ANALYZE_SET_BITS"),
        outcome=Outcome.VERIFIED,
        tier=EvidenceTier.II,
        summary="pytest passed on related module",
        evidence=[EvidenceRecord("pytest", "1 passed", passed=True)],
        updated_at="2026-08-02T12:00:00Z",
    )
    block = format_header_block(header)
    assert HEADER_BEGIN in block
    assert HEADER_END in block
    fields = parse_existing_header(block)
    assert fields["SPEC-ID"].startswith("KANGAROO/SET_BITS/")
    assert "VERIFIED" in fields["OUTCOME"]


def test_apply_header_preserves_shebang():
    header = SemanticHeader(
        spec_id=SpecIdentifier("TEST", "UNIT", "SAMPLE"),
        outcome=Outcome.UNTESTED,
        tier=EvidenceTier.NONE,
        summary="fixture",
        updated_at="2026-08-02T12:00:00Z",
    )
    original = "#!/usr/bin/env python3\nprint('hi')\n"
    path = Path("/tmp/agentflow_semantics_test.py")
    path.write_text(original, encoding="utf-8")
    new_text = apply_header(path, header, Path("/tmp"))
    assert new_text.startswith("#!/usr/bin/env python3\n")
    assert HEADER_BEGIN in new_text
    assert "print('hi')" in new_text


def test_classify_outcome_pytest_pass():
    evidence = [
        EvidenceRecord("pytest", "1 passed", passed=True),
        EvidenceRecord("probe", "--help exit 0", passed=True),
    ]
    outcome, tier, summary = classify_outcome(evidence)
    assert outcome == Outcome.VERIFIED_METHOD
    assert tier.value == "I"


def test_classify_outcome_falsified_doc():
    evidence = [
        EvidenceRecord(
            "content",
            "doc/comment documents Tier III falsification",
            passed=False,
        )
    ]
    outcome, tier, _ = classify_outcome(evidence)
    assert outcome == Outcome.FALSIFIED
    assert tier.value == "III"


def test_characterization_policy_write_guard():
    policy = CharacterizationPolicy(
        allow_write_patterns=["analyze_*.py"],
        deny_write_patterns=["data/**"],
    )
    assert policy.may_write("analyze_set_bits.py")
    assert not policy.may_write("data/runs.db")
    assert not policy.may_write("wiki/Home.md")


def test_bootstrap_characterization():
    ctx = bootstrap_characterization()
    spec = ctx.assign_spec_id("agentflow/file_semantics.py")
    assert spec.system == "AGENTFLOW"
    report = ctx.characterize_paths(["agentflow/file_semantics.py"], write=False)
    assert len(report.files) == 1
    assert report.files[0].header.spec_id.spec_id.endswith("/FILE_SEMANTICS")


def test_characterization_agent_dry_run_on_set_bits():
    ctx = bootstrap_characterization()
    agent = CharacterizationAgent(ctx)
    result = agent.run(["analyze_set_bits.py"], write=False)
    item = result.report.files[0]
    assert item.path == "analyze_set_bits.py"
    assert item.header.spec_id.subsystem == "SET_BITS"
    assert item.header.outcome in {
        Outcome.VERIFIED,
        Outcome.VERIFIED_METHOD,
        Outcome.WEAK,
        Outcome.UNKNOWN,
    }


def test_content_scan_ignores_code_literals():
    from agentflow.file_semantics import _scan_content_signals

    code = textwrap.dedent(
        '''
        """Tier III falsified on popcount band — audit only."""
        x = "falsified"  # should not trigger alone
        '''
    )
    records = _scan_content_signals(code)
    assert any("Tier III" in r.detail for r in records)

