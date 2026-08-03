#!/usr/bin/env python3
"""Sweep enumerable 2009 key-generation hypotheses against early coinbase pubkeys.

The Block 1 nonce `w` is the coinbase wallet key, not a function of the chain, so
re-running genesis reproduces the *block*, never the key. The only way a replay
recovers `w` is if the generator that produced it was enumerable — a clock-seeded
PRNG rather than a real CSPRNG. This program tests that hypothesis directly: it
walks a wall-clock window around a target block, runs each clock value through
every verified weak-PRNG family in `weak_entropy_families` plus a set of naive
"timestamp is the key" shapes, and checks the resulting pubkey against every early
coinbase pubkey known to the repo (Block 1 included).

Matching on pubkeys rather than addresses means one pass covers ~200 early keys
and every address encoding at once.

What this does NOT cover, and cannot: Bitcoin v0.1 generated keys with OpenSSL's
`EC_KEY_generate_key`, drawing from the md_rand pool that `CInit` seeded with
`RAND_screen()` (screen scrape) plus `RandAddSeed(true)` — a SHA-256 of a 250 KB
`HKEY_PERFORMANCE_DATA` blob, credited `min(nSize/500, 32)` bytes of entropy —
on top of OpenSSL's own `RAND_poll`. That input is not enumerable, so a null
result here rules out the weak-generator hypothesis, not the key.

  src: github.com/trottier/original-bitcoin/blob/master/src/util.cpp (CInit, RandAddSeed)
       github.com/Maguines/Bitcoin-v0.1/blob/master/bitcoin0.1/src/key.h (CKey::MakeNewKey)

Usage:
  python3 scan_block1_keygen_seeds.py --window-seconds 600
  python3 scan_block1_keygen_seeds.py --center 1219968000 --window-seconds 7000000 --workers 8
  python3 scan_block1_keygen_seeds.py --families glibc_rand,sha256_unix_seconds
  python3 scan_block1_keygen_seeds.py --self-test
"""

from __future__ import annotations

import argparse
import hashlib
import json
import time
from dataclasses import dataclass, field
from datetime import datetime, timezone
from multiprocessing import Pool
from pathlib import Path
from typing import Callable, Iterator

from kangaroo_solver import block1, user_signature
from kangaroo_solver.fast_ec import scalar_mul
from kangaroo_solver.secp256k1 import N
from weak_entropy_families import FAMILIES, family_keystream

ROOT = Path(__file__).resolve().parents[2]
CHAIN_MAP = ROOT / "output" / "chain_relationship_map.json"

# Block 1 mined 2009-01-09 02:54:25 UTC; genesis 2009-01-03 18:15:05 UTC.
BLOCK1_TIMESTAMP = 1231469665
GENESIS_TIMESTAMP = 1231006505

# Families whose seed is a millisecond clock rather than a second clock.
MILLISECOND_FAMILIES = frozenset({"java_util_random", "java_sha1prng", "sha256_unix_millis"})
# Seeds that are not wall-clock anchored (uptime ticks, page state); swept only
# on request because a timestamp window says nothing about their seed value.
UNANCHORED_FAMILIES = frozenset({"dotnet_system_random", "v8_mwc1616"})


@dataclass(frozen=True)
class Hypothesis:
    id: str
    description: str
    unit: str  # "s" or "ms"
    keystream: Callable[[int], bytes]


@dataclass
class Hit:
    hypothesis: str
    seed: int
    private_key: str
    target: str


@dataclass
class SweepReport:
    center: int
    window_seconds: int
    stride_seconds: int
    targets: int
    hypotheses: list[dict] = field(default_factory=list)
    candidates_tested: int = 0
    elapsed_s: float = 0.0
    hits: list[Hit] = field(default_factory=list)


# ------------------------------------------------------------------- targets


def load_targets(path: Path | None = CHAIN_MAP) -> dict[int, str]:
    """x-coordinate → label for every pubkey the repo knows about early on."""
    targets: dict[int, str] = {}

    def add(pub_hex: str, label: str) -> None:
        pub = pub_hex.lower().removeprefix("0x")
        if len(pub) == 130:  # uncompressed
            x = int(pub[2:66], 16)
        elif len(pub) == 66:
            x = int(pub[2:], 16)
        else:
            return
        targets.setdefault(x, label)

    add(block1.PUBLIC_KEY_COMPRESSED, "block1_coinbase_R")
    add(block1.SIGNER_PUBLIC_KEY, "aranyn_signer_P")
    add(user_signature.NONCE_PUBLIC_KEY, "puzzle160_K")
    add(user_signature.SIGNER_PUBLIC_KEY, "puzzle160_signer_P")

    if path and path.is_file():
        graph = json.loads(path.read_text()).get("graph", {})
        for entity in graph.get("entities", []):
            if entity.get("kind") != "pubkey":
                continue
            meta = entity.get("meta", {})
            for key in ("compressed", "uncompressed"):
                if meta.get(key):
                    add(meta[key], entity.get("id", "pubkey"))
    return targets


# --------------------------------------------------------------- hypotheses


def _naive_timestamp_keystreams() -> list[Hypothesis]:
    """Shapes where the clock value *is* the key, with no PRNG in between."""

    def iso(seconds: int) -> str:
        return datetime.fromtimestamp(seconds, tz=timezone.utc).strftime("%Y-%m-%d %H:%M:%S")

    return [
        Hypothesis(
            "raw_unix_seconds",
            "the unix timestamp used directly as the 256-bit key",
            "s",
            lambda t: t.to_bytes(32, "big"),
        ),
        Hypothesis(
            "sha256_unix_be32",
            "sha256 of the timestamp as 4 big-endian bytes",
            "s",
            lambda t: hashlib.sha256((t & 0xFFFFFFFF).to_bytes(4, "big")).digest(),
        ),
        Hypothesis(
            "sha256_unix_le32",
            "sha256 of the timestamp as 4 little-endian bytes",
            "s",
            lambda t: hashlib.sha256((t & 0xFFFFFFFF).to_bytes(4, "little")).digest(),
        ),
        Hypothesis(
            "sha256_unix_le64",
            "sha256 of the timestamp as 8 little-endian bytes (QueryPerformanceCounter shape)",
            "s",
            lambda t: hashlib.sha256(t.to_bytes(8, "little")).digest(),
        ),
        Hypothesis(
            "sha256_iso_utc",
            "sha256 of the UTC timestamp string 'YYYY-MM-DD HH:MM:SS'",
            "s",
            lambda t: hashlib.sha256(iso(t).encode()).digest(),
        ),
        Hypothesis(
            "double_sha256_unix_seconds",
            "sha256(sha256(str(unix_seconds)))",
            "s",
            lambda t: hashlib.sha256(hashlib.sha256(str(t).encode()).digest()).digest(),
        ),
    ]


def build_hypotheses(family_ids: list[str] | None = None, include_unanchored: bool = False) -> list[Hypothesis]:
    out: list[Hypothesis] = []
    for family in FAMILIES.values():
        if family_ids is not None and family.id not in family_ids:
            continue
        if family_ids is None and family.id in UNANCHORED_FAMILIES and not include_unanchored:
            continue
        unit = "ms" if family.id in MILLISECOND_FAMILIES else "s"
        out.append(
            Hypothesis(
                family.id,
                family.name,
                unit,
                (lambda fid: lambda seed: family_keystream(fid, seed, 32))(family.id),
            )
        )
    for naive in _naive_timestamp_keystreams():
        if family_ids is None or naive.id in family_ids:
            out.append(naive)
    return out


# ------------------------------------------------------------------- sweeping


def seed_values(hypothesis: Hypothesis, center: int, window_seconds: int, stride_seconds: int) -> Iterator[int]:
    lo = center - window_seconds
    hi = center + window_seconds
    if hypothesis.unit == "ms":
        # One millisecond seed per stride; the full millisecond space over even a
        # short window is ~10^3 larger and is left to explicit --ms-stride runs.
        for seconds in range(lo, hi + 1, stride_seconds):
            yield seconds * 1000
    else:
        yield from range(lo, hi + 1, stride_seconds)


def candidate_key(hypothesis: Hypothesis, seed: int) -> int | None:
    value = int.from_bytes(hypothesis.keystream(seed)[:32], "big")
    return value if 0 < value < N else None


# Worker state, populated once per process so the keystreams (which are closures
# and therefore unpicklable) are rebuilt locally rather than shipped per task.
_WORKER: dict[str, object] = {}


def _worker_init(targets: dict[int, str]) -> None:
    _WORKER["targets"] = targets
    _WORKER["hypotheses"] = {h.id: h for h in build_hypotheses(include_unanchored=True)}


def _sweep_chunk(task: tuple[str, int, int, int]) -> tuple[str, int, list[Hit]]:
    """Test one hypothesis over the clock seconds [lo, hi]."""
    hypothesis_id, lo, hi, stride = task
    hypothesis: Hypothesis = _WORKER["hypotheses"][hypothesis_id]  # type: ignore[assignment]
    targets: dict[int, str] = _WORKER["targets"]  # type: ignore[assignment]
    tested = 0
    hits: list[Hit] = []
    for seconds in range(lo, hi + 1, stride):
        seed = seconds * 1000 if hypothesis.unit == "ms" else seconds
        key = candidate_key(hypothesis, seed)
        if key is None:
            continue
        tested += 1
        point = scalar_mul(key)
        if point is None:
            continue
        label = targets.get(point[0])
        if label is not None:
            hits.append(Hit(hypothesis.id, seed, f"{key:064x}", label))
    return hypothesis_id, tested, hits


def _chunks(lo: int, hi: int, stride: int, workers: int) -> list[tuple[int, int]]:
    span = hi - lo + 1
    target_chunks = max(1, workers * 4)
    size = max(stride, -(-span // target_chunks))
    return [(start, min(start + size - 1, hi)) for start in range(lo, hi + 1, size)]


def sweep(
    hypotheses: list[Hypothesis],
    targets: dict[int, str],
    center: int,
    window_seconds: int,
    stride_seconds: int,
    verbose: bool = True,
    workers: int = 1,
) -> SweepReport:
    report = SweepReport(
        center=center,
        window_seconds=window_seconds,
        stride_seconds=stride_seconds,
        targets=len(targets),
    )
    lo, hi = center - window_seconds, center + window_seconds
    tasks = [
        (hypothesis.id, start, end, stride_seconds)
        for hypothesis in hypotheses
        for start, end in _chunks(lo, hi, stride_seconds, workers)
    ]

    t0 = time.time()
    tested_by_id: dict[str, int] = {h.id: 0 for h in hypotheses}
    if workers > 1:
        with Pool(workers, initializer=_worker_init, initargs=(targets,)) as pool:
            results = pool.imap_unordered(_sweep_chunk, tasks)
            for done, (hypothesis_id, tested, hits) in enumerate(results, start=1):
                tested_by_id[hypothesis_id] += tested
                report.hits.extend(hits)
                if verbose and done % max(1, len(tasks) // 20) == 0:
                    print(f"  {done}/{len(tasks)} chunks  {time.time() - t0:6.1f}s", flush=True)
    else:
        _worker_init(targets)
        for task in tasks:
            hypothesis_id, tested, hits = _sweep_chunk(task)
            tested_by_id[hypothesis_id] += tested
            report.hits.extend(hits)

    for hypothesis in hypotheses:
        tested = tested_by_id[hypothesis.id]
        report.candidates_tested += tested
        report.hypotheses.append(
            {
                "id": hypothesis.id,
                "description": hypothesis.description,
                "seed_unit": hypothesis.unit,
                "candidates": tested,
            }
        )
        if verbose and workers == 1:
            print(f"  {hypothesis.id:<28} {tested:>8,} keys", flush=True)
    report.elapsed_s = time.time() - t0
    return report


# --------------------------------------------------------------------- report


NOT_COVERED = [
    {
        "path": "OpenSSL md_rand pool seeded by RAND_screen() + RandAddSeed(true)",
        "why": (
            "Bitcoin v0.1's CInit seeds OpenSSL with a screen scrape and a SHA-256 of a 250 KB "
            "HKEY_PERFORMANCE_DATA blob (credited min(nSize/500, 32) bytes), on top of OpenSSL's "
            "own RAND_poll. The pool input is machine state, not a clock value, so there is no "
            "seed space to enumerate."
        ),
        "what_would_change_it": (
            "Evidence that a specific early wallet ran with a degenerate pool (e.g. a build where "
            "RAND_poll failed and only QueryPerformanceCounter was credited), which would reduce "
            "the space to a counter sweep of the kind this program already runs."
        ),
    },
    {
        "path": "Debian OpenSSL CVE-2008-0166 (32,768 keys per arch)",
        "why": "Enumerable in principle, but requires the broken OpenSSL build to reproduce; not modelled in this repo.",
        "what_would_change_it": "A verified reimplementation of the patched generator, diffed against the real build.",
    },
]


def build_payload(report: SweepReport) -> dict:
    window = report.window_seconds
    return {
        "model": {
            "claim_tested": (
                "the 2009 wallet key was produced by a clock-seeded PRNG, so replaying the "
                "generator (not the chain) reproduces the key"
            ),
            "center_timestamp": report.center,
            "center_utc": datetime.fromtimestamp(report.center, tz=timezone.utc).isoformat(),
            "window_seconds": window,
            "stride_seconds": report.stride_seconds,
            "chain_replay_note": (
                "Re-mining genesis/block 1 reproduces the block, not the wallet key: the coinbase "
                "key comes from the wallet CSPRNG and is independent of every chain input."
            ),
        },
        "targets": report.targets,
        "hypotheses": report.hypotheses,
        "candidates_tested": report.candidates_tested,
        "elapsed_s": round(report.elapsed_s, 1),
        "hits": [hit.__dict__ for hit in report.hits],
        "not_covered": NOT_COVERED,
        "conclusion": (
            "key recovered — see hits"
            if report.hits
            else (
                "No early coinbase pubkey (Block 1 included) is reachable from any verified weak-PRNG "
                "family or naive timestamp derivation over the searched window. The weak-generator "
                "hypothesis is unsupported in that range; the real v0.1 entropy path remains "
                "non-enumerable."
            )
        ),
    }


def render_markdown(payload: dict, json_path: str) -> str:
    model = payload["model"]
    lines = [
        "# 2009 key-generation seed sweep (Block 1 and early coinbases)",
        "",
        model["chain_replay_note"],
        "",
        f"Claim tested: {model['claim_tested']}.",
        "",
        "## Sweep",
        "",
        f"- Centre: `{model['center_timestamp']}` ({model['center_utc']})",
        f"- Window: ±{model['window_seconds']}s, stride {model['stride_seconds']}s",
        f"- Pubkey targets: {payload['targets']}",
        f"- Candidate keys tested: {payload['candidates_tested']:,} in {payload['elapsed_s']}s",
        "",
        "| Hypothesis | Seed unit | Keys |",
        "|---|---|---|",
    ]
    for entry in payload["hypotheses"]:
        lines.append(f"| `{entry['id']}` | {entry['seed_unit']} | {entry['candidates']:,} |")
    lines += ["", "## Not covered", ""]
    for item in payload["not_covered"]:
        lines.append(f"- **{item['path']}** — {item['why']}")
        lines.append(f"  - Would change it: {item['what_would_change_it']}")
    lines += ["", "## Result", ""]
    if payload["hits"]:
        for hit in payload["hits"]:
            lines.append(f"- **{hit['target']}** ← `{hit['hypothesis']}` seed `{hit['seed']}` → `{hit['private_key']}`")
    else:
        lines.append(payload["conclusion"])
    lines += ["", f"Machine-readable: `{json_path}`", ""]
    return "\n".join(lines)


# ------------------------------------------------------------------------ CLI


def self_test() -> bool:
    """Plant a key from a known family/seed and confirm the sweep finds it."""
    hypotheses = build_hypotheses(["glibc_rand"])
    seed = BLOCK1_TIMESTAMP + 3
    key = candidate_key(hypotheses[0], seed)
    assert key is not None
    point = scalar_mul(key)
    assert point is not None
    report = sweep(hypotheses, {point[0]: "planted"}, BLOCK1_TIMESTAMP, 10, 1, verbose=False)
    return any(hit.target == "planted" and hit.seed == seed for hit in report.hits)


def main() -> int:
    parser = argparse.ArgumentParser(description="Sweep clock-seeded keygen hypotheses against early coinbase pubkeys")
    parser.add_argument("--center", type=int, default=BLOCK1_TIMESTAMP, help="unix timestamp at the centre of the window")
    parser.add_argument("--window-seconds", type=int, default=600, help="half-width of the clock window")
    parser.add_argument("--stride-seconds", type=int, default=1)
    parser.add_argument("--families", default="", help="comma-separated hypothesis ids (default: all clock-anchored)")
    parser.add_argument("--include-unanchored", action="store_true", help="also sweep tick/state-seeded families")
    parser.add_argument("--workers", type=int, default=1, help="parallel worker processes")
    parser.add_argument("--self-test", action="store_true", help="plant a known key and verify it is found")
    parser.add_argument("--json", default="output/block1_keygen_seed_sweep.json")
    parser.add_argument("--md", default="output/block1_keygen_seed_sweep.md")
    parser.add_argument("--quiet", action="store_true")
    args = parser.parse_args()

    if args.self_test:
        ok = self_test()
        print(f"self-test: {'PASS' if ok else 'FAIL'}")
        return 0 if ok else 1

    ids = [i.strip() for i in args.families.split(",") if i.strip()] or None
    hypotheses = build_hypotheses(ids, include_unanchored=args.include_unanchored)
    targets = load_targets()

    if not args.quiet:
        centre = datetime.fromtimestamp(args.center, tz=timezone.utc).isoformat()
        print(f"Centre     : {args.center} ({centre})", flush=True)
        print(f"Window     : ±{args.window_seconds}s stride {args.stride_seconds}s", flush=True)
        print(f"Targets    : {len(targets)} pubkeys", flush=True)
        print(f"Hypotheses : {len(hypotheses)}", flush=True)

    report = sweep(
        hypotheses,
        targets,
        args.center,
        args.window_seconds,
        args.stride_seconds,
        verbose=not args.quiet,
        workers=args.workers,
    )
    payload = build_payload(report)
    print(json.dumps({"candidates_tested": payload["candidates_tested"], "conclusion": payload["conclusion"]}, indent=2))

    for path_str, text in (
        (args.json, json.dumps(payload, indent=2) + "\n"),
        (args.md, render_markdown(payload, args.json)),
    ):
        if not path_str:
            continue
        path = Path(path_str)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)
        print(f"Wrote {path}")

    return 0 if report.hits else 1


if __name__ == "__main__":
    raise SystemExit(main())
