"""Tests for cuda/vanity host-side crypto (no GPU required)."""

from __future__ import annotations

import subprocess
from pathlib import Path

VANITY_DIR = Path(__file__).resolve().parents[1] / "cuda" / "vanity"


def test_vanity_host_keccak_secp256k1():
    binary = VANITY_DIR / "vanity_evm_host_test"
    if not binary.exists():
        subprocess.run(["make", "-C", str(VANITY_DIR), "self-test-host"], check=True)
    out = subprocess.run([str(binary)], capture_output=True, text=True, check=True)
    assert "host test OK: 0x" in out.stdout
    # Known address for private key 0x01
    assert "7e5f4552091a69125d5dfcb7b8c2659029395bdf" in out.stdout.lower()
