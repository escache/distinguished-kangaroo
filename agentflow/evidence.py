"""Signed evidence bundles for compliance export."""

from __future__ import annotations

import hashlib
import hmac
import json
import os
import zipfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


def _bundle_manifest(run: dict[str, Any], policy: dict[str, Any] | None = None) -> dict[str, Any]:
    return {
        "generated_at": datetime.now(tz=timezone.utc).isoformat(),
        "run_id": run.get("id"),
        "runbook": run.get("runbook"),
        "run_type": run.get("run_type", "runbook"),
        "status": run.get("status"),
        "integrity": run.get("integrity"),
        "policy": policy,
        "step_count": len(run.get("steps", [])),
    }


def sign_payload(payload: bytes, secret: str) -> str:
    return hmac.new(secret.encode("utf-8"), payload, hashlib.sha256).hexdigest()


def export_evidence_bundle(
    run: dict[str, Any],
    dest: str | Path,
    *,
    policy: dict[str, Any] | None = None,
    policy_decisions: list[dict[str, Any]] | None = None,
    signing_key: str | None = None,
) -> str:
    """Write a zip evidence bundle for one run. Returns the output path."""
    dest = Path(dest)
    if dest.suffix != ".zip":
        dest = dest.with_suffix(".zip")

    manifest = _bundle_manifest(run, policy)
    run_json = json.dumps(run, indent=2, sort_keys=True).encode("utf-8")
    manifest_json = json.dumps(manifest, indent=2, sort_keys=True).encode("utf-8")
    policy_json = json.dumps(
        {"policy": policy, "decisions": policy_decisions or []},
        indent=2,
        sort_keys=True,
    ).encode("utf-8")

    key = signing_key or os.environ.get("AGENTFLOW_SIGNING_KEY", "")
    signature = sign_payload(run_json + manifest_json + policy_json, key) if key else ""

    with zipfile.ZipFile(dest, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("run.json", run_json)
        zf.writestr("manifest.json", manifest_json)
        zf.writestr("policy.json", policy_json)
        if signature:
            zf.writestr(
                "signature.txt",
                f"algorithm=hmac-sha256\nsignature={signature}\n",
            )
    return str(dest)
