import pytest

from agentflow.context import RunContext
from agentflow.harness import Harness
from agentflow.nsv import (
    CompoundNSV,
    NSVDefinitions,
    PrimitiveNSV,
    ports_compatible,
)

DEFS = {
    "primitives": {
        "BEGIN": {"in": "void", "out": "session", "kind": "lifecycle"},
        "GATEWAY": {"in": "session", "out": "channel", "kind": "gateway"},
        "ZERO": {"in": "channel", "out": "channel", "kind": "transform"},
        "TRANSFER": {"in": "channel", "out": "receipt", "kind": "transfer"},
        "VERIFY": {"in": "receipt", "out": "report", "kind": "verify"},
        "ARCHIVE": {"in": "report", "out": "void", "kind": "archive"},
    },
    "compounds": {
        "BEGIN_GATEWAY_ZERO_TRANSFER": {"steps": ["BEGIN", "GATEWAY", "ZERO", "TRANSFER"]},
        "GATEWAY_ZERO_TRANSFER": {"steps": ["GATEWAY", "ZERO", "TRANSFER"]},
        "VERIFY_ARCHIVE": {"steps": ["VERIFY", "ARCHIVE"]},
        "BEGIN_GATEWAY": {},  # auto-decomposed from the name
    },
}


def _defs() -> NSVDefinitions:
    return NSVDefinitions.from_dict(DEFS)


def test_ports_compatible_rules():
    assert ports_compatible("receipt", "receipt")
    assert not ports_compatible("receipt", "session")
    assert ports_compatible("any", "session")
    assert ports_compatible("receipt", "any")
    assert not ports_compatible("void", "session")


def test_compound_decomposes_into_primitives():
    defs = _defs()
    assert defs.decompose("BEGIN_GATEWAY_ZERO_TRANSFER") == [
        "BEGIN",
        "GATEWAY",
        "ZERO",
        "TRANSFER",
    ]
    # A primitive decomposes to itself.
    assert defs.decompose("GATEWAY") == ["GATEWAY"]


def test_auto_decompose_from_name_when_steps_omitted():
    defs = _defs()
    assert defs.decompose("BEGIN_GATEWAY") == ["BEGIN", "GATEWAY"]


def test_compound_ports_are_endpoints():
    defs = _defs()
    assert defs.ports_of("BEGIN_GATEWAY_ZERO_TRANSFER") == ("void", "receipt")
    assert defs.ports_of("VERIFY_ARCHIVE") == ("receipt", "void")


def test_valid_definitions_have_no_problems():
    assert _defs().validate() == []


def test_validate_flags_incompatible_compound():
    bad = {
        "primitives": {
            "A": {"in": "void", "out": "x"},
            "B": {"in": "y", "out": "z"},  # expects y, gets x
        },
        "compounds": {"A_B": {"steps": ["A", "B"]}},
    }
    problems = NSVDefinitions.from_dict(bad).validate()
    assert any("incompatible" in p for p in problems)


def test_validate_flags_unknown_primitive():
    bad = {
        "primitives": {"A": {"in": "void", "out": "x"}},
        "compounds": {"A_GHOST": {"steps": ["A", "GHOST"]}},
    }
    problems = NSVDefinitions.from_dict(bad).validate()
    assert any("undefined" in p or "unknown" in p for p in problems)


def test_validate_flags_name_collision():
    bad = {
        "primitives": {"BEGIN": {"in": "void", "out": "session"}},
        "compounds": {"BEGIN": {"steps": ["BEGIN"]}},
    }
    problems = NSVDefinitions.from_dict(bad).validate()
    assert any("collision" in p for p in problems)


def test_compatibility_accepts_matching_ports():
    defs = _defs()
    # BEGIN_GATEWAY_ZERO_TRANSFER emits a receipt; VERIFY_ARCHIVE consumes one.
    assert defs.compatible("BEGIN_GATEWAY_ZERO_TRANSFER", "VERIFY_ARCHIVE")
    # ...but it cannot feed GATEWAY_ZERO_TRANSFER (which wants a session).
    assert not defs.compatible("BEGIN_GATEWAY_ZERO_TRANSFER", "GATEWAY_ZERO_TRANSFER")


def test_compatible_consumers_listing():
    defs = _defs()
    consumers = defs.compatible_consumers("BEGIN_GATEWAY_ZERO_TRANSFER")
    assert "VERIFY_ARCHIVE" in consumers
    assert "VERIFY" in consumers  # primitive consumer of `receipt`
    assert "GATEWAY_ZERO_TRANSFER" not in consumers


def test_registry_has_primitives_and_compounds_alongside():
    registry = _defs().build_registry()
    assert registry.has("BEGIN")  # primitive
    assert registry.has("BEGIN_GATEWAY_ZERO_TRANSFER")  # compound
    ctx = RunContext()
    out = registry.get("BEGIN_GATEWAY_ZERO_TRANSFER")(ctx)
    assert out.ok
    assert out.output["steps"] == ["BEGIN", "GATEWAY", "ZERO", "TRANSFER"]
    assert out.output["out"] == "receipt"


def test_compound_runs_through_harness_as_flow():
    defs = _defs()
    harness = Harness(defs.to_spec(), registry=defs.build_registry())
    report = harness.run_flow("BEGIN_GATEWAY_ZERO_TRANSFER", RunContext())
    assert report.passed
    assert [o.action for o in report.outcomes] == ["BEGIN", "GATEWAY", "ZERO", "TRANSFER"]
    assert all(o.status == "passed" for o in report.outcomes)


def test_primitive_process_rejects_incompatible_upstream():
    defs = _defs()
    registry = defs.build_registry()
    ctx = RunContext()
    # Seed an incompatible upstream payload (a session feeding TRANSFER, which
    # wants a channel) and confirm the link wrapper fails closed.
    ctx.set("nsv.last", {"type": "session", "value": "x", "from": "BEGIN"})
    result = registry.get("TRANSFER")(ctx)
    assert not result.ok
    assert "port mismatch" in (result.error or "")


def test_load_from_toml_and_json(tmp_path):
    import json

    toml_text = (
        '[primitives.A]\nin = "void"\nout = "x"\n\n'
        '[compounds.A_ONLY]\nsteps = ["A"]\n'
    )
    p = tmp_path / "defs.toml"
    p.write_text(toml_text)
    defs = NSVDefinitions.load(str(p))
    assert defs.is_primitive("A") and defs.is_compound("A_ONLY")

    j = tmp_path / "defs.json"
    j.write_text(json.dumps({"primitives": {"A": {"in": "void", "out": "x"}}, "compounds": {}}))
    defs2 = NSVDefinitions.load(str(j))
    assert defs2.is_primitive("A")


def test_dataclasses_construct_directly():
    prim = PrimitiveNSV(name="X", in_type="a", out_type="b")
    assert prim.in_port == "a" and prim.out_port == "b"
    comp = CompoundNSV(name="X_Y", steps=("X", "Y"))
    assert comp.steps == ("X", "Y")


def test_reference_dict_defines_every_nsv_explicitly():
    defs = _defs()
    ref = defs.reference_dict()
    prim_names = {p["name"] for p in ref["primitives"]}
    comp_names = {c["name"] for c in ref["composites"]}
    assert prim_names == set(defs.primitives)
    assert comp_names == set(defs.compounds)
    bgzt = next(c for c in ref["composites"] if c["name"] == "BEGIN_GATEWAY_ZERO_TRANSFER")
    assert bgzt["in"] == "void" and bgzt["out"] == "receipt"
    assert bgzt["decomposition"] == ["BEGIN", "GATEWAY", "ZERO", "TRANSFER"]
    assert "VERIFY_ARCHIVE" in bgzt["accepted_by"]


def test_reference_markdown_lists_primitives_and_composites():
    md = _defs().to_reference_markdown(title="My NSVs")
    assert md.startswith("# My NSVs")
    assert "## Primitives" in md and "## Composites" in md
    assert "BEGIN_GATEWAY_ZERO_TRANSFER" in md
    assert "void -> receipt" in md


def test_from_spec_defines_every_name():
    from agentflow.schema import Component, Flow, Spec

    spec = Spec()
    spec.add_component(Component(name="BEGIN_GATEWAY_ZERO_TRANSFER"))
    spec.add_component(Component(name="KEY_NODE_5_HASH_2"))  # numeric segment
    spec.add_flow(Flow(name="f1", stages=["ANALYZE", "REPORT"]))  # single-token stages

    defs = NSVDefinitions.from_spec(spec)
    # Composites for multi-segment names, primitives for each segment + single tokens.
    assert defs.is_compound("BEGIN_GATEWAY_ZERO_TRANSFER")
    assert defs.decompose("BEGIN_GATEWAY_ZERO_TRANSFER") == [
        "BEGIN",
        "GATEWAY",
        "ZERO",
        "TRANSFER",
    ]
    assert defs.is_compound("KEY_NODE_5_HASH_2")
    assert defs.is_primitive("5")  # numeric node-id segment is a primitive
    assert defs.is_primitive("ANALYZE") and defs.is_primitive("REPORT")
    # Derived definitions are internally consistent.
    assert defs.validate() == []


def test_to_toml_round_trips():
    from agentflow.schema import Component, Spec

    spec = Spec()
    spec.add_component(Component(name="BEGIN_GATEWAY_ZERO_TRANSFER"))
    defs = NSVDefinitions.from_spec(spec)
    reloaded = NSVDefinitions.from_toml(defs.to_toml())
    assert set(reloaded.primitives) == set(defs.primitives)
    assert set(reloaded.compounds) == set(defs.compounds)
    assert reloaded.decompose("BEGIN_GATEWAY_ZERO_TRANSFER") == defs.decompose(
        "BEGIN_GATEWAY_ZERO_TRANSFER"
    )


def test_shipped_life_framework_definitions_are_valid():
    import os

    path = os.path.join(
        os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
        "specs",
        "life_framework_nsv.toml",
    )
    if not os.path.exists(path):
        pytest.skip("life_framework_nsv.toml not present")
    defs = NSVDefinitions.load(path)
    assert defs.validate() == []
    assert defs.is_compound("BEGIN_GATEWAY_ZERO_TRANSFER")


def test_scaffold_package_is_importable_and_runs(tmp_path):
    import importlib
    import sys

    from agentflow.registry import ProcessRegistry

    defs = _defs()
    summary = defs.write_package(str(tmp_path), package_name="nsv_pkg")
    assert summary["primitives"] == len(defs.primitives)
    assert summary["composites"] == len(defs.compounds)

    sys.path.insert(0, str(tmp_path))
    try:
        pkg = importlib.import_module("nsv_pkg")
        importlib.reload(pkg)
        registry = ProcessRegistry.from_module(pkg)
        assert registry.has("BEGIN")
        assert registry.has("BEGIN_GATEWAY_ZERO_TRANSFER")
        ctx = RunContext()
        result = registry.get("BEGIN_GATEWAY_ZERO_TRANSFER")(ctx)
        assert result.ok
        assert result.output["steps"] == ["BEGIN", "GATEWAY", "ZERO", "TRANSFER"]
    finally:
        sys.path.remove(str(tmp_path))
        for mod in list(sys.modules):
            if mod == "nsv_pkg" or mod.startswith("nsv_pkg."):
                del sys.modules[mod]
