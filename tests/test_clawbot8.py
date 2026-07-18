"""Unit tests for clawbot8 helpers (no network)."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import clawbot8 as cb  # noqa: E402


def test_parse_text_tool_calls_xml_shell():
    text = (
        '<tool_call>run_shell<arg_key>command</arg_key>'
        "<arg_value>echo hello</arg_value></tool_call>"
    )
    calls = cb.parse_text_tool_calls(text)
    assert len(calls) == 1
    assert calls[0].name == "run_shell"
    assert calls[0].arguments["command"] == "echo hello"


def test_parse_text_tool_calls_code_block():
    text = "```bash\nls -la\n```"
    calls = cb.parse_text_tool_calls(text)
    assert len(calls) == 1
    assert calls[0].arguments["command"] == "ls -la"


def test_parse_text_tool_calls_json():
    text = '{"name": "read_file", "arguments": {"path": "/etc/hosts"}}'
    calls = cb.parse_text_tool_calls(text)
    assert len(calls) == 1
    assert calls[0].name == "read_file"
    assert calls[0].arguments["path"] == "/etc/hosts"


def test_parse_fix_json():
    assert cb.parse_fix_json('{"command": "apt install foo"}') == "apt install foo"
    assert cb.parse_fix_json('{"status": "no_fix"}') is None


def test_is_dangerous_command():
    assert cb.is_dangerous_command("rm -rf /")
    assert not cb.is_dangerous_command("ls -la")


def test_looks_like_path():
    assert cb.looks_like_path("./foo.txt")
    assert cb.looks_like_path("/tmp/x")
    assert not cb.looks_like_path("hello")


def test_detect_file_read_request_skips_slash_commands():
    assert cb.detect_file_read_request("/help") is None


def test_detect_file_read_request_path_like():
    assert cb.detect_file_read_request("read ./README.md") == str(
        (Path.cwd() / "README.md").resolve()
    )


def test_read_file_with_offset(tmp_path: Path):
    sample = tmp_path / "sample.txt"
    sample.write_text("line1\nline2\nline3\n", encoding="utf-8")
    state = cb.SessionState(cwd=tmp_path)
    out = cb.read_file_content("sample.txt", state, offset=2, limit=1)
    assert "line2" in out
    assert "line1" not in out


def test_write_file_content(tmp_path: Path):
    state = cb.SessionState(cwd=tmp_path)
    result = cb.write_file_content("out.txt", "hello", state)
    assert "OK" in result
    assert (tmp_path / "out.txt").read_text(encoding="utf-8") == "hello"


def test_save_and_load_session(tmp_path: Path):
    path = tmp_path / "session.json"
    state = cb.SessionState(cwd=tmp_path, current_system="coding")
    messages = [{"role": "system", "content": "x"}, {"role": "user", "content": "hi"}]
    cb.save_session(path, "openrouter/free", messages, state)
    loaded = cb.load_session(path)
    assert loaded is not None
    model, msgs, loaded_state = loaded
    assert model == "openrouter/free"
    assert len(msgs) == 2
    assert loaded_state.current_system == "coding"
    assert loaded_state.cwd == tmp_path.resolve()
