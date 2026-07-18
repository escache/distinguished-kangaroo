#!/usr/bin/env python3
"""
Clawbot8 - Interactive AI harness with tool execution and agent loop.

Supports slash commands, natural-language file reads, native tool calls,
and text-based tool-call parsing for models that emit shell tags in output.
"""

from __future__ import annotations

import argparse
import json
import os
import random
import re
import subprocess
import sys
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

try:
    from openai import OpenAI
except ImportError:
    print("Missing dependency: openai")
    print()
    print("Install with:")
    print("  python3 -m pip install openai")
    print("  python3 clawbot8.py")
    raise SystemExit(1) from None

# ====================== CONFIGURATION ======================

SITE_URL = "https://github.com/accessor-io/access0r"
SITE_NAME = "Clawbot8"

MAX_OUTPUT_TOKENS = 24_000
TEMPERATURE = 0.7
MAX_CONTEXT_MESSAGES = 3_000
RETRY_ATTEMPTS = 3
FALLBACK_MODEL = "openrouter/free"
MAX_AGENT_STEPS = 100
COMMAND_TIMEOUT = 360
MAX_FILE_BYTES = 512_000
MAX_TOOL_OUTPUT_CHARS = 32_000

FREE_MODELS = {
    "1": {"id": "openrouter/free", "name": "OpenRouter Free Router"},
    "2": {"id": "nvidia/nemotron-3-ultra-550b-a55b:free", "name": "Nemotron 3 Ultra"},
    "3": {"id": "cohere/north-mini-code:free", "name": "North Mini Code"},
    "4": {"id": "nvidia/nemotron-3-super-120b-a12b:free", "name": "Nemotron 3 Super"},
    "5": {"id": "google/gemma-4-31b-it:free", "name": "Gemma 4 31B"},
}

FIX_MODEL = "google/gemma-4-31b-it:free"

SYSTEM_PROMPTS = {
    "default": (
        "You are Clawbot8, a precise, professional, and highly capable AI assistant. "
        "You have access to tools: run_shell (execute shell commands) and read_file (read file contents). "
        "Use tools when you need to inspect the environment, read files, or run commands. "
        "Do not pretend to run commands in plain text — call the tools instead."
    ),
    "security": (
        "You are Clawbot8 in Security Mode. Focus on vulnerability analysis. "
        "Use run_shell and read_file tools to inspect the system when needed."
    ),
    "coding": (
        "You are Clawbot8 in Coding Mode. Provide clean, efficient code. "
        "Use run_shell and read_file tools to explore the codebase when needed."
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
                    "command": {
                        "type": "string",
                        "description": "Shell command to execute.",
                    }
                },
                "required": ["command"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "read_file",
            "description": "Read the contents of a file.",
            "parameters": {
                "type": "object",
                "properties": {
                    "path": {
                        "type": "string",
                        "description": "Absolute or ~-expanded file path.",
                    }
                },
                "required": ["path"],
            },
        },
    },
]

TEXT_TOOL_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    (
        "run_shell",
        re.compile(
            r"<tool_call>\s*shell\s*<arg_key>command</arg_key>\s*<arg_value>(.*?)</arg_value>\s*</tool_call>",
            re.IGNORECASE | re.DOTALL,
        ),
    ),
    (
        "run_shell",
        re.compile(
            r"<tool_call>\s*run_shell\s*<arg_key>command</arg_key>\s*<arg_value>(.*?)</arg_value>\s*</tool_call>",
            re.IGNORECASE | re.DOTALL,
        ),
    ),
    (
        "read_file",
        re.compile(
            r"<tool_call>\s*read_file\s*<arg_key>path</arg_key>\s*<arg_value>(.*?)</arg_value>\s*</tool_call>",
            re.IGNORECASE | re.DOTALL,
        ),
    ),
    (
        "run_shell",
        re.compile(
            r"<invoke\s+name=[\"']run_shell[\"']>\s*<parameter\s+name=[\"']command[\"']>(.*?)</parameter>\s*</invoke>",
            re.IGNORECASE | re.DOTALL,
        ),
    ),
    (
        "read_file",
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

FILE_READ_PATTERNS = [
    re.compile(r"read (?:the )?file\s+([^\s]+)", re.IGNORECASE),
    re.compile(r"read\s+([^\s]+)", re.IGNORECASE),
    re.compile(r"cat\s+([^\s]+)", re.IGNORECASE),
    re.compile(r"show (?:me )?(?:the )?file\s+([^\s]+)", re.IGNORECASE),
    re.compile(r"open\s+([^\s]+)", re.IGNORECASE),
]


@dataclass
class SessionState:
    current_system: str = "default"
    use_json: bool = False
    agent_mode: bool = True
    auto_confirm_tools: bool = True
    temperature: float = TEMPERATURE
    max_output_tokens: int = MAX_OUTPUT_TOKENS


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


def expand_path(path: str) -> str:
    return str(Path(path).expanduser().resolve())


def truncate_output(text: str, limit: int = MAX_TOOL_OUTPUT_CHARS) -> str:
    if len(text) <= limit:
        return text
    omitted = len(text) - limit
    return f"{text[:limit]}\n\n[truncated {omitted:,} characters]"


def run_system_command(command: str, timeout: int = COMMAND_TIMEOUT) -> tuple[str, str, bool]:
    try:
        result = subprocess.run(
            command,
            shell=True,
            capture_output=True,
            text=True,
            timeout=timeout,
        )
        return result.stdout, result.stderr, True
    except subprocess.TimeoutExpired:
        return "", f"Command timed out after {timeout} seconds", False
    except Exception as exc:
        return "", str(exc), False


def format_command_output(stdout: str, stderr: str) -> str:
    output = stdout
    if stderr:
        output += "\n[stderr]\n" + stderr
    if not output.strip():
        return "(no output)"
    return truncate_output(output)


def read_file_content(path: str) -> str:
    file_path = Path(expand_path(path))
    if not file_path.is_file():
        return f"Error: not a file: {path}"
    try:
        size = file_path.stat().st_size
        if size > MAX_FILE_BYTES:
            return (
                f"Error: file too large ({size:,} bytes; limit {MAX_FILE_BYTES:,}). "
                "Use run_shell with head/tail/sed for partial reads."
            )
        content = file_path.read_text(encoding="utf-8", errors="replace")
        return truncate_output(content)
    except OSError as exc:
        return f"Error reading file: {exc}"


def confirm_action(prompt: str, state: SessionState) -> bool:
    if state.auto_confirm_tools:
        print(f"{prompt} [auto-confirmed]")
        return True
    return input(f"{prompt} (y/N): ").strip().lower() == "y"


def execute_tool(name: str, arguments: dict[str, Any], state: SessionState) -> str:
    if name == "run_shell":
        command = str(arguments.get("command", "")).strip()
        if not command:
            return "Error: empty command"
        if not confirm_action(f"Execute `{command}`?", state):
            return "Tool execution cancelled by user."
        stdout, stderr, _ = run_system_command(command)
        return format_command_output(stdout, stderr)

    if name == "read_file":
        path = str(arguments.get("path", "")).strip()
        if not path:
            return "Error: empty path"
        if not confirm_action(f"Read file `{path}`?", state):
            return "Tool execution cancelled by user."
        return read_file_content(path)

    return f"Error: unknown tool `{name}`"


def parse_text_tool_calls(text: str) -> list[PendingToolCall]:
    calls: list[PendingToolCall] = []
    seen: set[tuple[str, str]] = set()

    for tool_name, pattern in TEXT_TOOL_PATTERNS:
        arg_key = "path" if tool_name == "read_file" else "command"
        for match in pattern.finditer(text):
            value = match.group(1).strip()
            key = (tool_name, value)
            if key in seen:
                continue
            seen.add(key)
            calls.append(
                PendingToolCall(
                    id="",
                    name=tool_name,
                    arguments={arg_key: value},
                )
            )

    if "<tool_call>" in text.lower() or "run_shell" in text.lower():
        for match in RUN_PREFIX_PATTERN.finditer(text):
            command = match.group(1).strip()
            key = ("run_shell", command)
            if key in seen:
                continue
            seen.add(key)
            calls.append(
                PendingToolCall(
                    id="",
                    name="run_shell",
                    arguments={"command": command},
                )
            )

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


def detect_file_read_request(text: str) -> str | None:
    for pattern in FILE_READ_PATTERNS:
        match = pattern.search(text)
        if match:
            return expand_path(match.group(1))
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
            if state.use_json:
                kwargs["response_format"] = {"type": "json_object"}

            response = client.chat.completions.create(**kwargs)
            full_response = ""
            tool_calls: list[Any] = []
            for chunk in response:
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


def pending_from_native_calls(
    native_tool_calls: list[Any],
    step: int,
) -> list[PendingToolCall]:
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
            messages.append(
                {
                    "role": "tool",
                    "tool_call_id": call.id,
                    "content": result,
                }
            )

        messages[:] = trim_context(messages)
        if step == MAX_AGENT_STEPS - 1:
            print(f"\n[agent] Reached max steps ({MAX_AGENT_STEPS}).")

    return final_response, active_model


def run_confirmed_command(command: str, state: SessionState, *, action: str) -> str | None:
    print(f"\n⚠️  You are about to {action}: {command}")
    if not confirm_action("Confirm?", state):
        print("Cancelled.")
        return None
    stdout, stderr, _ = run_system_command(command)
    output = format_command_output(stdout, stderr)
    print(f"\n✅ {action.capitalize()}: {command}\nOutput:\n{output}\n")
    return output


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

    output = read_file_content(file_path)
    print(f"\n✅ Content of {file_path}:\n{output}\n")

    analysis_prompt = (
        f"The user asked to read the file `{file_path}`. Here is its content:\n"
        f"```\n{output}\n```\n"
        "Please provide a summary, any notable information, and suggest next steps if relevant."
    )
    messages.append({"role": "user", "content": analysis_prompt})
    messages[:] = trim_context(messages)
    _, model = run_agent_turn(
        client,
        model,
        messages,
        state,
        label=f"{SITE_NAME} (analysis)",
    )
    return model


def parse_cli() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Clawbot8 interactive AI harness")
    parser.add_argument(
        "--model",
        choices=sorted(FREE_MODELS),
        help="Default model choice (1-5) without interactive prompt",
    )
    parser.add_argument("--autoconfirm", action="store_true", help="Auto-confirm tool execution")
    parser.add_argument("--no-agent", action="store_true", help="Disable agent loop on startup")
    parser.add_argument("--prompt", choices=tuple(SYSTEM_PROMPTS), default="default")
    parser.add_argument("--json", action="store_true", help="Request JSON responses from the model")
    return parser.parse_args()


def chat_loop() -> None:
    args = parse_cli()
    state = SessionState(
        current_system=args.prompt,
        use_json=args.json,
        agent_mode=not args.no_agent,
        auto_confirm_tools=args.autoconfirm,
    )

    api_key = load_api_key()
    if not api_key:
        print("Error: set OPENROUTER_API_KEY in your environment or .env file.")
        print("  export OPENROUTER_API_KEY='sk-or-v1-...'")
        return

    model = (
        FREE_MODELS[args.model]["id"]
        if args.model
        else select_model()
    )
    client = OpenAI(
        base_url="https://openrouter.ai/api/v1",
        api_key=api_key,
        default_headers={"HTTP-Referer": SITE_URL, "X-Title": SITE_NAME},
    )

    messages: list[dict[str, Any]] = [
        {"role": "system", "content": SYSTEM_PROMPTS[state.current_system]}
    ]

    print("\n" + "=" * 70)
    print("Clawbot8 is ready")
    print("Type /help for available commands")
    print(f"Agent mode is {'ON' if state.agent_mode else 'OFF'}")
    print("=" * 70 + "\n")

    while True:
        try:
            user_input = input("You: ").strip()
            if not user_input:
                continue

            file_path = detect_file_read_request(user_input)
            if file_path:
                model = handle_file_read(client, model, messages, state, file_path)
                continue

            if user_input.startswith("/"):
                cmd = user_input.split()
                name = cmd[0].lower()
                if name in {"/quit", "/exit"}:
                    print("Goodbye.")
                    break
                if name == "/help":
                    print_help()
                elif name == "/model":
                    model = select_model()
                    print(f"Model changed to: {model}")
                elif name == "/temperature" and len(cmd) > 1:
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
                        messages[0] = {
                            "role": "system",
                            "content": SYSTEM_PROMPTS[state.current_system],
                        }
                        print(f"System prompt changed to: {state.current_system}")
                    else:
                        print(f"Unknown prompt. Choices: {', '.join(SYSTEM_PROMPTS)}")
                elif name == "/clear":
                    messages[:] = [
                        {"role": "system", "content": SYSTEM_PROMPTS[state.current_system]}
                    ]
                    print("Conversation cleared.")
                elif name == "/info":
                    print(
                        f"Model: {model} | Temp: {state.temperature} | "
                        f"Max Tokens: {state.max_output_tokens} | JSON: {state.use_json} | "
                        f"Agent: {state.agent_mode} | Auto-confirm: {state.auto_confirm_tools} | "
                        f"Prompt: {state.current_system}"
                    )
                elif name == "/exec" and len(cmd) > 1:
                    command = " ".join(cmd[1:])
                    output = run_confirmed_command(command, state, action="execute")
                    if output is not None:
                        messages.append(
                            {"role": "assistant", "content": f"Command output:\n{output}"}
                        )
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
                            client,
                            model,
                            messages,
                            state,
                            label=f"{SITE_NAME} (analysis)",
                        )
                elif name == "/autofix" and len(cmd) > 1:
                    command = " ".join(cmd[1:])
                    output = run_confirmed_command(command, state, action="run")
                    if output is None:
                        continue

                    print("🤖 Asking AI for a fix...", flush=True)
                    reply = get_ai_fix(FIX_MODEL, client, command, output)
                    print(f"🤖 AI raw reply: {reply}")

                    fix_cmd = parse_fix_json(reply)
                    if fix_cmd is None:
                        print("✅ No fix needed or no valid command suggested.")
                        messages.append(
                            {
                                "role": "assistant",
                                "content": (
                                    f"Command `{command}` output:\n{output}\nNo fix suggested."
                                ),
                            }
                        )
                        continue

                    print(f"\n⚠️  AI suggests running: {fix_cmd}")
                    if not confirm_action("Execute this fix?", state):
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
                        continue

                    stdout2, stderr2, _ = run_system_command(fix_cmd)
                    output2 = format_command_output(stdout2, stderr2)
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
                    print("Unknown command. Type /help for available commands.")
                continue

            messages.append({"role": "user", "content": user_input})
            messages[:] = trim_context(messages)
            _, model = run_agent_turn(client, model, messages, state)

        except KeyboardInterrupt:
            print("\n\nGoodbye.")
            break
        except EOFError:
            print("\nGoodbye.")
            break


if __name__ == "__main__":
    chat_loop()
