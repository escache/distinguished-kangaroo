"""External ledger anchoring for tamper-evident run chains."""

from __future__ import annotations

import json
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

from .runstore import RunStore


def build_anchor_record(run_id: str, integrity: dict[str, Any]) -> dict[str, Any]:
    return {
        "run_id": run_id,
        "anchored_at": time.time(),
        "chain_head": integrity.get("head"),
        "sealed_head": integrity.get("sealed_head"),
        "steps": integrity.get("steps"),
        "ok": integrity.get("ok"),
    }


def anchor_run_chain(
    store: RunStore,
    run_id: str,
    dest: str | Path,
    *,
    method: str = "file",
) -> dict[str, Any]:
    """Anchor a run's chain head to a local file or HTTP endpoint.

    ``dest`` may be a filesystem path or ``http(s)://`` URL (POST JSON body).
    Returns the anchor record written.
    """
    integrity = store.verify_chain(run_id)
    if integrity is None:
        raise ValueError(f"no run {run_id!r}")
    record = build_anchor_record(run_id, integrity)
    payload = json.dumps(record, indent=2, sort_keys=True).encode("utf-8")

    dest_str = str(dest)
    if dest_str.startswith("http://") or dest_str.startswith("https://"):
        req = urllib.request.Request(
            dest_str,
            data=payload,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=30) as resp:
                status = resp.status
        except urllib.error.URLError as exc:
            raise ValueError(f"anchor POST failed: {exc}") from exc
        record["anchor_method"] = "http"
        record["anchor_dest"] = dest_str
        record["http_status"] = status
        return record

    path = Path(dest_str)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(payload)
    record["anchor_method"] = "file"
    record["anchor_dest"] = str(path.resolve())
    return record
