import importlib
import sys

from agentflow.context import RunContext
from agentflow.registry import ProcessRegistry
from agentflow.scaffold import build_catalog, generate_registry, write_package
from agentflow.schema import Component, Flow, Spec


def _spec():
    spec = Spec()
    spec.add_component(Component(name="BUFFER_VERIFY_SEQUENCE", kind="buffer", verify=["c1"]))
    spec.add_component(Component(name="KEY_UNIFORM_VERIFY", kind="key"))
    # Flow with conceptual actions plus casing/plural duplicates.
    spec.add_flow(Flow(name="f1", stages=["AUDIT", "Audit", "Audits", "REPORT"]))
    spec.add_flow(Flow(name="f2", stages=["BUFFER_VERIFY_SEQUENCE", "KEY_UNIFORM_VERIFY"]))
    return spec


def test_catalog_covers_components_and_actions():
    catalog = build_catalog(_spec())
    names = {e.name for e in catalog}
    assert "BUFFER_VERIFY_SEQUENCE" in names
    assert "REPORT" in names  # a bare action verb is first-class now
    assert "AUDIT" in names


def test_casing_and_plurals_collapse_to_one_action():
    catalog = build_catalog(_spec())
    audit = next(e for e in catalog if e.name == "AUDIT")
    # AUDIT / Audit / Audits all map to the single canonical AUDIT.
    assert set(audit.aliases) >= {"AUDIT", "Audit", "Audits"}
    assert sum(1 for e in catalog if e.name == "AUDIT") == 1


def test_generated_registry_runs_every_action():
    spec = _spec()
    registry = generate_registry(spec)
    ctx = RunContext()
    for entry in build_catalog(spec):
        result = registry.get(entry.name)(ctx)
        assert result.ok
    # Aliases resolve to the same process.
    assert registry.has("Audits")
    assert registry.canonical("Audits") == "AUDIT"


def test_component_verify_carried_into_catalog():
    catalog = build_catalog(_spec())
    entry = next(e for e in catalog if e.name == "BUFFER_VERIFY_SEQUENCE")
    assert "c1" in entry.verify
    assert entry.is_component


def test_write_package_is_importable_and_round_trips(tmp_path):
    spec = _spec()
    summary = write_package(spec, str(tmp_path))
    assert summary["processes"] == len(build_catalog(spec))

    sys.path.insert(0, str(tmp_path))
    try:
        processes = importlib.import_module("processes")
        importlib.reload(processes)
        registry = ProcessRegistry.from_module(processes)
        assert len(registry) == summary["processes"]
        ctx = RunContext()
        result = registry.get("AUDIT")(ctx)
        assert result.ok
    finally:
        sys.path.remove(str(tmp_path))
        for mod in list(sys.modules):
            if mod == "processes" or mod.startswith("processes."):
                del sys.modules[mod]
