"""Security and argv-construction tests for the local research console."""

from pathlib import Path

import pytest

from console.server import build_argv, resolve_artifact
from console.tools import BY_ID


def test_build_argv_validates_positionals_flags_and_defaults():
    tool = BY_ID["pwsk-demo"]
    argv = build_argv(tool, {"show_prior": True})
    assert argv[:2] == [".venv/bin/python", "demo_pwsk.py"]
    assert "--show-prior" in argv
    assert "--bits" in argv and argv[argv.index("--bits") + 1] == "18"
    assert "--empirical" not in argv

    positional = build_argv(BY_ID["decompose-tier"], {"n": 135})
    assert positional[-1] == "135"


def test_build_argv_rejects_invalid_parameters():
    tool = BY_ID["decompose-tier"]
    with pytest.raises(ValueError, match="unknown params"):
        build_argv(tool, {"n": 135, "oops": True})
    with pytest.raises(ValueError, match="missing required"):
        build_argv(BY_ID["decompose-delta2"], {"puzzle": 135})
    with pytest.raises(ValueError, match="must be an integer"):
        build_argv(tool, {"n": "not-an-int"})
    with pytest.raises(ValueError, match="must be one of"):
        build_argv(BY_ID["ctheory-run"], {"mode": "invalid"})


def test_unknown_tool_id_is_rejected():
    assert BY_ID.get("not-a-real-tool") is None


def test_artifact_path_guard():
    real = Path("output/PUZZLE_STATUS_NOTE.md")
    assert real.is_file()
    assert resolve_artifact("PUZZLE_STATUS_NOTE.md") == real.resolve()
    assert resolve_artifact("../pyproject.toml") is None
    assert resolve_artifact("/etc/passwd") is None
