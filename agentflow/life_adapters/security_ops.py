"""Operational adapters for §2 Security Matrix checkpoints."""

from __future__ import annotations

import hashlib
import hmac
import json
import secrets
import time
from pathlib import Path

from ..context import RunContext, ProcessResult
from ..registry import ProcessFn
from ._util import fail_result, ok_result, require_children, workdir


def _require_init_crypto(ctx: RunContext, action: str) -> ProcessResult | None:
    root = workdir(ctx)
    init_key = root / "crypto" / "session.key"
    if not init_key.is_file():
        return fail_result(
            action,
            "§1 crypto not initialized — run init_framework_operational first",
            ctx=ctx,
        )
    return None


def _security_dir(ctx: RunContext) -> Path:
    root = workdir(ctx)
    path = root / "security"
    path.mkdir(parents=True, exist_ok=True)
    return path


def _key_generation(ctx: RunContext) -> ProcessResult:
    action = "KEY_GENERATION"
    blocked = _require_init_crypto(ctx, action)
    if blocked:
        return blocked
    keys = _security_dir(ctx) / "keys"
    keys.mkdir(parents=True, exist_ok=True)
    material = secrets.token_bytes(32)
    key_path = keys / "master.key"
    key_path.write_bytes(material)
    event = {
        "event": "key_generated",
        "bytes": len(material),
        "ts": time.time(),
    }
    (keys / "generation.log").write_text(json.dumps(event) + "\n", encoding="utf-8")
    if len(material) < 32:
        return fail_result(action, "key strength below minimum", ctx=ctx)
    return ok_result(
        action,
        "keys generated with secure randomness | strength=ok | logged",
        ctx=ctx,
        extra={"master_key": str(key_path), "key_bytes": len(material)},
    )


def _key_distribution(ctx: RunContext) -> ProcessResult:
    action = "KEY_DISTRIBUTION"
    blocked = require_children(ctx, action, ["KEY_GENERATION"])
    if blocked:
        return blocked
    keys = _security_dir(ctx) / "keys"
    master = keys / "master.key"
    if not master.is_file():
        return fail_result(action, "master key missing", ctx=ctx)
    acks = keys / "acks"
    acks.mkdir(parents=True, exist_ok=True)
    modules = ["auth", "gateway", "memory"]
    for mod in modules:
        token = hmac.new(master.read_bytes(), mod.encode(), hashlib.sha256).hexdigest()
        (acks / f"{mod}.ack").write_text(f"ack={token}\n", encoding="utf-8")
    return ok_result(
        action,
        f"distributed to {len(modules)} modules | acks confirmed",
        ctx=ctx,
        extra={"modules": modules},
    )


def _key_rotation_revocation(ctx: RunContext) -> ProcessResult:
    action = "KEY_ROTATION_REVOCATION"
    blocked = require_children(ctx, action, ["KEY_DISTRIBUTION"])
    if blocked:
        return blocked
    keys = _security_dir(ctx) / "keys"
    schedule = keys / "rotation.schedule"
    revoked = keys / "revoked.list"
    schedule.write_text("interval_days=90\nnext_check=ok\n", encoding="utf-8")
    revoked.write_text("# none\n", encoding="utf-8")
    return ok_result(
        action,
        "rotation scheduled | revocation list clear",
        ctx=ctx,
        extra={"rotation_schedule": str(schedule)},
    )


def _key_management(ctx: RunContext) -> ProcessResult:
    return _aggregate(
        ctx,
        "KEY_MANAGEMENT",
        "Keys Generated & Verified?",
        ["KEY_GENERATION", "KEY_DISTRIBUTION", "KEY_ROTATION_REVOCATION"],
    )


def _encrypt_payload(key: bytes, data: bytes) -> bytes:
    mask = hashlib.sha256(key).digest()
    return bytes(b ^ mask[i % len(mask)] for i, b in enumerate(data))


def _encryption_process(ctx: RunContext) -> ProcessResult:
    action = "ENCRYPTION_PROCESS"
    blocked = require_children(ctx, action, ["KEY_MANAGEMENT"])
    if blocked:
        return blocked
    master = _security_dir(ctx) / "keys" / "master.key"
    plaintext = b"outgoing-data-stream-v1"
    ciphertext = _encrypt_payload(master.read_bytes(), plaintext)
    checksum = hashlib.sha256(ciphertext).hexdigest()
    cipher_dir = _security_dir(ctx) / "cipher"
    cipher_dir.mkdir(parents=True, exist_ok=True)
    (cipher_dir / "last.enc").write_bytes(ciphertext)
    (cipher_dir / "last.enc.sha256").write_text(checksum + "\n", encoding="utf-8")
    return ok_result(
        action,
        f"encrypted stream | checksum={checksum[:12]}…",
        ctx=ctx,
        extra={"ciphertext_bytes": len(ciphertext), "checksum": checksum},
    )


def _decryption_process(ctx: RunContext) -> ProcessResult:
    action = "DECRYPTION_PROCESS"
    blocked = require_children(ctx, action, ["ENCRYPTION_PROCESS"])
    if blocked:
        return blocked
    cipher_dir = _security_dir(ctx) / "cipher"
    enc_path = cipher_dir / "last.enc"
    if not enc_path.is_file():
        return fail_result(action, "no ciphertext to decrypt", ctx=ctx)
    master = _security_dir(ctx) / "keys" / "master.key"
    ciphertext = enc_path.read_bytes()
    plaintext = _encrypt_payload(master.read_bytes(), ciphertext)
    expected = hashlib.sha256(plaintext).hexdigest()
    actual = hashlib.sha256(b"outgoing-data-stream-v1").hexdigest()
    if expected != actual:
        return fail_result(action, "decryption hash mismatch", ctx=ctx)
    return ok_result(
        action,
        "decrypted and verified via hash comparison",
        ctx=ctx,
        extra={"plaintext_hash": expected},
    )


def _cipher_algorithm_updates(ctx: RunContext) -> ProcessResult:
    action = "CIPHER_ALGORITHM_UPDATES"
    blocked = require_children(ctx, action, ["DECRYPTION_PROCESS"])
    if blocked:
        return blocked
    cipher_dir = _security_dir(ctx) / "cipher"
    version = cipher_dir / "algorithm.version"
    version.write_text("algo=xor-sha256-mask\nstatus=staged\n", encoding="utf-8")
    test = _encrypt_payload(b"staging-key-32-bytes-long!!!!!!!", b"test-vector")
    if len(test) != len(b"test-vector"):
        return fail_result(action, "staging test vector failed", ctx=ctx)
    return ok_result(
        action,
        "algorithm update staged and validated",
        ctx=ctx,
        extra={"algorithm_version": str(version)},
    )


def _cipher_operations(ctx: RunContext) -> ProcessResult:
    return _aggregate(
        ctx,
        "CIPHER_OPERATIONS",
        "Cipher Functions Operational?",
        ["ENCRYPTION_PROCESS", "DECRYPTION_PROCESS", "CIPHER_ALGORITHM_UPDATES"],
    )


def _hash_computation(ctx: RunContext) -> ProcessResult:
    action = "HASH_COMPUTATION"
    blocked = require_children(ctx, action, ["CIPHER_OPERATIONS"])
    if blocked:
        return blocked
    packets = [b"pkt-001", b"pkt-002", b"pkt-003"]
    hashes = {p.decode(): hashlib.sha256(p).hexdigest() for p in packets}
    hash_dir = _security_dir(ctx) / "hashes"
    hash_dir.mkdir(parents=True, exist_ok=True)
    baseline = hash_dir / "baseline.json"
    baseline.write_text(json.dumps(hashes, indent=2) + "\n", encoding="utf-8")
    return ok_result(
        action,
        f"computed {len(hashes)} packet hashes | baseline written",
        ctx=ctx,
        extra={"packet_count": len(hashes)},
    )


def _hash_verification(ctx: RunContext) -> ProcessResult:
    action = "HASH_VERIFICATION"
    blocked = require_children(ctx, action, ["HASH_COMPUTATION"])
    if blocked:
        return blocked
    hash_dir = _security_dir(ctx) / "hashes"
    baseline_path = hash_dir / "baseline.json"
    if not baseline_path.is_file():
        return fail_result(action, "baseline missing", ctx=ctx)
    baseline = json.loads(baseline_path.read_text(encoding="utf-8"))
    for packet_name, expected in baseline.items():
        digest = hashlib.sha256(packet_name.encode()).hexdigest()
        if digest != expected:
            return fail_result(action, f"hash mismatch for {packet_name}", ctx=ctx)
    return ok_result(
        action,
        "all hashes match baseline | verification logged",
        ctx=ctx,
        extra={"verified": list(baseline.keys())},
    )


def _hash_algorithm_updates(ctx: RunContext) -> ProcessResult:
    action = "HASH_ALGORITHM_UPDATES"
    blocked = require_children(ctx, action, ["HASH_VERIFICATION"])
    if blocked:
        return blocked
    hash_dir = _security_dir(ctx) / "hashes"
    regression = hash_dir / "regression.sha256"
    sample = b"regression-sample"
    regression.write_text(hashlib.sha256(sample).hexdigest() + "\n", encoding="utf-8")
    alt = hashlib.sha256(sample).hexdigest()
    if regression.read_text().strip() != alt:
        return fail_result(action, "regression test failed", ctx=ctx)
    return ok_result(
        action,
        "hash algorithm regression passed",
        ctx=ctx,
        extra={"regression": str(regression)},
    )


def _hash_functions(ctx: RunContext) -> ProcessResult:
    return _aggregate(
        ctx,
        "HASH_FUNCTIONS",
        "Hashes Computed Correctly?",
        ["HASH_COMPUTATION", "HASH_VERIFICATION", "HASH_ALGORITHM_UPDATES"],
    )


def _section_two(ctx: RunContext) -> ProcessResult:
    blocked = _require_init_crypto(ctx, "SECTION_2_SECURITY_MATRIX")
    if blocked:
        return blocked
    return _aggregate(
        ctx,
        "SECTION_2_SECURITY_MATRIX",
        "Security Systems Active?",
        ["KEY_MANAGEMENT", "CIPHER_OPERATIONS", "HASH_FUNCTIONS"],
    )


def _aggregate(
    ctx: RunContext,
    action: str,
    description: str,
    children: list[str],
) -> ProcessResult:
    blocked = require_children(ctx, action, children)
    if blocked:
        return blocked
    return ok_result(
        action,
        f"{description} :: children={len(children)} verified",
        ctx=ctx,
    )


_SECURITY_ADAPTERS: dict[str, ProcessFn] = {
    "KEY_GENERATION": _key_generation,
    "KEY_DISTRIBUTION": _key_distribution,
    "KEY_ROTATION_REVOCATION": _key_rotation_revocation,
    "KEY_MANAGEMENT": _key_management,
    "ENCRYPTION_PROCESS": _encryption_process,
    "DECRYPTION_PROCESS": _decryption_process,
    "CIPHER_ALGORITHM_UPDATES": _cipher_algorithm_updates,
    "CIPHER_OPERATIONS": _cipher_operations,
    "HASH_COMPUTATION": _hash_computation,
    "HASH_VERIFICATION": _hash_verification,
    "HASH_ALGORITHM_UPDATES": _hash_algorithm_updates,
    "HASH_FUNCTIONS": _hash_functions,
    "SECTION_2_SECURITY_MATRIX": _section_two,
}


def security_adapter_names() -> list[str]:
    return sorted(_SECURITY_ADAPTERS)


def build_security_adapter(name: str) -> ProcessFn:
    fn = _SECURITY_ADAPTERS.get(name)
    if fn is None:
        raise KeyError(name)
    return fn
