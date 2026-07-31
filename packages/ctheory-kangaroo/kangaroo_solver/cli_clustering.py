"""
Extended CLI fingerprint clustering: solved puzzle corpus + coinbase OSINT.

Tier II: audit / clustering only — no search narrowing from pubkey-side metadata.
"""

from __future__ import annotations

import json
import statistics
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Iterator

from .ctheory import TRAILING_138, decompose_full
from .puzzle_db import load_puzzles
from .set_bits import CliFingerprint, cli_fingerprint, hamming_int, iter_solved_rows

DEFAULT_EARLY_SPENT = Path("output/early_50btc_spent_scan.json")
DEFAULT_RECOVERABLE = Path("output/recoverable_bitcoin_scan.json")
DEFAULT_RANGE_SCAN = Path("output/range_applicability_scan.json")


@dataclass(frozen=True)
class PuzzleClusterRow:
    n: int
    fingerprint: tuple[int, ...]
    g3: int
    c1: int
    c2: int
    r2: int
    trail_hamming: int


@dataclass(frozen=True)
class CoinbaseOsintRow:
    block: int
    pubkey: str
    p2pkh_address: str | None
    spent_tx_block: int | None
    consolidation_ids: tuple[str, ...]
    nearest_puzzle_n: int | None
    puzzle_distance: int | None
    x_hamming_trailing: int | None
    cli_fp_available: bool


def _pubkey_x_int(pubkey_hex: str) -> int:
    pub = pubkey_hex.lower().removeprefix("0x")
    if len(pub) < 66:
        raise ValueError(f"invalid compressed pubkey: {pubkey_hex!r}")
    return int(pub[2:], 16)


def _nearest_solved_puzzle(block: int) -> tuple[int | None, int | None]:
    solved = [p.number for p in load_puzzles() if p.solved and p.private_key]
    if not solved:
        return None, None
    nearest = min(solved, key=lambda n: abs(n - block))
    return nearest, abs(nearest - block)


def _load_json(path: Path) -> dict[str, Any] | None:
    if not path.is_file():
        return None
    return json.loads(path.read_text())


def iter_puzzle_cluster_rows(*, min_n: int = 1) -> Iterator[PuzzleClusterRow]:
    for r in iter_solved_rows(min_n=min_n):
        fp = r["fingerprint"]
        yield PuzzleClusterRow(
            n=r["n"],
            fingerprint=fp.as_tuple(),
            g3=fp.g3,
            c1=fp.c1,
            c2=fp.c2,
            r2=decompose_full(r["k"]).r2,
            trail_hamming=r["trail_hamming"],
        )


def cluster_puzzle_by_fields(
    rows: list[PuzzleClusterRow],
    fields: tuple[str, ...],
) -> dict[str, list[int]]:
    """Group puzzle numbers by selected fingerprint fields."""
    buckets: dict[str, list[int]] = defaultdict(list)
    for row in rows:
        parts: list[str] = []
        for f in fields:
            val = getattr(row, f)
            parts.append(f"{f}={val}")
        buckets[",".join(parts)].append(row.n)
    return dict(buckets)


def load_consolidations(path: Path = DEFAULT_RECOVERABLE) -> list[dict[str, Any]]:
    data = _load_json(path)
    if not data:
        return []
    return list(data.get("consolidations") or [])


def consolidation_index(consolidations: list[dict[str, Any]]) -> dict[int, list[str]]:
    """Map mined block → consolidation txids."""
    out: dict[int, list[str]] = defaultdict(list)
    for c in consolidations:
        txid = str(c.get("txid", ""))
        for block in c.get("mined_blocks") or []:
            out[int(block)].append(txid)
    return dict(out)


def _pubkey_lookup_from_range_scan(path: Path = DEFAULT_RANGE_SCAN) -> dict[int, dict[str, str]]:
    """Fallback when early_50btc_spent_scan.json lacks extracted pubkeys."""
    data = _load_json(path)
    if not data:
        return {}
    out: dict[int, dict[str, str]] = {}
    for t in data.get("all_targets") or []:
        label = str(t.get("label", ""))
        if not label.startswith("spent_coinbase_block_"):
            continue
        try:
            block = int(label.rsplit("_", 1)[-1])
        except ValueError:
            continue
        pub = t.get("pubkey")
        if pub:
            out[block] = {
                "pubkey": pub,
                "address": t.get("address") or "",
            }
    return out


def iter_coinbase_osint(
    *,
    spent_path: Path = DEFAULT_EARLY_SPENT,
    recoverable_path: Path = DEFAULT_RECOVERABLE,
    range_scan_path: Path = DEFAULT_RANGE_SCAN,
) -> Iterator[CoinbaseOsintRow]:
    data = _load_json(spent_path)
    if not data:
        return
    cons = load_consolidations(recoverable_path)
    cidx = consolidation_index(cons)
    pub_fallback = _pubkey_lookup_from_range_scan(range_scan_path)

    for entry in data.get("spent") or []:
        block = int(entry["block"])
        pub = entry.get("pubkey_compressed") or ""
        addr = entry.get("p2pkh_address")
        if not pub:
            fb = pub_fallback.get(block)
            if fb:
                pub = fb["pubkey"]
                addr = addr or fb.get("address")
        if not pub:
            continue
        nearest, dist = _nearest_solved_puzzle(block)
        spent_block = None
        st = entry.get("spent_status") or {}
        if st.get("block_height") is not None:
            spent_block = int(st["block_height"])
        elif entry.get("spend_block_height") is not None:
            spent_block = int(entry["spend_block_height"])
        x_ham = None
        try:
            x = _pubkey_x_int(pub)
            # Pubkey x vs TRAILING scalar is not apples-to-apples; keep for audit only.
            x_ham = hamming_int(x, TRAILING_138)
        except ValueError:
            pass
        yield CoinbaseOsintRow(
            block=block,
            pubkey=pub,
            p2pkh_address=addr,
            spent_tx_block=spent_block,
            consolidation_ids=tuple(sorted(set(cidx.get(block, [])))),
            nearest_puzzle_n=nearest,
            puzzle_distance=dist,
            x_hamming_trailing=x_ham,
            cli_fp_available=False,
        )


def link_consolidations_to_puzzle_clusters(
    puzzle_rows: list[PuzzleClusterRow],
    coinbase_rows: list[CoinbaseOsintRow],
    *,
    puzzle_proximity: int = 10,
) -> list[dict[str, Any]]:
    """
    Tier II OSINT links: consolidation groups whose mined blocks sit near solved puzzle N
    with matching (g3, c1) on the nearest puzzle key.
    """
    by_n = {r.n: r for r in puzzle_rows}
    links: list[dict[str, Any]] = []
    seen: set[tuple[str, int]] = set()

    for cb in coinbase_rows:
        if cb.nearest_puzzle_n is None or cb.puzzle_distance is None:
            continue
        if cb.puzzle_distance > puzzle_proximity:
            continue
        puzzle = by_n.get(cb.nearest_puzzle_n)
        if puzzle is None:
            continue
        for txid in cb.consolidation_ids or ("solo",):
            key = (txid, cb.block)
            if key in seen:
                continue
            seen.add(key)
            links.append({
                "coinbase_block": cb.block,
                "consolidation_txid": txid if txid != "solo" else None,
                "nearest_puzzle_n": cb.nearest_puzzle_n,
                "puzzle_distance": cb.puzzle_distance,
                "puzzle_g3": puzzle.g3,
                "puzzle_c1": puzzle.c1,
                "puzzle_c2": puzzle.c2,
                "pubkey_prefix": cb.pubkey[:18],
                "tier": "II",
                "note": "block proximity + consolidation OSINT; not CLI_fp match (no coinbase k)",
            })
    return links


def summarize_extended_clustering(
    *,
    min_n: int = 67,
    spent_path: Path = DEFAULT_EARLY_SPENT,
    recoverable_path: Path = DEFAULT_RECOVERABLE,
    puzzle_proximity: int = 10,
) -> dict[str, Any]:
    puzzle_all = list(iter_puzzle_cluster_rows(min_n=1))
    puzzle_loo = list(iter_puzzle_cluster_rows(min_n=min_n))
    coinbase = list(iter_coinbase_osint(
        spent_path=spent_path, recoverable_path=recoverable_path,
    ))

    g3_c1 = cluster_puzzle_by_fields(puzzle_all, ("g3", "c1"))
    g3_only = cluster_puzzle_by_fields(puzzle_all, ("g3",))
    full_fp: dict[tuple[int, ...], list[int]] = defaultdict(list)
    for r in puzzle_all:
        full_fp[r.fingerprint].append(r.n)

    consolidations = load_consolidations(recoverable_path)
    cons_blocks = {
        b for c in consolidations for b in (c.get("mined_blocks") or [])
    }
    coinbase_in_cons = [cb for cb in coinbase if cb.consolidation_ids]

    links = link_consolidations_to_puzzle_clusters(
        puzzle_all, coinbase, puzzle_proximity=puzzle_proximity,
    )

    prox_counts = [cb.puzzle_distance for cb in coinbase if cb.puzzle_distance is not None]

    return {
        "min_n": min_n,
        "puzzle_corpus": {
            "count": len(puzzle_all),
            "unique_full_fingerprints": len(full_fp),
            "clusters_g3": {k: v for k, v in sorted(g3_only.items())},
            "clusters_g3_c1": {k: v for k, v in sorted(g3_c1.items())},
            "loo_tier_count": len(puzzle_loo),
        },
        "coinbase_osint": {
            "spent_with_pubkey": len(coinbase),
            "in_consolidation_tx": len(coinbase_in_cons),
            "consolidation_tx_count": len(consolidations),
            "consolidation_blocks_unique": len(cons_blocks),
            "mean_puzzle_block_distance": round(statistics.mean(prox_counts), 1) if prox_counts else None,
            "within_proximity": sum(
                1 for d in prox_counts if d is not None and d <= puzzle_proximity
            ),
        },
        "osint_links": links,
        "verdicts": {
            "cli_fp_on_coinbase_without_k": "unavailable",
            "consolidation_osint": "Tier II metadata",
            "puzzle_proximity_links": len(links),
            "narrowing_from_osint": "falsified",
        },
    }


def fingerprint_row_dict(fp: CliFingerprint) -> dict[str, Any]:
    return {
        "n": fp.n,
        "tuple": list(fp.as_tuple()),
        "g3": fp.g3,
        "c1": fp.c1,
        "c2": fp.c2,
        "pop_d1": fp.pop_d1,
        "mask_lo16": fp.mask_lo16,
    }
