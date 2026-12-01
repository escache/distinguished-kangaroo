"""In-memory job runner for whitelisted console commands."""

from __future__ import annotations

import os
import signal
import subprocess
import sys
import threading
import time
import uuid
from dataclasses import dataclass, field
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
VENV_PYTHON = REPO_ROOT / ".venv" / "bin" / "python"
MAX_LOG = 200_000
MAX_JOBS = 80
TIMEOUT = 900
PLACEHOLDER_PYTHONS = {".venv/bin/python", "python", "python3"}


def python_executable() -> str:
    if VENV_PYTHON.is_file():
        return str(VENV_PYTHON)
    return sys.executable


def materialize_argv(argv: list[str]) -> list[str]:
    if not argv:
        return []
    head = argv[0]
    if head in PLACEHOLDER_PYTHONS or Path(head).name in {"python", "python3"}:
        return [python_executable(), *argv[1:]]
    return list(argv)


def _clip(text: str) -> str:
    if len(text) <= MAX_LOG:
        return text
    return text[:MAX_LOG] + f"\n\n[output truncated at {MAX_LOG} characters]"


@dataclass
class Job:
    id: str
    tool_id: str
    argv: list[str]
    status: str = "queued"
    returncode: int | None = None
    stdout: str = ""
    stderr: str = ""
    started: float | None = None
    finished: float | None = None
    error: str | None = None
    proc: subprocess.Popen | None = field(default=None, repr=False)

    def duration(self) -> float | None:
        if self.started is None:
            return None
        end = self.finished if self.finished is not None else time.monotonic()
        return round(end - self.started, 3)

    def public(self, *, stdout_from: int = 0, stderr_from: int = 0) -> dict:
        return {
            "id": self.id,
            "tool_id": self.tool_id,
            "argv": self.argv,
            "status": self.status,
            "returncode": self.returncode,
            "stdout": self.stdout[stdout_from:],
            "stderr": self.stderr[stderr_from:],
            "stdout_len": len(self.stdout),
            "stderr_len": len(self.stderr),
            "duration": self.duration(),
            "started": self.started,
            "finished": self.finished,
            "error": self.error,
        }


class JobStore:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._jobs: dict[str, Job] = {}

    def get(self, job_id: str) -> Job | None:
        with self._lock:
            return self._jobs.get(job_id)

    def list(self) -> list[dict]:
        with self._lock:
            jobs = sorted(self._jobs.values(), key=lambda job: job.started or 0, reverse=True)
            return [job.public() for job in jobs]

    def start(self, tool_id: str, argv: list[str]) -> Job:
        job = Job(id=uuid.uuid4().hex[:12], tool_id=tool_id, argv=materialize_argv(argv))
        with self._lock:
            self._jobs[job.id] = job
            self._prune_locked()
        threading.Thread(target=self._run, args=(job.id,), daemon=True).start()
        return job

    def start_builtin(self, tool_id: str, argv: list[str], func, params: dict) -> Job:
        job = Job(id=uuid.uuid4().hex[:12], tool_id=tool_id, argv=list(argv))
        with self._lock:
            self._jobs[job.id] = job
            self._prune_locked()
        threading.Thread(target=self._run_builtin, args=(job.id, func, params), daemon=True).start()
        return job

    def cancel(self, job_id: str) -> bool:
        with self._lock:
            job = self._jobs.get(job_id)
            if job is None or job.status not in {"queued", "running"}:
                return False
            proc = job.proc
            job.status = "cancelled"
        if proc and proc.poll() is None:
            try:
                os.killpg(proc.pid, signal.SIGTERM)
            except (ProcessLookupError, PermissionError, OSError):
                try:
                    proc.terminate()
                except OSError:
                    pass
        return True

    def _append(self, job: Job, stream: str, chunk: str) -> None:
        with self._lock:
            if stream == "stdout":
                job.stdout = _clip(job.stdout + chunk)
            else:
                job.stderr = _clip(job.stderr + chunk)

    def _run(self, job_id: str) -> None:
        with self._lock:
            job = self._jobs[job_id]
            if job.status == "cancelled":
                job.finished = time.monotonic()
                return
            job.status = "running"
            job.started = time.monotonic()
        env = os.environ.copy()
        venv_bin = str(REPO_ROOT / ".venv" / "bin")
        env["PATH"] = venv_bin + os.pathsep + env.get("PATH", "")
        env["PYTHONUNBUFFERED"] = "1"
        env["PYTHONPATH"] = str(REPO_ROOT) + os.pathsep + env.get("PYTHONPATH", "")
        try:
            proc = subprocess.Popen(
                job.argv,
                cwd=REPO_ROOT,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                env=env,
                start_new_session=True,
            )
        except OSError as exc:
            with self._lock:
                job.status = "error"
                job.error = str(exc)
                job.finished = time.monotonic()
            return
        with self._lock:
            job.proc = proc
            cancelled = job.status == "cancelled"
        if cancelled:
            try:
                os.killpg(proc.pid, signal.SIGTERM)
            except (ProcessLookupError, PermissionError, OSError):
                proc.terminate()
        stdout_thread = threading.Thread(
            target=self._pump, args=(job, "stdout", proc.stdout), daemon=True
        )
        stderr_thread = threading.Thread(
            target=self._pump, args=(job, "stderr", proc.stderr), daemon=True
        )
        stdout_thread.start()
        stderr_thread.start()
        timed_out = False
        try:
            proc.wait(timeout=TIMEOUT)
        except subprocess.TimeoutExpired:
            timed_out = True
            try:
                os.killpg(proc.pid, signal.SIGKILL)
            except (ProcessLookupError, PermissionError, OSError):
                proc.kill()
            proc.wait()
        stdout_thread.join(timeout=2)
        stderr_thread.join(timeout=2)
        with self._lock:
            job.returncode = proc.returncode
            job.finished = time.monotonic()
            job.proc = None
            if job.status == "cancelled":
                return
            if timed_out:
                job.status = "timeout"
                job.error = f"process timed out after {TIMEOUT} seconds"
                job.stderr = _clip(job.stderr + f"\nprocess timed out after {TIMEOUT} seconds")
            elif proc.returncode == 0:
                job.status = "ok"
            else:
                job.status = "error"

    def _run_builtin(self, job_id: str, func, params: dict) -> None:
        with self._lock:
            job = self._jobs[job_id]
            if job.status == "cancelled":
                job.finished = time.monotonic()
                return
            job.status = "running"
            job.started = time.monotonic()
        try:
            code, stdout, stderr = func(params)
        except Exception as exc:  # noqa: BLE001 - surface builtin failures to the UI
            with self._lock:
                job.status = "error"
                job.error = str(exc)
                job.stderr = _clip(str(exc))
                job.returncode = 1
                job.finished = time.monotonic()
            return
        with self._lock:
            if job.status == "cancelled":
                job.finished = time.monotonic()
                return
            job.stdout = _clip(stdout or "")
            job.stderr = _clip(stderr or "")
            job.returncode = int(code)
            job.finished = time.monotonic()
            job.status = "ok" if code == 0 else "error"

    def _pump(self, job: Job, stream: str, handle) -> None:
        if handle is None:
            return
        try:
            while True:
                chunk = handle.read(4096)
                if not chunk:
                    break
                self._append(job, stream, chunk)
        finally:
            handle.close()

    def _prune_locked(self) -> None:
        if len(self._jobs) <= MAX_JOBS:
            return
        finished = [job for job in self._jobs.values() if job.status not in {"queued", "running"}]
        finished.sort(key=lambda job: job.finished or 0)
        for job in finished[: max(0, len(self._jobs) - MAX_JOBS)]:
            self._jobs.pop(job.id, None)


STORE = JobStore()
