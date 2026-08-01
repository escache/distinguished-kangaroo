from __future__ import annotations

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_prestige_target_index_hash160(tmp_path: Path) -> None:
    out = tmp_path / "prestige.h160"
    subprocess.run(
        [sys.executable, str(ROOT / "scripts" / "build_target_index.py"), "1Prestige1zSYorBdz94KA2UbJW3hYLTn4", "-o", str(out)],
        check=True,
        capture_output=True,
        text=True,
    )
    assert out.read_bytes() == bytes.fromhex("fab6c492ff6de8e5080faa86847e3374dcf042ce")
