"""Hit verification: type collisions must not be reported as recoverable."""

from __future__ import annotations

import gzip
import json
import subprocess
import sys
from pathlib import Path

import verify_scan_hits as vsh

ROOT = Path(__file__).resolve().parents[1]

# hash160 of the compressed pubkey for k=17, and the three addresses it encodes to.
K17_H160 = "4f99bbf75707e44bc2afa65337dece914e817aac"
K17_P2PKH = "18FtYoEJipP5bCJnjgWdeeEbxSvozSjEUA"
K17_P2SH = "38wuULikGihTgN1DrnBE5GbY6yDXWwSTuv"
K17_P2WPKH = "bc1qf7vmha6hqljyhs405efn0hkwj98gz74v86kel2"


def test_candidate_addresses_cover_every_encoding() -> None:
    assert vsh.candidate_addresses(bytes.fromhex(K17_H160)) == {
        "p2pkh": K17_P2PKH,
        "p2sh": K17_P2SH,
        "p2wpkh": K17_P2WPKH,
    }


def _run(tmp_path: Path, dump_rows: list[tuple[str, int]], hit: dict) -> list[dict]:
    dump = tmp_path / "dump.tsv.gz"
    with gzip.open(dump, "wt") as handle:
        for address, balance in dump_rows:
            handle.write(f"{address}\t{balance}\n")
    hits = tmp_path / "hits.jsonl"
    hits.write_text(json.dumps(hit) + "\n")
    out = subprocess.run(
        [sys.executable, str(ROOT / "verify_scan_hits.py"), str(dump), str(hits), "--json"],
        capture_output=True,
        text=True,
        check=True,
        cwd=ROOT,
    )
    return [json.loads(line) for line in out.stdout.splitlines()]


def test_p2sh_script_hash_is_a_collision_not_a_key(tmp_path: Path) -> None:
    # The funded address is P2SH, so its 20 bytes are a redeem script hash that
    # merely coincides with hash160(pubkey). Knowing k=17 does not spend it.
    hit = {"k": 17, "variant": "comp", "hash160_hex": K17_H160, "address": K17_P2PKH}
    (row,) = _run(tmp_path, [(K17_P2SH, 10_000)], hit)
    assert row["status"] == "collision"
    assert row["funded_address"] == K17_P2SH
    assert row["balance_sat"] == 10_000


def test_p2pkh_and_p2wpkh_are_spendable_from_a_compressed_key(tmp_path: Path) -> None:
    hit = {"k": 17, "variant": "comp", "hash160_hex": K17_H160, "address": K17_P2PKH}
    for address in (K17_P2PKH, K17_P2WPKH):
        (row,) = _run(tmp_path, [(address, 4_200)], hit)
        assert row["status"] == "spendable"
        assert row["funded_address"] == address
        assert row["balance_sat"] == 4_200


def test_p2sh_p2wpkh_variant_is_spendable_against_a_p2sh_address(tmp_path: Path) -> None:
    hit = {"k": 17, "variant": "p2sh", "hash160_hex": K17_H160, "address": K17_P2SH}
    (row,) = _run(tmp_path, [(K17_P2SH, 7)], hit)
    assert row["status"] == "spendable"


def test_absent_hash160_reports_unfunded(tmp_path: Path) -> None:
    hit = {"k": 17, "variant": "comp", "hash160_hex": K17_H160, "address": K17_P2PKH}
    (row,) = _run(tmp_path, [("1BgGZ9tcN4rm9KBzDn7KprQz87SZ26SAMH", 1)], hit)
    assert row["status"] == "unfunded"
    assert row["balance_sat"] == 0
