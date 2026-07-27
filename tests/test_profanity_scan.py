from __future__ import annotations

import hashlib
import json
import subprocess
from pathlib import Path

import pytest

from weak_entropy_wallet import p2pkh_from_privkey

ROOT = Path(__file__).resolve().parents[1]
RUST = ROOT / "rust"
BIN = RUST / "target" / "release" / "profanity_scan"


def _binary() -> Path:
    if not BIN.exists():
        if not __import__("shutil").which("cargo"):
            pytest.skip("cargo unavailable")
        subprocess.run(["cargo", "build", "--release", "-p", "profanity_scan"], cwd=RUST, check=True)
    return BIN


def _verify() -> list[dict[str, str]]:
    output = subprocess.check_output([str(_binary()), "verify"], text=True)
    rows = []
    for line in output.splitlines():
        if line.startswith("seed="):
            rows.append(dict(part.split("=", 1) for part in line.split()))
    return rows


def test_verify_mt_vector_and_python_addresses():
    output = subprocess.check_output([str(_binary()), "verify"], text=True)
    assert "mt_10000=9981545732273789042" in output
    for row in _verify():
        assert row["p2pkh"] == p2pkh_from_privkey(bytes.fromhex(row["privkey_hex"]))


def test_plant_hit(tmp_path: Path):
    row = _verify()[0]
    priv = bytes.fromhex(row["privkey_hex"])
    pub = __import__("weak_entropy_wallet").priv_to_pub_compressed(priv)
    h160 = hashlib.new("ripemd160", hashlib.sha256(pub).digest()).digest()
    index = tmp_path / "loyce.h160"
    index.write_bytes(h160)
    hits = tmp_path / "hits.jsonl"
    subprocess.run(
        [str(_binary()), "--loyce", str(index), "--count", "3", "--threads", "1", "--out", str(hits)],
        check=True,
    )
    records = [json.loads(line) for line in hits.read_text().splitlines()]
    assert any(r["seed"] == 0 and r["offset"] == 0 and r["variant"] == "comp" for r in records)
