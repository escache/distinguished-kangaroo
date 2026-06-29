import pytest

from agentflow.cli import _load_spec
from agentflow.parser import parse_text
from agentflow.schema import Spec


FLOW_SAMPLE = """
DETECT -> ANALYZE -> REPORT
"""


def test_spec_roundtrips_through_toml():
    spec = parse_text(FLOW_SAMPLE)
    restored = Spec.from_toml(spec.to_toml())
    assert set(restored.components) == set(spec.components)
    assert [f.stages for f in restored.flows] == [f.stages for f in spec.flows]


def test_rejects_json_spec_for_harness(tmp_path):
    path = tmp_path / "spec.json"
    path.write_text('{"components": {}, "flows": []}', encoding="utf-8")
    with pytest.raises(ValueError, match="JSON specs are not supported"):
        _load_spec(str(path))
