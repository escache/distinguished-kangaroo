#!/usr/bin/env python3
"""
Clawbot8 - Interactive AI harness with tool execution and agent loop.

Supports slash commands, natural-language file reads, native tool calls,
and text-based tool-call parsing for models that emit shell tags in output.
"""

from __future__ import annotations

import argparse
import atexit
import json
import os
import random
import re
import subprocess
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable

try:
    from openai import OpenAI
except ImportError:
    print("Missing dependency: openai")
    print()
    print("Install with:")
    print("  python3 -m pip install -r clawbot-requirements.txt")
    print("  python3 clawbot8.py")
    raise SystemExit(1) from None

# ====================== CONFIGURATION ======================

SITE_URL = "https://github.com/accessor-io/access0r"
SITE_NAME = "Clawbot8"
DEFAULT_SESSION_FILE = Path.home() / ".clawbot8_session.json"
HISTORY_FILE = Path.home() / ".clawbot8_history"

MAX_OUTPUT_TOKENS = 24_000
TEMPERATURE = 0.7
MAX_CONTEXT_MESSAGES = 3_000
RETRY_ATTEMPTS = 3
FALLBACK_MODEL = "openrouter/free"
MAX_AGENT_STEPS = 100
COMMAND_TIMEOUT = 360
MAX_FILE_BYTES = 512_000
MAX_TOOL_OUTPUT_CHARS = 32_000
MAX_LIST_DIR_ENTRIES = 500
MAX_SEARCH_RESULTS = 100

FREE_MODELS = {
    "1": {"id": "openrouter/free", "name": "OpenRouter Free Router"},
    "2": {"id": "nvidia/nemotron-3-ultra-550b-a55b:free", "name": "Nemotron 3 Ultra"},
    "3": {"id": "cohere/north-mini-code:free", "name": "North Mini Code"},
    "4": {"id": "nvidia/nemotron-3-super-120b-a12b:free", "name": "Nemotron 3 Super"},
    "5": {"id": "google/gemma-4-31b-it:free", "name": "Gemma 4 31B"},
}

FIX_MODEL = "google/gemma-4-31b-it:free"

DANGEROUS_COMMAND_PATTERNS = [
    re.compile(r"\brm\s+(-[^\s]*\s+)*-[^\s]*r", re.IGNORECASE),
    re.compile(r"\brm\s+-[^\s]*f", re.IGNORECASE),
    re.compile(r":\(\)\s*\{\s*:\|\:&\s*\}\s*;", re.IGNORECASE),
    re.compile(r"\bmkfs\.", re.IGNORECASE),
    re.compile(r"\bdd\s+if=/dev/", re.IGNORECASE),
    re.compile(r">\s*/dev/sd[a-z]", re.IGNORECASE),
    re.compile(r"\bchmod\s+-R\s+777\s+/", re.IGNORECASE),
]

SYSTEM_PROMPTS = {
    "default": (
        "You are Clawbot8, a precise, professional, and highly capable AI assistant. "
        "Tools: run_shell, read_file, write_file, list_dir, search_files. "
        "Use tools to inspect the environment, read/write files, search code, or run commands. "
        "Do not pretend to run commands in plain text — call the tools instead."
    ),
    "security": (
        "You are Clawbot8 in Security Mode. Focus on vulnerability analysis. "
        "Use run_shell, read_file, write_file, list_dir, and search_files when inspecting the system."
    ),
    "coding": (
        "You are Clawbot8 in Coding Mode. Provide clean, efficient code. "
        "Use tools to explore, search, and modify the codebase when needed."
    ),
}

TOOL_DEFINITIONS = [
    {
        "type": "function",
        "function": {
            "name": "run_shell",
            "description": "Execute a shell command and return stdout/stderr.",
            "parameters": {
                "type": "object",
                "properties": {
                    "command": {"type": "string", "description": "Shell command to execute."},
                },
                "required": ["command"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "read_file",
            "description": "Read file contents, optionally a line range.",
            "parameters": {
                "type": "object",
                "properties": {
                    "path": {"type": "string", "description": "Absolute or ~-expanded file path."},
                    "offset": {"type": "integer", "description": "1-based start line (optional)."},
                    "limit": {"type": "integer", "description": "Max lines to read (optional)."},
                },
                "required": ["path"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "write_file",
            "description": "Write text to a file (creates parent dirs). Use append=true to append.",
            "parameters": {
                "type": "object",
                "properties": {
                    "path": {"type": "string", "description": "Target file path."},
                    "content": {"type": "string", "description": "Text to write."},
                    "append": {"type": "boolean", "description": "Append instead of overwrite."},
                },
                "required": ["path", "content"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "list_dir",
            "description": "List files and directories at a path.",
            "parameters": {
                "type": "object",
                "properties": {
                    "path": {
                        "type": "string",
                        "description": "Directory path (default: current working directory).",
                    },
                },
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "search_files",
            "description": "Search file contents under a directory using a regex pattern.",
            "parameters": {
                "type": "object",
                "properties": {
                    "pattern": {"type": "string", "description": "Regex pattern to search for."},
                    "path": {
                        "type": "string",
                        "description": "Directory to search (default: cwd).",
                    },
                    "glob": {
                        "type": "string",
                        "description": "Filename glob filter, e.g. *.py (default: *).",
                    },
                },
                "required": ["pattern"],
            },
        },
    },
]

TEXT_TOOL_PATTERNS: list[tuple[str, str, re.Pattern[str]]] = [
    (
        "run_shell",
        "command",
        re.compile(
            r"<tool_call>\s*shell\s*<arg_key>command</arg_key>\s*<arg_value>(.*?)</arg_value>\s*</tool_call>",
            re.IGNORECASE | re.DOTALL,
        ),
    ),
    (
        "run_shell",
        "command",
        re.compile(
            r"<tool_call>\s*run_shell\s*<arg_key>command</arg_key>\s*<arg_value>(.*?)</arg_value>\s*</tool_call>",
            re.IGNORECASE | re.DOTALL,
        ),
    ),
    (
        "read_file",
        "path",
        re.compile(
            r"<tool_call>\s*read_file\s*<arg_key>path</arg_key>\s*<arg_value>(.*?)</arg_value>\s*</tool_call>",
            re.IGNORECASE | re.DOTALL,
        ),
    ),
    (
        "run_shell",
        "command",
        re.compile(
            r"<invoke\s+name=[\"']run_shell[\"']>\s*<parameter\s+name=[\"']command[\"']>(.*?)</parameter>\s*</invoke>",
            re.IGNORECASE | re.DOTALL,
        ),
    ),
    (
        "read_file",
        "path",
        re.compile(
            r"<invoke\s+name=[\"']read_file[\"']>\s*<parameter\s+name=[\"']path[\"']>(.*?)</parameter>\s*</invoke>",
            re.IGNORECASE | re.DOTALL,
        ),
    ),
]

RUN_PREFIX_PATTERN = re.compile(
    r"(?:^|\n)\s*(?:RUN|EXECUTE):\s*(.+)$",
    re.IGNORECASE | re.MULTILINE,
)

SHELL_CODE_BLOCK_PATTERN = re.compile(
    r"```(?:bash|sh|shell|zsh|console)?\s*\n(.*?)```",
    re.IGNORECASE | re.DOTALL,
)

JSON_TOOL_NAME_PATTERN = re.compile(
    r'"name"\s*:\s*"(run_shell|read_file|write_file|list_dir|search_files)"',
    re.IGNORECASE,
)


def iter_json_objects(text: str):
    index = 0
    while index < len(text):
        start = text.find("{", index)
        if start < 0:
            break
        depth = 0
        for pos in range(start, len(text)):
            char = text[pos]
            if char == "{":
                depth += 1
            elif char == "}":
                depth -= 1
                if depth == 0:
                    yield text[start : pos + 1]
                    index = pos + 1
                    break
        else:
            break

FILE_READ_PATTERNS = [
    re.compile(r"read (?:the )?file\s+([^\s]+)", re.IGNORECASE),
    re.compile(r"show (?:me )?(?:the )?file\s+([^\s]+)", re.IGNORECASE),
    re.compile(r"cat\s+([^\s]+)", re.IGNORECASE),
    re.compile(r"open\s+([^\s]+)", re.IGNORECASE),
    re.compile(r"read\s+([~./][^\s]+)", re.IGNORECASE),
    re.compile(r"read\s+(\S+\.\S+)", re.IGNORECASE),
]


@dataclass
class SessionState:
    current_system: str = "default"
    use_json: bool = False
    agent_mode: bool = True
    auto_confirm_tools: bool = True
    autosave: bool = False
    temperature: float = TEMPERATURE
    max_output_tokens: int = MAX_OUTPUT_TOKENS
    cwd: Path = field(default_factory=Path.cwd)
    workspace: Path | None = None
    total_tokens: int = 0
    session_file: Path = field(default_factory=lambda: DEFAULT_SESSION_FILE)


@dataclass
class PendingToolCall:
    id: str
    name: str
    arguments: dict[str, Any]


def load_api_key() -> str:
    key = os.environ.get("OPENROUTER_API_KEY", "").strip()
    if key:
        return key

    for env_path in (Path(__file__).resolve().parent / ".env", Path.cwd() / ".env"):
        if not env_path.is_file():
            continue
        for line in env_path.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            name, value = line.split("=", 1)
            if name.strip() == "OPENROUTER_API_KEY":
                return value.strip().strip("\"'")
    return ""


def print_help() -> None:
    print(
        """
Available Commands:
  /help            - Show this help
  /quit, /exit     - Exit Clawbot8
  /model           - Switch AI model
  /temperature X   - Set temperature (0.0-2.0)
  /maxtokens X     - Set max output tokens
  /json            - Toggle JSON output mode
  /prompt X        - Change system prompt (default, security, coding)
  /clear           - Clear conversation history
  /info            - Show current settings
  /cd [path]       - Show or change working directory for shell commands
  /save [file]     - Save conversation to JSON (default: ~/.clawbot8_session.json)
  /load [file]     - Load conversation from JSON
  /export [file]   - Export conversation as Markdown
  /paste           - Enter multi-line input (end with a lone END line)
  /undo            - Remove the last user exchange from history
  /retry           - Re-run the last user message
  /modelid <id>    - Set a custom OpenRouter model id
  /agent on|off    - Toggle agent loop (auto-continue after tool use)
  /autoconfirm on|off - Auto-confirm tool execution without prompting
  /exec <cmd>      - Execute a system command (just print output)
  /run <cmd>       - Execute command, then have AI analyze the output
  /autofix <cmd>   - Run command, let AI suggest a fix, then run it

Natural language also works: "read the file ~/path/to/file"
"""
    )


def select_model(default_choice: str = "1") -> str:
    print("\nAvailable Free Models:")
    for key, model in FREE_MODELS.items():
        print(f"  {key}. {model['name']}")
    choice = input(f"\nSelect number (1-5) [default={default_choice}]: ").strip() or default_choice
    return FREE_MODELS.get(choice, FREE_MODELS[default_choice])["id"]


def trim_context(messages: list[dict[str, Any]]) -> list[dict[str, Any]]:
    if len(messages) > MAX_CONTEXT_MESSAGES + 1:
        return [messages[0]] + messages[-MAX_CONTEXT_MESSAGES:]
    return messages


def expand_path(path: str, cwd: Path | None = None) -> Path:
    raw = Path(path).expanduser()
    if raw.is_absolute():
        return raw.resolve()
    base = cwd or Path.cwd()
    return (base / raw).resolve()


def path_allowed(path: Path, state: SessionState) -> bool:
    if state.workspace is None:
        return True
    try:
        path.resolve().relative_to(state.workspace.resolve())
        return True
    except ValueError:
        return False


def path_guard(path: Path, state: SessionState) -> str | None:
    if path_allowed(path, state):
        return None
    return f"Error: path outside workspace sandbox: {path}"


def build_system_message(state: SessionState) -> str:
    base = SYSTEM_PROMPTS[state.current_system]
    parts = [f"cwd={state.cwd}"]
    if state.workspace:
        parts.append(f"workspace={state.workspace}")
    return f"{base}\n\nCurrent environment: {', '.join(parts)}."


def sync_system_message(messages: list[dict[str, Any]], state: SessionState) -> None:
    if messages and messages[0].get("role") == "system":
        messages[0]["content"] = build_system_message(state)


def setup_readline() -> None:
    try:
        import readline

        if HISTORY_FILE.is_file():
            readline.read_history_file(str(HISTORY_FILE))
        readline.set_history_length(2000)

        def _save_history() -> None:
            try:
                readline.write_history_file(str(HISTORY_FILE))
            except OSError:
                pass

        atexit.register(_save_history)
    except (ImportError, AttributeError, OSError):
        pass


def read_multiline_input(end_marker: str = "END") -> str:
    print(f"Paste input; finish with a line containing only {end_marker}:")
    lines: list[str] = []
    while True:
        try:
            line = input()
        except EOFError:
            break
        if line.strip() == end_marker:
            break
        lines.append(line)
    return "\n".join(lines).strip()


def export_conversation(path: Path, messages: list[dict[str, Any]]) -> None:
    chunks = ["# Clawbot8 conversation export\n"]
    for msg in messages:
        role = msg.get("role", "?")
        content = msg.get("content", "")
        if role == "tool":
            tool_id = msg.get("tool_call_id", "")
            chunks.append(f"## tool `{tool_id}`\n\n{content}\n")
        else:
            chunks.append(f"## {role}\n\n{content}\n")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(chunks), encoding="utf-8")
    print(f"Exported conversation to {path}")


def undo_last_exchange(messages: list[dict[str, Any]]) -> bool:
    if len(messages) <= 1:
        return False
    last_user = -1
    for index in range(len(messages) - 1, 0, -1):
        if messages[index].get("role") == "user":
            last_user = index
            break
    if last_user < 0:
        return False
    del messages[last_user:]
    return True


def truncate_output(text: str, limit: int = MAX_TOOL_OUTPUT_CHARS) -> str:
    if len(text) <= limit:
        return text
    omitted = len(text) - limit
    return f"{text[:limit]}\n\n[truncated {omitted:,} characters]"


def is_dangerous_command(command: str) -> bool:
    return any(pattern.search(command) for pattern in DANGEROUS_COMMAND_PATTERNS)


def run_system_command(
    command: str,
    state: SessionState,
    timeout: int = COMMAND_TIMEOUT,
) -> tuple[str, str, bool]:
    try:
        result = subprocess.run(
            command,
            shell=True,
            capture_output=True,
            text=True,
            timeout=timeout,
            cwd=state.cwd,
        )
        return result.stdout, result.stderr, result.returncode == 0
    except subprocess.TimeoutExpired:
        return "", f"Command timed out after {timeout} seconds", False
    except Exception as exc:
        return "", str(exc), False


def format_command_output(stdout: str, stderr: str, exit_note: str = "") -> str:
    output = stdout
    if stderr:
        output += "\n[stderr]\n" + stderr
    if exit_note:
        output += f"\n{exit_note}"
    if not output.strip():
        return "(no output)"
    return truncate_output(output)


def read_file_content(path: str, state: SessionState, offset: int = 0, limit: int = 0) -> str:
    file_path = expand_path(path, state.cwd)
    blocked = path_guard(file_path, state)
    if blocked:
        return blocked
    if not file_path.is_file():
        return f"Error: not a file: {path}"
    try:
        size = file_path.stat().st_size
        if size > MAX_FILE_BYTES and offset <= 0 and limit <= 0:
            return (
                f"Error: file too large ({size:,} bytes; limit {MAX_FILE_BYTES:,}). "
                "Pass offset/limit or use run_shell with head/tail."
            )
        lines = file_path.read_text(encoding="utf-8", errors="replace").splitlines()
        if offset > 0 or limit > 0:
            start = max(offset - 1, 0)
            end = start + limit if limit > 0 else len(lines)
            selected = lines[start:end]
            header = f"[lines {start + 1}-{min(end, len(lines))} of {len(lines)}]\n"
            return truncate_output(header + "\n".join(selected))
        return truncate_output("\n".join(lines))
    except OSError as exc:
        return f"Error reading file: {exc}"


def write_file_content(path: str, content: str, state: SessionState, append: bool = False) -> str:
    file_path = expand_path(path, state.cwd)
    blocked = path_guard(file_path, state)
    if blocked:
        return blocked
    try:
        file_path.parent.mkdir(parents=True, exist_ok=True)
        mode = "a" if append else "w"
        with file_path.open(mode, encoding="utf-8") as handle:
            handle.write(content)
        action = "appended to" if append else "wrote"
        return f"OK: {action} {file_path} ({len(content):,} bytes)"
    except OSError as exc:
        return f"Error writing file: {exc}"


def list_directory(path: str, state: SessionState) -> str:
    dir_path = expand_path(path or ".", state.cwd)
    blocked = path_guard(dir_path, state)
    if blocked:
        return blocked
    if not dir_path.is_dir():
        return f"Error: not a directory: {path or '.'}"
    try:
        entries = sorted(dir_path.iterdir(), key=lambda p: (not p.is_dir(), p.name.lower()))
        lines: list[str] = []
        for entry in entries[:MAX_LIST_DIR_ENTRIES]:
            suffix = "/" if entry.is_dir() else ""
            lines.append(f"{entry.name}{suffix}")
        if len(entries) > MAX_LIST_DIR_ENTRIES:
            lines.append(f"... ({len(entries) - MAX_LIST_DIR_ENTRIES} more entries)")
        return truncate_output("\n".join(lines) or "(empty directory)")
    except OSError as exc:
        return f"Error listing directory: {exc}"


def search_files(
    pattern: str,
    state: SessionState,
    path: str = "",
    glob_pattern: str = "*",
) -> str:
    try:
        regex = re.compile(pattern)
    except re.error as exc:
        return f"Error: invalid regex: {exc}"

    base = expand_path(path or ".", state.cwd)
    blocked = path_guard(base, state)
    if blocked:
        return blocked
    if not base.is_dir():
        return f"Error: not a directory: {path or '.'}"

    matches: list[str] = []
    try:
        for file_path in base.rglob(glob_pattern):
            if not file_path.is_file():
                continue
            if not path_allowed(file_path, state):
                continue
            try:
                if file_path.stat().st_size > MAX_FILE_BYTES:
                    continue
                for line_no, line in enumerate(
                    file_path.read_text(encoding="utf-8", errors="replace").splitlines(),
                    start=1,
                ):
                    if regex.search(line):
                        rel = file_path.relative_to(base)
                        matches.append(f"{rel}:{line_no}: {line.strip()}")
                        if len(matches) >= MAX_SEARCH_RESULTS:
                            break
            except OSError:
                continue
            if len(matches) >= MAX_SEARCH_RESULTS:
                break
    except OSError as exc:
        return f"Error searching files: {exc}"

    if not matches:
        return "(no matches)"
    header = f"[{len(matches)} match(es)"
    if len(matches) >= MAX_SEARCH_RESULTS:
        header += f", capped at {MAX_SEARCH_RESULTS}"
    header += "]\n"
    return truncate_output(header + "\n".join(matches))


def confirm_action(prompt: str, state: SessionState, *, force: bool = False) -> bool:
    if state.auto_confirm_tools and not force:
        print(f"{prompt} [auto-confirmed]")
        return True
    return input(f"{prompt} (y/N): ").strip().lower() == "y"


def confirm_shell(command: str, state: SessionState) -> bool:
    if is_dangerous_command(command):
        print(f"\n⚠️  Potentially destructive command detected:\n  {command}")
        return confirm_action("Run anyway?", state, force=True)
    return confirm_action(f"Execute `{command}`?", state)


def execute_tool(name: str, arguments: dict[str, Any], state: SessionState) -> str:
    if name == "run_shell":
        command = str(arguments.get("command", "")).strip()
        if not command:
            return "Error: empty command"
        if not confirm_shell(command, state):
            return "Tool execution cancelled by user."
        stdout, stderr, ok = run_system_command(command, state)
        note = "" if ok else "[command failed]"
        return format_command_output(stdout, stderr, note)

    if name == "read_file":
        path = str(arguments.get("path", "")).strip()
        if not path:
            return "Error: empty path"
        offset = int(arguments.get("offset") or 0)
        limit = int(arguments.get("limit") or 0)
        if not confirm_action(f"Read file `{path}`?", state):
            return "Tool execution cancelled by user."
        return read_file_content(path, state, offset=offset, limit=limit)

    if name == "write_file":
        path = str(arguments.get("path", "")).strip()
        content = str(arguments.get("content", ""))
        append = bool(arguments.get("append"))
        if not path:
            return "Error: empty path"
        verb = "Append to" if append else "Write"
        preview = content[:120].replace("\n", "\\n")
        if len(content) > 120:
            preview += "..."
        if not confirm_action(f"{verb} `{path}` ({len(content)} bytes)? Preview: {preview}", state):
            return "Tool execution cancelled by user."
        return write_file_content(path, content, state, append=append)

    if name == "list_dir":
        path = str(arguments.get("path", "")).strip()
        target = path or str(state.cwd)
        if not confirm_action(f"List directory `{target}`?", state):
            return "Tool execution cancelled by user."
        return list_directory(path, state)

    if name == "search_files":
        pattern = str(arguments.get("pattern", "")).strip()
        if not pattern:
            return "Error: empty pattern"
        path = str(arguments.get("path", "")).strip()
        glob_pattern = str(arguments.get("glob") or "*").strip() or "*"
        target = path or str(state.cwd)
        if not confirm_action(f"Search `{pattern}` under `{target}`?", state):
            return "Tool execution cancelled by user."
        return search_files(pattern, state, path=path, glob_pattern=glob_pattern)

    return f"Error: unknown tool `{name}`"


def _append_call(
    calls: list[PendingToolCall],
    seen: set[tuple[str, str]],
    name: str,
    arguments: dict[str, Any],
) -> None:
    key = (name, json.dumps(arguments, sort_keys=True))
    if key in seen:
        return
    seen.add(key)
    calls.append(PendingToolCall(id="", name=name, arguments=arguments))


def parse_json_tool_call(blob: str) -> PendingToolCall | None:
    try:
        data = json.loads(blob)
    except json.JSONDecodeError:
        return None
    name = data.get("name") or data.get("tool")
    if not isinstance(name, str):
        return None
    args = data.get("arguments") or data.get("parameters") or data.get("args") or {}
    if not isinstance(args, dict):
        return None
    if name == "run_shell" and "command" in args:
        return PendingToolCall(id="", name=name, arguments={"command": str(args["command"])})
    if name == "read_file" and "path" in args:
        payload: dict[str, Any] = {"path": str(args["path"])}
        if args.get("offset"):
            payload["offset"] = int(args["offset"])
        if args.get("limit"):
            payload["limit"] = int(args["limit"])
        return PendingToolCall(id="", name=name, arguments=payload)
    if name == "write_file" and "path" in args and "content" in args:
        payload = {"path": str(args["path"]), "content": str(args["content"])}
        if args.get("append"):
            payload["append"] = bool(args["append"])
        return PendingToolCall(id="", name=name, arguments=payload)
    if name == "list_dir":
        payload = {}
        if args.get("path"):
            payload["path"] = str(args["path"])
        return PendingToolCall(id="", name=name, arguments=payload)
    if name == "search_files" and "pattern" in args:
        payload: dict[str, Any] = {"pattern": str(args["pattern"])}
        if args.get("path"):
            payload["path"] = str(args["path"])
        if args.get("glob"):
            payload["glob"] = str(args["glob"])
        return PendingToolCall(id="", name=name, arguments=payload)
    return None


def parse_text_tool_calls(text: str) -> list[PendingToolCall]:
    calls: list[PendingToolCall] = []
    seen: set[tuple[str, str]] = set()

    for tool_name, arg_key, pattern in TEXT_TOOL_PATTERNS:
        for match in pattern.finditer(text):
            value = match.group(1).strip()
            _append_call(calls, seen, tool_name, {arg_key: value})

    for blob in iter_json_objects(text):
        if not JSON_TOOL_NAME_PATTERN.search(blob):
            continue
        parsed = parse_json_tool_call(blob)
        if parsed:
            _append_call(calls, seen, parsed.name, parsed.arguments)

    for match in SHELL_CODE_BLOCK_PATTERN.finditer(text):
        block = match.group(1).strip()
        if not block or block.startswith("#"):
            continue
        for line in block.splitlines():
            line = line.strip()
            if line and not line.startswith("#"):
                _append_call(calls, seen, "run_shell", {"command": line})
                break

    if "<tool_call>" in text.lower() or "run_shell" in text.lower():
        for match in RUN_PREFIX_PATTERN.finditer(text):
            command = match.group(1).strip()
            _append_call(calls, seen, "run_shell", {"command": command})

    return calls


def get_ai_fix(model: str, client: OpenAI, command: str, output: str) -> str:
    fix_prompt = (
        f"The command `{command}` produced the following output:\n"
        f"```\n{output}\n```\n"
        "If a fix is needed, respond with a JSON object with a single key 'command' "
        "containing the exact shell command to fix the issue. "
        'If no fix is needed, respond with {"status": "no_fix"}. '
        "Respond ONLY with valid JSON, nothing else."
    )
    temp_messages = [
        {"role": "system", "content": "You are an expert sysadmin. Respond only with valid JSON."},
        {"role": "user", "content": fix_prompt},
    ]
    try:
        response = client.chat.completions.create(
            model=model,
            messages=temp_messages,
            max_tokens=8192,
            temperature=0.1,
        )
        content = response.choices[0].message.content
        return (content or "").strip()
    except Exception as exc:
        return json.dumps({"error": str(exc)})


def parse_fix_json(reply: str) -> str | None:
    try:
        data = json.loads(reply)
        if "command" in data:
            return str(data["command"])
        if data.get("status") == "no_fix":
            return None
        return None
    except json.JSONDecodeError:
        cleaned = re.sub(r"```\w*\n?", "", reply).strip()
        if cleaned and len(cleaned) < 500 and not cleaned.startswith("ERROR"):
            return cleaned
        return None


def looks_like_path(token: str) -> bool:
    if token.startswith(("~", ".", "/")):
        return True
    return "." in token and not token.endswith(".")


def detect_file_read_request(text: str) -> str | None:
    if text.startswith("/"):
        return None
    for pattern in FILE_READ_PATTERNS:
        match = pattern.search(text)
        if match:
            candidate = match.group(1)
            if looks_like_path(candidate):
                return str(expand_path(candidate))
    return None


def stream_chat_completion(
    client: OpenAI,
    model: str,
    messages: list[dict[str, Any]],
    state: SessionState,
    *,
    tools: list[dict[str, Any]] | None = None,
    label: str = SITE_NAME,
) -> tuple[str, list[Any], str]:
    """Stream a completion. Returns (content, tool_calls, model_used)."""
    active_model = model
    print(f"{label}: ", end="", flush=True)

    for attempt in range(RETRY_ATTEMPTS):
        try:
            kwargs: dict[str, Any] = {
                "model": active_model,
                "messages": messages,
                "stream": True,
                "max_tokens": state.max_output_tokens,
                "temperature": state.temperature,
            }
            if tools:
                kwargs["tools"] = tools
                kwargs["tool_choice"] = "auto"
            if state.use_json and not tools:
                kwargs["response_format"] = {"type": "json_object"}

            response = client.chat.completions.create(**kwargs)
            full_response = ""
            tool_calls: list[Any] = []
            for chunk in response:
                if chunk.usage:
                    state.total_tokens += chunk.usage.total_tokens or 0
                if not chunk.choices:
                    continue
                delta = chunk.choices[0].delta
                if delta.content:
                    text = delta.content
                    print(text, end="", flush=True)
                    full_response += text
                if delta.tool_calls:
                    for tool_delta in delta.tool_calls:
                        while len(tool_calls) <= tool_delta.index:
                            tool_calls.append(
                                {
                                    "id": "",
                                    "type": "function",
                                    "function": {"name": "", "arguments": ""},
                                }
                            )
                        entry = tool_calls[tool_delta.index]
                        if tool_delta.id:
                            entry["id"] = tool_delta.id
                        if tool_delta.function:
                            if tool_delta.function.name:
                                entry["function"]["name"] += tool_delta.function.name
                            if tool_delta.function.arguments:
                                entry["function"]["arguments"] += tool_delta.function.arguments
            print()
            return full_response, tool_calls, active_model
        except Exception as exc:
            error_text = str(exc)
            unavailable = "404" in error_text or "unavailable" in error_text.lower()
            if unavailable and active_model != FALLBACK_MODEL:
                print(f"\n[warn] Model `{active_model}` unavailable; retrying with {FALLBACK_MODEL}")
                active_model = FALLBACK_MODEL
                continue
            if attempt == RETRY_ATTEMPTS - 1:
                print(f"\n[Error] {exc}")
                return "", [], active_model
            wait = (2**attempt) + random.uniform(0, 1)
            time.sleep(wait)

    return "", [], active_model


def append_assistant_message(
    messages: list[dict[str, Any]],
    content: str,
    tool_calls: list[Any] | None = None,
) -> None:
    message: dict[str, Any] = {"role": "assistant", "content": content or ""}
    if tool_calls:
        message["tool_calls"] = tool_calls
    messages.append(message)


def pending_from_native_calls(native_tool_calls: list[Any], step: int) -> list[PendingToolCall]:
    pending: list[PendingToolCall] = []
    for call in native_tool_calls:
        try:
            args = json.loads(call["function"]["arguments"] or "{}")
        except json.JSONDecodeError:
            args = {}
        pending.append(
            PendingToolCall(
                id=call.get("id") or f"call_{step}_{call['function']['name']}",
                name=call["function"]["name"],
                arguments=args,
            )
        )
    return pending


def run_agent_turn(
    client: OpenAI,
    model: str,
    messages: list[dict[str, Any]],
    state: SessionState,
    *,
    label: str = SITE_NAME,
) -> tuple[str, str]:
    final_response = ""
    active_model = model

    for step in range(MAX_AGENT_STEPS):
        sync_system_message(messages, state)
        step_label = label if step == 0 else f"{label} (step {step + 1})"
        content, native_tool_calls, active_model = stream_chat_completion(
            client,
            active_model,
            messages,
            state,
            tools=TOOL_DEFINITIONS,
            label=step_label,
        )
        final_response = content

        if native_tool_calls:
            append_assistant_message(messages, content, native_tool_calls)
            pending_calls = pending_from_native_calls(native_tool_calls, step)
        else:
            append_assistant_message(messages, content)
            pending_calls = [
                PendingToolCall(
                    id=f"text_call_{step}_{index}",
                    name=call.name,
                    arguments=call.arguments,
                )
                for index, call in enumerate(parse_text_tool_calls(content))
            ]

        if not pending_calls:
            break

        if not state.agent_mode and not native_tool_calls:
            print("\n[agent] Detected tool intent in text, but agent loop is off. Use /agent on.")
            break

        for call in pending_calls:
            print(f"\n🔧 Tool: {call.name}({json.dumps(call.arguments)})")
            result = execute_tool(call.name, call.arguments, state)
            print(f"📤 Result:\n{result}\n")
            messages.append({"role": "tool", "tool_call_id": call.id, "content": result})

        messages[:] = trim_context(messages)
        if step == MAX_AGENT_STEPS - 1:
            print(f"\n[agent] Reached max steps ({MAX_AGENT_STEPS}).")

    return final_response, active_model


def run_confirmed_command(command: str, state: SessionState, *, action: str) -> str | None:
    print(f"\n⚠️  You are about to {action}: {command}")
    if not confirm_shell(command, state):
        print("Cancelled.")
        return None
    stdout, stderr, ok = run_system_command(command, state)
    note = "" if ok else "[command failed]"
    output = format_command_output(stdout, stderr, note)
    print(f"\n✅ {action.capitalize()}: {command}\nOutput:\n{output}\n")
    return output


def save_session(
    path: Path,
    model: str,
    messages: list[dict[str, Any]],
    state: SessionState,
) -> None:
    payload = {
        "version": 1,
        "model": model,
        "messages": messages,
        "state": {
            "current_system": state.current_system,
            "use_json": state.use_json,
            "agent_mode": state.agent_mode,
            "auto_confirm_tools": state.auto_confirm_tools,
            "autosave": state.autosave,
            "temperature": state.temperature,
            "max_output_tokens": state.max_output_tokens,
            "cwd": str(state.cwd),
            "workspace": str(state.workspace) if state.workspace else None,
            "total_tokens": state.total_tokens,
        },
    }
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    print(f"Session saved to {path}")


def load_session(path: Path) -> tuple[str, list[dict[str, Any]], SessionState] | None:
    if not path.is_file():
        print(f"No session file at {path}")
        return None
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
        raw_state = payload.get("state", {})
        workspace_raw = raw_state.get("workspace")
        state = SessionState(
            current_system=raw_state.get("current_system", "default"),
            use_json=bool(raw_state.get("use_json")),
            agent_mode=bool(raw_state.get("agent_mode", True)),
            auto_confirm_tools=bool(raw_state.get("auto_confirm_tools")),
            autosave=bool(raw_state.get("autosave")),
            temperature=float(raw_state.get("temperature", TEMPERATURE)),
            max_output_tokens=int(raw_state.get("max_output_tokens", MAX_OUTPUT_TOKENS)),
            cwd=Path(raw_state.get("cwd", os.getcwd())).resolve(),
            workspace=Path(workspace_raw).resolve() if workspace_raw else None,
            total_tokens=int(raw_state.get("total_tokens", 0)),
            session_file=path,
        )
        messages = payload.get("messages", [])
        model = payload.get("model", FREE_MODELS["1"]["id"])
        if not messages:
            messages = [{"role": "system", "content": SYSTEM_PROMPTS[state.current_system]}]
        print(f"Loaded session from {path} ({len(messages)} messages)")
        return model, messages, state
    except (json.JSONDecodeError, OSError, ValueError) as exc:
        print(f"Failed to load session: {exc}")
        return None


def handle_file_read(
    client: OpenAI,
    model: str,
    messages: list[dict[str, Any]],
    state: SessionState,
    file_path: str,
) -> str:
    print(f"\n📄 Detected file read request: {file_path}")
    if not confirm_action(f"Read file `{file_path}`?", state):
        print("Cancelled.")
        return model

    output = read_file_content(file_path, state)
    print(f"\n✅ Content of {file_path}:\n{output}\n")

    analysis_prompt = (
        f"The user asked to read the file `{file_path}`. Here is its content:\n"
        f"```\n{output}\n```\n"
        "Please provide a summary, any notable information, and suggest next steps if relevant."
    )
    messages.append({"role": "user", "content": analysis_prompt})
    messages[:] = trim_context(messages)
    _, model = run_agent_turn(client, model, messages, state, label=f"{SITE_NAME} (analysis)")
    return model


def parse_cli() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Clawbot8 interactive AI harness")
    parser.add_argument("--model", choices=sorted(FREE_MODELS), help="Model choice (1-5)")
    parser.add_argument("--autoconfirm", action="store_true", help="Auto-confirm tool execution")
    parser.add_argument("--no-agent", action="store_true", help="Disable agent loop on startup")
    parser.add_argument("--prompt", choices=tuple(SYSTEM_PROMPTS), default="default")
    parser.add_argument("--json", action="store_true", help="Request JSON responses from the model")
    parser.add_argument("--load", metavar="FILE", help="Load session JSON on startup")
    parser.add_argument("--model-id", metavar="ID", help="Custom OpenRouter model id (skips menu)")
    parser.add_argument("--workspace", metavar="DIR", help="Sandbox file tools to this directory")
    parser.add_argument("--autosave", action="store_true", help="Auto-save session on exit")
    return parser.parse_args()


@dataclass
class ChatContext:
    client: OpenAI
    model: str
    messages: list[dict[str, Any]]
    state: SessionState
    last_user_input: str = ""


def maybe_autosave(ctx: ChatContext) -> None:
    if ctx.state.autosave:
        save_session(ctx.state.session_file, ctx.model, ctx.messages, ctx.state)

def handle_slash_command(ctx: ChatContext, user_input: str) -> tuple[bool, str]:
    """Handle a slash command. Returns (should_continue_loop, updated_model)."""
    cmd = user_input.split()
    name = cmd[0].lower()
    model = ctx.model
    state = ctx.state
    messages = ctx.messages

    if name in {"/quit", "/exit"}:
        maybe_autosave(ctx)
        print("Goodbye.")
        return False, model

    handlers: dict[str, Callable[[], None]] = {
        "/help": print_help,
    }

    def do_model() -> None:
        nonlocal model
        model = select_model()
        print(f"Model changed to: {model}")

    def do_clear() -> None:
        messages[:] = [{"role": "system", "content": build_system_message(state)}]
        print("Conversation cleared.")

    def do_info() -> None:
        workspace = state.workspace or "(none)"
        print(
            f"Model: {model} | CWD: {state.cwd} | Workspace: {workspace} | "
            f"Temp: {state.temperature} | Max Tokens: {state.max_output_tokens} | "
            f"JSON: {state.use_json} | Agent: {state.agent_mode} | "
            f"Auto-confirm: {state.auto_confirm_tools} | Autosave: {state.autosave} | "
            f"Prompt: {state.current_system} | Tokens used: {state.total_tokens}"
        )

    handlers["/model"] = do_model
    handlers["/clear"] = do_clear
    handlers["/info"] = do_info

    if name in handlers:
        handlers[name]()
        return True, model

    if name == "/temperature" and len(cmd) > 1:
        try:
            state.temperature = float(cmd[1])
            print(f"Temperature set to {state.temperature}")
        except ValueError:
            print("Invalid temperature. Example: /temperature 0.7")
    elif name == "/maxtokens" and len(cmd) > 1:
        try:
            state.max_output_tokens = int(cmd[1])
            print(f"Max tokens set to {state.max_output_tokens}")
        except ValueError:
            print("Invalid token count. Example: /maxtokens 24000")
    elif name == "/json":
        state.use_json = not state.use_json
        print(f"JSON mode: {'ON' if state.use_json else 'OFF'}")
    elif name == "/agent" and len(cmd) > 1:
        state.agent_mode = cmd[1].lower() == "on"
        print(f"Agent mode: {'ON' if state.agent_mode else 'OFF'}")
    elif name == "/autoconfirm" and len(cmd) > 1:
        state.auto_confirm_tools = cmd[1].lower() == "on"
        print(f"Auto-confirm tools: {'ON' if state.auto_confirm_tools else 'OFF'}")
    elif name == "/prompt" and len(cmd) > 1:
        prompt_name = cmd[1].lower()
        if prompt_name in SYSTEM_PROMPTS:
            state.current_system = prompt_name
            sync_system_message(messages, state)
            print(f"System prompt changed to: {state.current_system}")
        else:
            print(f"Unknown prompt. Choices: {', '.join(SYSTEM_PROMPTS)}")
    elif name == "/cd":
        if len(cmd) == 1:
            print(f"Current directory: {state.cwd}")
        else:
            raw = " ".join(cmd[1:])
            target = expand_path(raw, state.cwd)
            if target.is_dir():
                state.cwd = target
                sync_system_message(messages, state)
                print(f"Working directory: {state.cwd}")
            else:
                print(f"Not a directory: {target}")
    elif name == "/save":
        path = expand_path(cmd[1], state.cwd) if len(cmd) > 1 else state.session_file
        save_session(path, model, messages, state)
    elif name == "/export":
        default = state.cwd / "clawbot8_export.md"
        path = expand_path(cmd[1], state.cwd) if len(cmd) > 1 else default
        export_conversation(path, messages)
    elif name == "/paste":
        pasted = read_multiline_input()
        if pasted:
            ctx.last_user_input = pasted
            messages.append({"role": "user", "content": pasted})
            messages[:] = trim_context(messages)
            sync_system_message(messages, state)
            _, model = run_agent_turn(
                ctx.client, model, messages, state, label=SITE_NAME
            )
    elif name == "/undo":
        if undo_last_exchange(messages):
            print("Removed last exchange.")
        else:
            print("Nothing to undo.")
    elif name == "/retry":
        if not ctx.last_user_input:
            print("No previous user message to retry.")
        elif undo_last_exchange(messages):
            messages.append({"role": "user", "content": ctx.last_user_input})
            messages[:] = trim_context(messages)
            sync_system_message(messages, state)
            _, model = run_agent_turn(
                ctx.client, model, messages, state, label=f"{SITE_NAME} (retry)"
            )
        else:
            print("Could not undo before retry.")
    elif name == "/modelid" and len(cmd) > 1:
        model = cmd[1]
        print(f"Model set to: {model}")
    elif name == "/load":
        path = expand_path(cmd[1], state.cwd) if len(cmd) > 1 else state.session_file
        loaded = load_session(path)
        if loaded:
            model, messages[:] = loaded[0], loaded[1]
            for key, value in loaded[2].__dict__.items():
                setattr(state, key, value)
            sync_system_message(messages, state)
    elif name == "/exec" and len(cmd) > 1:
        command = " ".join(cmd[1:])
        output = run_confirmed_command(command, state, action="execute")
        if output is not None:
            messages.append({"role": "assistant", "content": f"Command output:\n{output}"})
    elif name == "/run" and len(cmd) > 1:
        command = " ".join(cmd[1:])
        output = run_confirmed_command(command, state, action="run")
        if output is not None:
            analysis_prompt = (
                f"I ran the command: `{command}`\nOutput:\n```\n{output}\n```\n"
                "Please analyze this output, provide a summary, any notable findings, "
                "and suggest next steps."
            )
            messages.append({"role": "user", "content": analysis_prompt})
            messages[:] = trim_context(messages)
            _, model = run_agent_turn(
                ctx.client, model, messages, state, label=f"{SITE_NAME} (analysis)"
            )
    elif name == "/autofix" and len(cmd) > 1:
        command = " ".join(cmd[1:])
        output = run_confirmed_command(command, state, action="run")
        if output is not None:
            print("🤖 Asking AI for a fix...", flush=True)
            reply = get_ai_fix(FIX_MODEL, ctx.client, command, output)
            print(f"🤖 AI raw reply: {reply}")
            fix_cmd = parse_fix_json(reply)
            if fix_cmd is None:
                print("✅ No fix needed or no valid command suggested.")
                messages.append(
                    {
                        "role": "assistant",
                        "content": f"Command `{command}` output:\n{output}\nNo fix suggested.",
                    }
                )
            elif confirm_shell(fix_cmd, state):
                stdout2, stderr2, ok = run_system_command(fix_cmd, state)
                output2 = format_command_output(stdout2, stderr2, "" if ok else "[command failed]")
                print(f"\n✅ Fix executed: {fix_cmd}\nOutput:\n{output2}\n")
                messages.append(
                    {
                        "role": "assistant",
                        "content": (
                            f"Command `{command}` output:\n{output}\n\n"
                            f"Fix command `{fix_cmd}` output:\n{output2}"
                        ),
                    }
                )
            else:
                print("Fix cancelled.")
                messages.append(
                    {
                        "role": "assistant",
                        "content": (
                            f"Command `{command}` output:\n{output}\n"
                            f"Suggested fix `{fix_cmd}` was declined."
                        ),
                    }
                )
    else:
        print("Unknown command. Type /help for available commands.")

    return True, model


def chat_loop() -> None:
    setup_readline()
    args = parse_cli()
    workspace = Path(args.workspace).expanduser().resolve() if args.workspace else None
    state = SessionState(
        current_system=args.prompt,
        use_json=args.json,
        agent_mode=not args.no_agent,
        auto_confirm_tools=args.autoconfirm,
        autosave=args.autosave,
        workspace=workspace,
        cwd=workspace or Path.cwd(),
    )

    api_key = load_api_key()
    if not api_key:
        print("Error: set OPENROUTER_API_KEY in your environment or .env file.")
        print("  export OPENROUTER_API_KEY='sk-or-v1-...'")
        return

    if args.model_id:
        model = args.model_id
    elif args.model:
        model = FREE_MODELS[args.model]["id"]
    else:
        model = select_model()
    messages: list[dict[str, Any]] = [
        {"role": "system", "content": build_system_message(state)}
    ]

    if args.load:
        loaded = load_session(Path(args.load).expanduser())
        if loaded:
            model, messages = loaded[0], loaded[1]
            state = loaded[2]

    client = OpenAI(
        base_url="https://openrouter.ai/api/v1",
        api_key=api_key,
        default_headers={"HTTP-Referer": SITE_URL, "X-Title": SITE_NAME},
    )

    print("\n" + "=" * 70)
    print("Clawbot8 is ready")
    print("Type /help for available commands")
    print(f"Model: {model}")
    print(f"CWD: {state.cwd} | Agent: {'ON' if state.agent_mode else 'OFF'}")
    if state.workspace:
        print(f"Workspace sandbox: {state.workspace}")
    if state.autosave:
        print(f"Autosave: {state.session_file}")
    print("=" * 70 + "\n")

    ctx = ChatContext(client=client, model=model, messages=messages, state=state)

    while True:
        try:
            user_input = input("You: ").strip()
            if not user_input:
                continue

            file_path = detect_file_read_request(user_input)
            if file_path:
                ctx.model = handle_file_read(
                    ctx.client, ctx.model, ctx.messages, ctx.state, file_path
                )
                continue

            if user_input.startswith("/"):
                should_continue, ctx.model = handle_slash_command(ctx, user_input)
                if not should_continue:
                    break
                continue

            ctx.messages.append({"role": "user", "content": user_input})
            ctx.last_user_input = user_input
            ctx.messages[:] = trim_context(ctx.messages)
            sync_system_message(ctx.messages, ctx.state)
            _, ctx.model = run_agent_turn(ctx.client, ctx.model, ctx.messages, ctx.state)

        except KeyboardInterrupt:
            print("\n")
            maybe_autosave(ctx)
            print("Goodbye.")
            break
        except EOFError:
            maybe_autosave(ctx)
            print("\nGoodbye.")
            break


if __name__ == "__main__":
    chat_loop()
