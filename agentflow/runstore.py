"""SQLite-backed store for runbook runs -- the embryo of a system-of-record.

Every run and every step is persisted with status, timing, output, and error.
This is what turns "an agent did something" into a durable, queryable audit
trail: the asset that (a) satisfies compliance and (b) becomes the data flywheel
for improving planners/verifiers over time.

Uses only the standard-library ``sqlite3``.
"""

from __future__ import annotations

import json
import sqlite3
import time
import uuid
from typing import Any

_SCHEMA = """
CREATE TABLE IF NOT EXISTS runs (
    id           TEXT PRIMARY KEY,
    runbook      TEXT NOT NULL,
    goal         TEXT,
    status       TEXT NOT NULL,
    started_at   REAL NOT NULL,
    finished_at  REAL
);
CREATE TABLE IF NOT EXISTS steps (
    run_id       TEXT NOT NULL,
    seq          INTEGER NOT NULL,
    action       TEXT NOT NULL,
    type         TEXT,
    status       TEXT NOT NULL,
    attempts     INTEGER NOT NULL DEFAULT 0,
    started_at   REAL,
    finished_at  REAL,
    output       TEXT,
    error        TEXT,
    PRIMARY KEY (run_id, seq),
    FOREIGN KEY (run_id) REFERENCES runs(id)
);
CREATE INDEX IF NOT EXISTS idx_runs_status ON runs(status);
CREATE INDEX IF NOT EXISTS idx_steps_run ON steps(run_id);
"""


class RunStore:
    def __init__(self, path: str = ":memory:") -> None:
        self.path = path
        self._conn = sqlite3.connect(path)
        self._conn.row_factory = sqlite3.Row
        self._conn.executescript(_SCHEMA)
        self._conn.commit()

    # -- writes ------------------------------------------------------------ #
    def start_run(self, runbook: str, goal: str = "") -> str:
        run_id = uuid.uuid4().hex[:12]
        self._conn.execute(
            "INSERT INTO runs (id, runbook, goal, status, started_at) VALUES (?,?,?,?,?)",
            (run_id, runbook, goal, "running", time.time()),
        )
        self._conn.commit()
        return run_id

    def record_step(
        self,
        run_id: str,
        seq: int,
        action: str,
        status: str,
        type: str | None = None,
        attempts: int = 0,
        started_at: float | None = None,
        finished_at: float | None = None,
        output: Any = None,
        error: str | None = None,
    ) -> None:
        self._conn.execute(
            """INSERT OR REPLACE INTO steps
               (run_id, seq, action, type, status, attempts, started_at, finished_at, output, error)
               VALUES (?,?,?,?,?,?,?,?,?,?)""",
            (
                run_id,
                seq,
                action,
                type,
                status,
                attempts,
                started_at,
                finished_at,
                json.dumps(output) if output is not None else None,
                error,
            ),
        )
        self._conn.commit()

    def finish_run(self, run_id: str, status: str) -> None:
        self._conn.execute(
            "UPDATE runs SET status=?, finished_at=? WHERE id=?",
            (status, time.time(), run_id),
        )
        self._conn.commit()

    # -- reads ------------------------------------------------------------- #
    def list_runs(self, status: str | None = None, limit: int = 50) -> list[dict]:
        if status:
            cur = self._conn.execute(
                "SELECT * FROM runs WHERE status=? ORDER BY started_at DESC LIMIT ?",
                (status, limit),
            )
        else:
            cur = self._conn.execute(
                "SELECT * FROM runs ORDER BY started_at DESC LIMIT ?", (limit,)
            )
        return [self._run_row(row) for row in cur.fetchall()]

    def get_run(self, run_id: str) -> dict | None:
        row = self._conn.execute("SELECT * FROM runs WHERE id=?", (run_id,)).fetchone()
        if row is None:
            return None
        run = self._run_row(row)
        steps = self._conn.execute(
            "SELECT * FROM steps WHERE run_id=? ORDER BY seq", (run_id,)
        ).fetchall()
        run["steps"] = [self._step_row(s) for s in steps]
        return run

    def stats(self) -> dict:
        total = self._conn.execute("SELECT COUNT(*) FROM runs").fetchone()[0]
        by_status = {
            row["status"]: row["n"]
            for row in self._conn.execute(
                "SELECT status, COUNT(*) AS n FROM runs GROUP BY status"
            ).fetchall()
        }
        # Per-action reliability -- the seed of the data flywheel.
        flaky = self._conn.execute(
            """SELECT action,
                      SUM(CASE WHEN status='failed' THEN 1 ELSE 0 END) AS failures,
                      COUNT(*) AS runs
               FROM steps GROUP BY action HAVING failures > 0
               ORDER BY failures DESC LIMIT 20"""
        ).fetchall()
        return {
            "total_runs": total,
            "by_status": by_status,
            "flaky_actions": [
                {"action": r["action"], "failures": r["failures"], "runs": r["runs"]}
                for r in flaky
            ],
        }

    def delete_run(self, run_id: str) -> bool:
        self._conn.execute("DELETE FROM steps WHERE run_id=?", (run_id,))
        cur = self._conn.execute("DELETE FROM runs WHERE id=?", (run_id,))
        self._conn.commit()
        return cur.rowcount > 0

    def close(self) -> None:
        self._conn.close()

    # -- helpers ----------------------------------------------------------- #
    @staticmethod
    def _run_row(row: sqlite3.Row) -> dict:
        data = dict(row)
        if data.get("started_at") and data.get("finished_at"):
            data["duration_s"] = round(data["finished_at"] - data["started_at"], 4)
        return data

    @staticmethod
    def _step_row(row: sqlite3.Row) -> dict:
        data = dict(row)
        if data.get("output"):
            try:
                data["output"] = json.loads(data["output"])
            except (TypeError, json.JSONDecodeError):
                pass
        return data
