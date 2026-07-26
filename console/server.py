"""Stdlib-only local web server for whitelisted research tools."""

from __future__ import annotations

import argparse
import json
import mimetypes
import os
from pathlib import Path
import subprocess
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

try:
    from console.tools import BY_ID, Tool, catalog_json
except ModuleNotFoundError:
    from tools import BY_ID, Tool, catalog_json

REPO_ROOT = Path(__file__).resolve().parent.parent
CONSOLE_ROOT = Path(__file__).resolve().parent
OUTPUT_ROOT = (REPO_ROOT / "output").resolve()
MAX_OUTPUT = 200_000
MAX_ARTIFACT = 1_000_000
TIMEOUT = 900


def json_bytes(value: object) -> bytes:
    return json.dumps(value, indent=2).encode("utf-8")


def inside(path: Path, root: Path) -> bool:
    try:
        path.relative_to(root)
        return True
    except ValueError:
        return False


def resolve_artifact(requested: str | None) -> Path | None:
    """Resolve an existing regular file strictly below output/."""
    if not requested:
        return None
    candidate = (OUTPUT_ROOT / requested).resolve()
    if not inside(candidate, OUTPUT_ROOT) or not candidate.is_file():
        return None
    return candidate


def validate_value(param, value):
    if param.type == "bool":
        if not isinstance(value, bool):
            raise ValueError(f"{param.name} must be a boolean")
        return value
    if not isinstance(value, (str, int, float)) or isinstance(value, bool):
        raise ValueError(f"{param.name} has an invalid value")
    if param.type == "int":
        try:
            result = int(value)
        except (TypeError, ValueError):
            raise ValueError(f"{param.name} must be an integer") from None
    elif param.type == "str":
        result = str(value)
    elif param.type == "choice":
        result = str(value)
    else:
        raise ValueError(f"unsupported parameter type {param.type}")
    if param.choices is not None and result not in param.choices:
        raise ValueError(f"{param.name} must be one of {list(param.choices)}")
    return result


def build_argv(tool: Tool, supplied: dict) -> list[str]:
    if not isinstance(supplied, dict):
        raise ValueError("params must be an object")
    known = {param.name for param in tool.params}
    unknown = set(supplied) - known
    if unknown:
        raise ValueError(f"unknown params: {sorted(unknown)}")
    argv = list(tool.argv)
    for param in tool.params:
        present = param.name in supplied
        raw = supplied[param.name] if present else param.default
        if raw is None:
            if param.required:
                raise ValueError(f"missing required param: {param.name}")
            continue
        value = validate_value(param, raw)
        if param.type == "bool":
            if value:
                argv.append(param.flag)
        elif param.flag is None:
            argv.append(str(value))
        else:
            argv.extend((param.flag, str(value)))
    return argv


def truncate(text: str) -> str:
    if len(text) <= MAX_OUTPUT:
        return text
    return text[:MAX_OUTPUT] + f"\n\n[output truncated at {MAX_OUTPUT} characters]"


class Handler(BaseHTTPRequestHandler):
    server_version = "ResearchConsole/1.0"

    def send_json(self, payload: object, status: int = 200) -> None:
        body = json_bytes(payload)
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def send_error_json(self, message: str, status: int = 400) -> None:
        self.send_json({"error": message}, status)

    def do_GET(self) -> None:
        parsed = urlparse(self.path)
        if parsed.path == "/api/tools":
            self.send_json(catalog_json())
        elif parsed.path == "/api/artifacts":
            self.send_json(self.artifacts())
        elif parsed.path == "/api/artifact":
            self.artifact(parse_qs(parsed.query).get("path", [None])[0])
        elif parsed.path in ("/", "/index.html", "/app.js", "/style.css"):
            self.static(parsed.path)
        else:
            self.send_error_json("not found", 404)

    def do_POST(self) -> None:
        if urlparse(self.path).path != "/api/run":
            self.send_error_json("not found", 404)
            return
        try:
            length = int(self.headers.get("Content-Length", "0"))
            request = json.loads(self.rfile.read(length))
            tool = BY_ID.get(request.get("tool_id"))
            if tool is None:
                raise ValueError("unknown tool_id")
            argv = build_argv(tool, request.get("params", {}))
            env = os.environ.copy()
            env["PATH"] = str(REPO_ROOT / ".venv" / "bin") + os.pathsep + env.get("PATH", "")
            started = time.monotonic()
            try:
                result = subprocess.run(argv, cwd=REPO_ROOT, capture_output=True,
                                        text=True, timeout=TIMEOUT, env=env)
                returncode, stdout, stderr = result.returncode, result.stdout, result.stderr
            except subprocess.TimeoutExpired as exc:
                returncode = -1
                stdout = (exc.stdout or "") if isinstance(exc.stdout, str) else ""
                stderr = (exc.stderr or "") if isinstance(exc.stderr, str) else ""
                stderr += f"\nprocess timed out after {TIMEOUT} seconds"
            self.send_json({"returncode": returncode, "stdout": truncate(stdout),
                            "stderr": truncate(stderr), "duration": round(time.monotonic() - started, 3),
                            "argv": argv})
        except (ValueError, KeyError, json.JSONDecodeError) as exc:
            self.send_error_json(str(exc), 400)

    def artifacts(self):
        records = []
        if not OUTPUT_ROOT.exists():
            return records
        for path in sorted(OUTPUT_ROOT.rglob("*")):
            if path.is_file() and inside(path.resolve(), OUTPUT_ROOT):
                stat = path.stat()
                records.append({"path": str(path.relative_to(OUTPUT_ROOT)),
                                "size": stat.st_size, "mtime": stat.st_mtime})
        return records

    def artifact(self, requested: str | None) -> None:
        if not requested:
            self.send_error_json("path is required")
            return
        candidate = resolve_artifact(requested)
        if candidate is None:
            self.send_error_json("artifact path is outside output/ or does not exist", 403)
            return
        if candidate.stat().st_size > MAX_ARTIFACT:
            self.send_json({"path": requested, "binary": True,
                            "note": f"file exceeds {MAX_ARTIFACT} byte limit"}, 200)
            return
        data = candidate.read_bytes()
        try:
            text = data.decode("utf-8")
        except UnicodeDecodeError:
            self.send_json({"path": requested, "binary": True,
                            "note": "binary file; content is not rendered"}, 200)
            return
        self.send_json({"path": requested, "binary": False, "content": text})

    def static(self, path: str) -> None:
        filename = "index.html" if path in ("/", "/index.html") else path.lstrip("/")
        target = (CONSOLE_ROOT / filename).resolve()
        if not inside(target, CONSOLE_ROOT) or not target.is_file():
            self.send_error_json("not found", 404)
            return
        body = target.read_bytes()
        self.send_response(200)
        self.send_header("Content-Type", mimetypes.guess_type(str(target))[0] or "application/octet-stream")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, format: str, *args) -> None:
        print(f"[console] {self.address_string()} {format % args}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Local Research Console")
    parser.add_argument("--port", type=int, default=8100)
    args = parser.parse_args()
    server = ThreadingHTTPServer(("0.0.0.0", args.port), Handler)
    print(f"Research Console listening on http://0.0.0.0:{args.port}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
