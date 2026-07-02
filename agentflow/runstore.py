"""SQLite-backed store for runbook runs -- a tamper-evident system-of-record.

Every run and every step is persisted with status, timing, output, and error.
This is what turns "an agent did something" into a durable, queryable audit
trail: the asset that (a) satisfies compliance and (b) becomes the data flywheel
for improving planners/verifiers over time.

To make the trail trustworthy as *evidence*, steps are linked into a hash chain
(each step's ``hash`` covers its own fields plus the previous step's ``hash``).
Editing, reordering, inserting, or deleting any recorded step breaks the chain,
and :meth:`RunStore.verify_chain` recomputes it to detect exactly where. This is
the difference between "a log we asked you to trust" and "a record you can prove
was not altered after the fact".

Uses only the standard-library ``sqlite3`` and ``hashlib``.
"""

from __future__ import annotations

import hashlib
import json
import sqlite3
import time
import uuid
from typing import Any

# Seed of every per-run hash chain (the "genesis" link).
GENESIS_HASH = "0" * 64

_SCHEMA = """
CREATE TABLE IF NOT EXISTS runs (
    id           TEXT PRIMARY KEY,
    runbook      TEXT NOT NULL,
    goal         TEXT,
    status       TEXT NOT NULL,
    started_at   REAL NOT NULL,
    finished_at  REAL,
    chain_head   TEXT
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
    prev_hash    TEXT,
    hash         TEXT,
    PRIMARY KEY (run_id, seq),
    FOREIGN KEY (run_id) REFERENCES runs(id)
);
CREATE INDEX IF NOT EXISTS idx_runs_status ON runs(status);
CREATE INDEX IF NOT EXISTS idx_steps_run ON steps(run_id);
"""


def _canonical_payload(
    run_id: str,
    seq: int,
    action: str,
    type_: str | None,
    status: str,
    attempts: int,
    started_at: float | None,
    finished_at: float | None,
    output_text: str | None,
    error: str | None,
) -> str:
    """Deterministic serialization of the immutable fields of one step.

    The same bytes must be produced at write time and at verify time, so this
    hashes the *stored* representation of ``output`` (its JSON text), never a
    re-encoded Python object.
    """
    return json.dumps(
        {
            "run_id": run_id,
            "seq": seq,
            "action": action,
            "type": type_,
            "status": status,
            "attempts": attempts,
            "started_at": started_at,
            "finished_at": finished_at,
            "output": output_text,
            "error": error,
        },
        sort_keys=True,
        separators=(",", ":"),
        default=str,
    )


def _hash_link(prev_hash: str, payload: str) -> str:
    return hashlib.sha256(f"{prev_hash}\n{payload}".encode("utf-8")).hexdigest()


class RunStore:
    def __init__(self, path: str = ":memory:") -> None:
        self.path = path
        self._conn = sqlite3.connect(path)
        self._conn.row_factory = sqlite3.Row
        self._conn.executescript(_SCHEMA)
        self._migrate()
        self._conn.commit()

    def _migrate(self) -> None:
        """Add hash-chain columns to stores created before they existed."""
        run_cols = {row["name"] for row in self._conn.execute("PRAGMA table_info(runs)")}
        if "chain_head" not in run_cols:
            self._conn.execute("ALTER TABLE runs ADD COLUMN chain_head TEXT")
        if "run_type" not in run_cols:
            self._conn.execute("ALTER TABLE runs ADD COLUMN run_type TEXT DEFAULT 'runbook'")
        if "source_hash" not in run_cols:
            self._conn.execute("ALTER TABLE runs ADD COLUMN source_hash TEXT")
        step_cols = {row["name"] for row in self._conn.execute("PRAGMA table_info(steps)")}
        if "prev_hash" not in step_cols:
            self._conn.execute("ALTER TABLE steps ADD COLUMN prev_hash TEXT")
        if "hash" not in step_cols:
            self._conn.execute("ALTER TABLE steps ADD COLUMN hash TEXT")
        self._conn.execute(
            """
            CREATE TABLE IF NOT EXISTS policy_decisions (
                run_id       TEXT NOT NULL,
                seq          INTEGER NOT NULL,
                action       TEXT NOT NULL,
                allowed      INTEGER NOT NULL,
                rule_id      TEXT,
                reason       TEXT,
                PRIMARY KEY (run_id, seq),
                FOREIGN KEY (run_id) REFERENCES runs(id)
            )
            """
        )
        self._conn.execute(
            """
            CREATE TABLE IF NOT EXISTS run_checkpoints (
                run_id           TEXT PRIMARY KEY,
                flow_name        TEXT NOT NULL,
                source           TEXT,
                seq              INTEGER NOT NULL,
                pending_action   TEXT NOT NULL,
                approval_token   TEXT,
                ctx_json         TEXT NOT NULL,
                remaining_stages TEXT NOT NULL,
                params_json      TEXT,
                FOREIGN KEY (run_id) REFERENCES runs(id)
            )
            """
        )
        self._conn.execute(
            """
            CREATE TABLE IF NOT EXISTS approvals (
                run_id       TEXT NOT NULL,
                seq          INTEGER NOT NULL,
                action       TEXT NOT NULL,
                token        TEXT NOT NULL,
                approved_by  TEXT,
                approved_at  REAL,
                status       TEXT NOT NULL DEFAULT 'pending',
                PRIMARY KEY (run_id, seq),
                FOREIGN KEY (run_id) REFERENCES runs(id)
            )
            """
        )

    # -- writes ------------------------------------------------------------ #
    def start_run(
        self,
        runbook: str,
        goal: str = "",
        *,
        run_type: str = "runbook",
        source_hash: str = "",
    ) -> str:
        run_id = uuid.uuid4().hex[:12]
        self._conn.execute(
            "INSERT INTO runs (id, runbook, goal, status, started_at, chain_head, run_type, source_hash) "
            "VALUES (?,?,?,?,?,?,?,?)",
            (run_id, runbook, goal, "running", time.time(), GENESIS_HASH, run_type, source_hash or None),
        )
        self._conn.commit()
        return run_id

    def _prev_hash(self, run_id: str) -> str:
        row = self._conn.execute(
            "SELECT hash FROM steps WHERE run_id=? ORDER BY seq DESC LIMIT 1",
            (run_id,),
        ).fetchone()
        if row is None or row["hash"] is None:
            return GENESIS_HASH
        return row["hash"]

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
    ) -> str:
        output_text = json.dumps(output) if output is not None else None
        prev_hash = self._prev_hash(run_id)
        payload = _canonical_payload(
            run_id, seq, action, type, status, attempts,
            started_at, finished_at, output_text, error,
        )
        link_hash = _hash_link(prev_hash, payload)
        self._conn.execute(
            """INSERT OR REPLACE INTO steps
               (run_id, seq, action, type, status, attempts, started_at, finished_at,
                output, error, prev_hash, hash)
               VALUES (?,?,?,?,?,?,?,?,?,?,?,?)""",
            (
                run_id,
                seq,
                action,
                type,
                status,
                attempts,
                started_at,
                finished_at,
                output_text,
                error,
                prev_hash,
                link_hash,
            ),
        )
        # The run's chain head advances to the latest link so the run row itself
        # seals the whole sequence.
        self._conn.execute(
            "UPDATE runs SET chain_head=? WHERE id=?", (link_hash, run_id)
        )
        self._conn.commit()
        return link_hash

    def record_policy_decision(
        self,
        run_id: str,
        seq: int,
        action: str,
        allowed: bool,
        rule_id: str = "",
        reason: str = "",
    ) -> None:
        self._conn.execute(
            """INSERT OR REPLACE INTO policy_decisions
               (run_id, seq, action, allowed, rule_id, reason)
               VALUES (?,?,?,?,?,?)""",
            (run_id, seq, action, 1 if allowed else 0, rule_id, reason),
        )
        self._conn.commit()

    def list_policy_decisions(self, run_id: str) -> list[dict]:
        rows = self._conn.execute(
            "SELECT * FROM policy_decisions WHERE run_id=? ORDER BY seq",
            (run_id,),
        ).fetchall()
        return [
            {
                "seq": row["seq"],
                "action": row["action"],
                "allowed": bool(row["allowed"]),
                "rule_id": row["rule_id"],
                "reason": row["reason"],
            }
            for row in rows
        ]

    def finish_run(self, run_id: str, status: str) -> None:
        self._conn.execute(
            "UPDATE runs SET status=?, finished_at=? WHERE id=?",
            (status, time.time(), run_id),
        )
        self._conn.commit()

    def save_checkpoint(
        self,
        run_id: str,
        *,
        flow_name: str,
        source: str,
        seq: int,
        pending_action: str,
        approval_token: str,
        ctx_state: dict[str, Any],
        remaining_stages: list[str],
        params: dict[str, Any] | None = None,
    ) -> None:
        self._conn.execute(
            """INSERT OR REPLACE INTO run_checkpoints
               (run_id, flow_name, source, seq, pending_action, approval_token,
                ctx_json, remaining_stages, params_json)
               VALUES (?,?,?,?,?,?,?,?,?)""",
            (
                run_id,
                flow_name,
                source,
                seq,
                pending_action,
                approval_token,
                json.dumps(ctx_state),
                json.dumps(remaining_stages),
                json.dumps(params or {}),
            ),
        )
        if approval_token:
            self._conn.execute(
                """INSERT OR REPLACE INTO approvals
                   (run_id, seq, action, token, status)
                   VALUES (?,?,?,?,?)""",
                (run_id, seq, pending_action, approval_token, "pending"),
            )
        self._conn.commit()

    def get_checkpoint(self, run_id: str) -> dict | None:
        row = self._conn.execute(
            "SELECT * FROM run_checkpoints WHERE run_id=?", (run_id,)
        ).fetchone()
        if row is None:
            return None
        data = dict(row)
        data["ctx_state"] = json.loads(data.pop("ctx_json"))
        data["remaining_stages"] = json.loads(data.pop("remaining_stages"))
        params_raw = data.pop("params_json")
        data["params"] = json.loads(params_raw) if params_raw else {}
        return data

    def grant_approval(
        self, run_id: str, seq: int, *, approved_by: str = ""
    ) -> bool:
        cur = self._conn.execute(
            """UPDATE approvals
               SET status='approved', approved_by=?, approved_at=?
               WHERE run_id=? AND seq=? AND status='pending'""",
            (approved_by, time.time(), run_id, seq),
        )
        self._conn.commit()
        return cur.rowcount > 0

    def list_pending_approvals(self, run_id: str | None = None) -> list[dict]:
        if run_id:
            rows = self._conn.execute(
                "SELECT * FROM approvals WHERE run_id=? AND status='pending' ORDER BY seq",
                (run_id,),
            ).fetchall()
        else:
            rows = self._conn.execute(
                "SELECT * FROM approvals WHERE status='pending' ORDER BY approved_at"
            ).fetchall()
        return [dict(row) for row in rows]

    def clear_checkpoint(self, run_id: str) -> None:
        self._conn.execute("DELETE FROM run_checkpoints WHERE run_id=?", (run_id,))
        self._conn.commit()

    # -- integrity --------------------------------------------------------- #
    def verify_chain(self, run_id: str) -> dict | None:
        """Recompute the per-run hash chain and report whether it is intact.

        Returns ``None`` if the run does not exist. Otherwise a dict::

            {
              "run_id": ...,
              "ok": bool,            # chain intact AND sealed by runs.chain_head
              "steps": int,
              "head": "<sha256>",    # recomputed head of the chain
              "sealed_head": "...",  # head recorded on the run row
              "broken_at": int|None, # seq of the first tampered/relinked step
              "reason": str,         # human-readable verdict
            }
        """
        run = self._conn.execute(
            "SELECT chain_head FROM runs WHERE id=?", (run_id,)
        ).fetchone()
        if run is None:
            return None
        rows = self._conn.execute(
            "SELECT * FROM steps WHERE run_id=? ORDER BY seq", (run_id,)
        ).fetchall()

        prev = GENESIS_HASH
        broken_at: int | None = None
        reason = "intact"
        for row in rows:
            payload = _canonical_payload(
                run_id,
                row["seq"],
                row["action"],
                row["type"],
                row["status"],
                row["attempts"],
                row["started_at"],
                row["finished_at"],
                row["output"],
                row["error"],
            )
            expected = _hash_link(prev, payload)
            if row["prev_hash"] != prev:
                broken_at = row["seq"]
                reason = f"step {row['seq']} prev_hash does not link to step {row['seq'] - 1}"
                break
            if row["hash"] != expected:
                broken_at = row["seq"]
                reason = f"step {row['seq']} contents were altered after recording"
                break
            prev = row["hash"]

        sealed_head = run["chain_head"]
        ok = broken_at is None and prev == sealed_head
        if broken_at is None and not ok:
            reason = "chain head recorded on the run does not match the steps"
        return {
            "run_id": run_id,
            "ok": ok,
            "steps": len(rows),
            "head": prev,
            "sealed_head": sealed_head,
            "broken_at": broken_at,
            "reason": reason if not ok else "intact",
        }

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

    def get_run(self, run_id: str, *, verify: bool = True) -> dict | None:
        row = self._conn.execute("SELECT * FROM runs WHERE id=?", (run_id,)).fetchone()
        if row is None:
            return None
        run = self._run_row(row)
        steps = self._conn.execute(
            "SELECT * FROM steps WHERE run_id=? ORDER BY seq", (run_id,)
        ).fetchall()
        run["steps"] = [self._step_row(s) for s in steps]
        run["policy_decisions"] = self.list_policy_decisions(run_id)
        if verify:
            run["integrity"] = self.verify_chain(run_id)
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
