"""Tests for cuda/vanity Bitcoin legacy (host-side, no GPU)."""

from __future__ import annotations

import subprocess
from pathlib import Path

VANITY_DIR = Path(__file__).resolve().parents[1] / "cuda" / "vanity"


def test_vanity_btc_host_p2pkh():
    binary = VANITY_DIR / "vanity_btc_host_test"
    if not binary.exists():
        subprocess.run(["make", "-C", str(VANITY_DIR), "self-test-host-btc"], check=True)
    out = subprocess.run([str(binary)], capture_output=True, text=True, check=True)
    assert "host test OK:" in out.stdout
    # private key 0x01 -> well-known P2PKH address
    assert "1BgGZ9tcN4rm9KBzDn7KprQz87SZ26SAMH" in out.stdout
