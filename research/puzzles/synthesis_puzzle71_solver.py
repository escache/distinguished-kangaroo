#!/usr/bin/env python3
"""Full synthesis transformation solver for Bitcoin puzzle #71 (user-provided)."""

from __future__ import annotations

import argparse
import hashlib
import os
import time
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path
from typing import Iterator, List, Optional

import ecdsa

TARGET_ADDRESS = "1PWo3JeB9jrGwfHDNpdGK54CRas7fsVzXU"
START = 1 << 70
END = (1 << 71) - 1
SPACE = END - START + 1
TRAILING_138 = 0x677C41C59A37363851BBA21A2DB1A8EB95
LOW71_ANCHOR = TRAILING_138 & ((1 << 71) - 1)
DEFAULT_PRIVS = Path(__file__).resolve().parent / "output" / "known_privs.txt"


def load_known_privs(path: str | Path) -> List[int]:
    known: list[int] = []
    p = Path(path)
    if not p.exists() or p.stat().st_size == 0:
        print(f"[!] Warning: {p} missing or empty. Using empty bias list.")
        return known
    for line in p.read_text().splitlines():
        line = line.strip()
        if line:
            known.append(int(line, 16))
    print(f"[+] Loaded {len(known)} known solved private keys for bias modeling.")
    return known


def build_unused_per_pos(known_privs: List[int], num_bytes: int = 9) -> List[List[int]]:
    all_bytes = set(range(256))
    unused: list[list[int]] = []
    for pos in range(num_bytes):
        used = {(k >> (pos * 8)) & 0xFF for k in known_privs}
        unused.append(sorted(all_bytes - used))
    avg = sum(len(u) for u in unused) / len(unused)
    print(f"[+] Built unused-byte lists per position (avg {avg:.1f} unused bytes/pos).")
    return unused


def base58_encode(v: bytes) -> str:
    alphabet = "123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz"
    n = int.from_bytes(v, "big")
    result = ""
    while n > 0:
        n, r = divmod(n, 58)
        result = alphabet[r] + result
    pad = 0
    for b in v:
        if b == 0:
            pad += 1
        else:
            break
    return alphabet[0] * pad + result


def priv_to_address(priv: int) -> str:
    sk = ecdsa.SigningKey.from_secret_exponent(priv, curve=ecdsa.SECP256k1)
    pub = sk.verifying_key.to_string("compressed")
    h160 = hashlib.new("ripemd160", hashlib.sha256(pub).digest()).digest()
    versioned = b"\x00" + h160
    checksum = hashlib.sha256(hashlib.sha256(versioned).digest()).digest()[:4]
    return base58_encode(versioned + checksum)


def clamp_range(candidate: int) -> int:
    if candidate < START:
        candidate |= START
    if candidate > END:
        candidate &= END
    return candidate


def hybrid_orbit_candidate(
    orbit_id: int, combo_idx: int, unused: List[List[int]], orbit_offset: int = 0
) -> Optional[int]:
    oid = orbit_id + orbit_offset
    candidate = 0
    for i in range(9):
        if not unused[i]:
            return None
        weight = (oid % 17) + 1
        idx = (combo_idx * weight + i * oid) % len(unused[i])
        byte_val = unused[i][idx]
        candidate |= byte_val << (i * 8)
    candidate |= START
    if candidate > END:
        return None
    return candidate


def neutron_capture_step(candidate: int, step_idx: int, unused: List[List[int]], orbit_id: int) -> int:
    pos = step_idx % 9
    if unused[pos]:
        add_val = unused[pos][(orbit_id + step_idx) % len(unused[pos])]
        candidate = (candidate + (add_val << (pos * 8))) & ((1 << 72) - 1)
    return ((candidate << 1) | (candidate >> 71)) & ((1 << 72) - 1)


def beta_decay_step(candidate: int, step_idx: int, unused: List[List[int]], orbit_id: int) -> int:
    pos = (step_idx + 3) % 9
    if unused[pos]:
        flip_val = unused[pos][(orbit_id * 3 + step_idx) % len(unused[pos])]
        candidate ^= flip_val << (pos * 8)
    return (candidate ^ (orbit_id << (step_idx % 8))) & ((1 << 72) - 1)


def catalyst_stabilizer_step(candidate: int, step_idx: int, unused: List[List[int]], orbit_id: int) -> int:
    weight = (orbit_id % 5) + 1
    for w in range(weight):
        pos = (step_idx + w) % 9
        if unused[pos]:
            stab_val = unused[pos][(orbit_id + step_idx + w) % len(unused[pos])]
            candidate = (candidate + (stab_val << (pos * 4))) & ((1 << 72) - 1)
    return candidate


def moderator_step(candidate: int, step_idx: int, unused: List[List[int]], orbit_id: int) -> int:
    mod_val = (orbit_id * 17 + step_idx) % 256
    candidate = (candidate % (mod_val + 1) + candidate) & ((1 << 72) - 1)
    pos = step_idx % 9
    if unused[pos]:
        mod_byte = unused[pos][(orbit_id + step_idx) % len(unused[pos])]
        mask = 0xFF << (pos * 8)
        candidate = (candidate & ~mask) | (mod_byte << (pos * 8))
    return candidate


SYNTHESIS_STEPS = [
    neutron_capture_step,
    beta_decay_step,
    catalyst_stabilizer_step,
    moderator_step,
    neutron_capture_step,
    beta_decay_step,
]


def apply_synthesis_transformation(
    base_candidate: int, unused: List[List[int]], orbit_id: int, num_steps: int = 6
) -> int:
    candidate = base_candidate
    for i in range(min(num_steps, len(SYNTHESIS_STEPS))):
        candidate = SYNTHESIS_STEPS[i](candidate, i, unused, orbit_id)
        candidate = clamp_range(candidate)
    return candidate


def score_candidate(candidate: int, unused: List[List[int]], orbit_id: int) -> float:
    score = sum(
        1 for pos in range(9) if ((candidate >> (pos * 8)) & 0xFF) in unused[pos]
    )
    score += (orbit_id % 17) * 0.6
    return score


def iter_orbit_synthesis(
    unused: List[List[int]],
    max_orbits: int,
    combos_per_orbit: int,
    orbit_offset: int = 0,
    limit: Optional[int] = None,
) -> Iterator[tuple[int, int, float]]:
    produced = 0
    for orbit_id in range(max_orbits):
        for combo_idx in range(combos_per_orbit):
            base = hybrid_orbit_candidate(orbit_id, combo_idx, unused, orbit_offset)
            if base is None:
                continue
            candidate = apply_synthesis_transformation(base, unused, orbit_id + orbit_offset)
            sc = score_candidate(candidate, unused, orbit_id + orbit_offset)
            yield candidate, orbit_id + orbit_offset, sc
            produced += 1
            if limit is not None and produced >= limit:
                return


def iter_anchor_walk(
    unused: List[List[int]],
    anchor: int,
    span: int,
    stride: int,
    orbit_mod: int = 4096,
) -> Iterator[tuple[int, int, float]]:
    lo = max(START, anchor - span)
    hi = min(END, anchor + span)
    orbit_id = 0
    val = lo
    while val <= hi:
        candidate = apply_synthesis_transformation(val, unused, orbit_id % orbit_mod)
        sc = score_candidate(candidate, unused, orbit_id % orbit_mod)
        yield candidate, orbit_id % orbit_mod, sc
        orbit_id += 1
        val += stride


def iter_anchor_xor_mix(
    unused: List[List[int]],
    anchor: int,
    count: int,
    seed_offset: int = 0,
) -> Iterator[tuple[int, int, float]]:
    for i in range(count):
        orbit_id = seed_offset + i
        mix = 0
        for pos in range(9):
            if unused[pos]:
                b = unused[pos][(orbit_id + pos * 11) % len(unused[pos])]
                mix |= b << (pos * 8)
        candidate = clamp_range(anchor ^ mix)
        candidate = apply_synthesis_transformation(candidate, unused, orbit_id)
        sc = score_candidate(candidate, unused, orbit_id)
        yield candidate, orbit_id, sc


def iter_known_priv_mix(
    known_privs: List[int],
    unused: List[List[int]],
    count: int,
    seed_offset: int = 0,
) -> Iterator[tuple[int, int, float]]:
    if not known_privs:
        return
    for i in range(count):
        orbit_id = seed_offset + i
        kp = known_privs[orbit_id % len(known_privs)]
        base = clamp_range((LOW71_ANCHOR + kp + orbit_id) ^ (kp >> 3))
        candidate = apply_synthesis_transformation(base, unused, orbit_id)
        sc = score_candidate(candidate, unused, orbit_id)
        yield candidate, orbit_id, sc


def _verify_batch(candidates: List[int]) -> Optional[tuple[int, str]]:
    for priv in candidates:
        if priv_to_address(priv) == TARGET_ADDRESS:
            return priv, TARGET_ADDRESS
    return None


def run_search(
    known_privs: List[int],
    strategies: List[str],
    num_samples: int = 200_000,
    max_orbits: int = 1024,
    combos_per_orbit: int = 300,
    workers: int = 1,
    batch_size: int = 256,
    orbit_offset: int = 0,
    anchor_span: int = 5_000_000,
    anchor_stride: int = 1,
    verify_all: bool = False,
    score_threshold: float = 18,
    log_path: Optional[Path] = None,
) -> Optional[int]:
    unused = build_unused_per_pos(known_privs)

    print("\n" + "=" * 70)
    print("FULL SYNTHESIS TRANSFORMATION SOLVER — BITCOIN PUZZLE #71")
    print("=" * 70)
    print(f"Target address : {TARGET_ADDRESS}")
    print(f"Range          : {START:#x} – {END:#x}  (71 bits)")
    print(f"LOW71 anchor   : {LOW71_ANCHOR:#x}")
    print(f"Strategies     : {', '.join(strategies)}")
    print(f"Workers        : {workers}  batch={batch_size}")
    print(f"Sample cap     : {num_samples:,}")
    print("-" * 70)

    def gen_all() -> Iterator[tuple[int, int, float]]:
        per_strategy = max(1, num_samples // max(1, len(strategies)))
        total = 0
        for name in strategies:
            if total >= num_samples:
                return
            budget = min(per_strategy, num_samples - total)
            if name == "orbit":
                stream = iter_orbit_synthesis(
                    unused, max_orbits, combos_per_orbit, orbit_offset, budget
                )
            elif name == "anchor":
                stream = iter_anchor_walk(
                    unused, LOW71_ANCHOR, anchor_span, anchor_stride, max_orbits
                )
            elif name == "xor_mix":
                stream = iter_anchor_xor_mix(unused, LOW71_ANCHOR, budget, orbit_offset)
            elif name == "known_mix":
                stream = iter_known_priv_mix(known_privs, unused, budget, orbit_offset)
            else:
                raise ValueError(f"unknown strategy: {name}")
            for item in stream:
                yield item
                total += 1
                if total >= num_samples:
                    return

    t0 = time.time()
    checked = 0
    verified = 0
    best_score = -1.0
    best_candidate: Optional[int] = None
    pending: list[int] = []
    executor: Optional[ProcessPoolExecutor] = None
    futures = []

    if workers > 1:
        executor = ProcessPoolExecutor(max_workers=workers)

    def flush_batch(force: bool = False) -> Optional[int]:
        nonlocal verified, best_score, best_candidate, pending, futures
        if not pending:
            return None
        if not force and len(pending) < batch_size:
            return None
        batch = pending[:]
        pending.clear()
        if executor is not None:
            futures.append(executor.submit(_verify_batch, batch))
            verified += len(batch)
        else:
            hit = _verify_batch(batch)
            verified += len(batch)
            if hit:
                return hit[0]
        return None

    try:
        for candidate, orbit_id, sc in gen_all():
            if checked >= num_samples:
                break
            checked += 1

            if sc > best_score:
                best_score = sc
                best_candidate = candidate

            if verify_all or sc > score_threshold:
                pending.append(candidate)
            elif checked % 8000 == 0:
                pending.append(candidate)

            hit_priv = flush_batch()
            if hit_priv is not None:
                elapsed = time.time() - t0
                print("\nSOLVED PUZZLE #71")
                print(f"Private key : 0x{hit_priv:x}")
                print(f"Checked     : {checked:,} in {elapsed:.2f}s")
                if log_path:
                    log_path.write_text(
                        f"SOLVED 0x{hit_priv:x} checked={checked} elapsed={elapsed:.2f}s\n"
                    )
                return hit_priv

            if executor and len(futures) >= workers * 2:
                done = futures.pop(0)
                hit = done.result()
                verified += batch_size
                if hit:
                    elapsed = time.time() - t0
                    print("\nSOLVED PUZZLE #71")
                    print(f"Private key : 0x{hit[0]:x}")
                    print(f"Checked     : {checked:,} in {elapsed:.2f}s")
                    if log_path:
                        log_path.write_text(
                            f"SOLVED 0x{hit[0]:x} checked={checked} elapsed={elapsed:.2f}s\n"
                        )
                    return hit[0]

            if checked % 100_000 == 0:
                elapsed = time.time() - t0
                rate = checked / elapsed if elapsed else 0
                msg = (
                    f"[progress] checked={checked:,} rate={rate:,.0f}/s "
                    f"best_score={best_score} orbit_tail={orbit_id}"
                )
                print(msg)
                if log_path:
                    with log_path.open("a") as f:
                        f.write(msg + "\n")

        if pending:
            hit_priv = flush_batch(force=True)
            if hit_priv is not None:
                elapsed = time.time() - t0
                print("\nSOLVED PUZZLE #71")
                print(f"Private key : 0x{hit_priv:x}")
                print(f"Checked     : {checked:,} in {elapsed:.2f}s")
                return hit_priv

        if executor:
            for fut in as_completed(futures):
                hit = fut.result()
                if hit:
                    elapsed = time.time() - t0
                    print("\nSOLVED PUZZLE #71")
                    print(f"Private key : 0x{hit[0]:x}")
                    print(f"Checked     : {checked:,} in {elapsed:.2f}s")
                    return hit[0]
    finally:
        if executor:
            executor.shutdown(wait=False, cancel_futures=True)

    elapsed = time.time() - t0
    rate = checked / elapsed if elapsed else 0
    coverage = checked / SPACE
    print("\nNot solved.")
    print(f"Checked keys      : {checked:,}")
    print(f"Address verifies  : ~{verified:,}")
    print(f"Elapsed           : {elapsed:.2f}s ({rate:,.0f} keys/s)")
    print(f"Space coverage    : {coverage:.3e} of 2^71 ({coverage * 100:.8f}%)")
    print(f"Best score        : {best_score}")
    if best_candidate is not None:
        print(f"Best candidate    : 0x{best_candidate:x}")
        print(f"Best address      : {priv_to_address(best_candidate)}")
    if log_path:
        with log_path.open("a") as f:
            best_hex = f"0x{best_candidate:x}" if best_candidate is not None else "none"
            f.write(
                f"NOT_SOLVED checked={checked} elapsed={elapsed:.2f}s "
                f"best={best_hex} score={best_score}\n"
            )
    return None


def keep_trying(
    known_privs: List[int],
    seconds: float,
    workers: int,
    log_path: Path,
) -> Optional[int]:
    """Cycle strategy rounds until time budget or solve."""
    print(f"\n[keep-trying] budget={seconds:.0f}s workers={workers}")
    t_end = time.time() + seconds
    round_id = 0
    while time.time() < t_end:
        round_id += 1
        remaining = t_end - time.time()
        samples = min(2_000_000, int(remaining * 40_000))
        if samples < 10_000:
            break
        strategies = [
            ["orbit"],
            ["anchor"],
            ["xor_mix"],
            ["known_mix"],
            ["orbit", "anchor", "xor_mix", "known_mix"],
        ][round_id % 5]
        print(f"\n[round {round_id}] strategies={strategies} samples={samples:,}")
        hit = run_search(
            known_privs,
            strategies=strategies,
            num_samples=samples,
            max_orbits=2048,
            combos_per_orbit=500,
            workers=workers,
            orbit_offset=round_id * 9973,
            anchor_span=10_000_000 + round_id * 1_000_000,
            anchor_stride=1 + (round_id % 7),
            verify_all=round_id % 3 == 2,
            log_path=log_path,
        )
        if hit is not None:
            return hit
    return None


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--privs", type=Path, default=DEFAULT_PRIVS)
    ap.add_argument("--samples", type=int, default=200_000)
    ap.add_argument("--orbits", type=int, default=1024)
    ap.add_argument("--combos", type=int, default=300)
    ap.add_argument("--workers", type=int, default=max(1, (os.cpu_count() or 2) - 0))
    ap.add_argument("--strategies", default="orbit,anchor,xor_mix,known_mix")
    ap.add_argument("--orbit-offset", type=int, default=0)
    ap.add_argument("--anchor-span", type=int, default=5_000_000)
    ap.add_argument("--anchor-stride", type=int, default=1)
    ap.add_argument("--verify-all", action="store_true")
    ap.add_argument("--keep-trying", type=float, default=0, help="Seconds to loop strategies")
    ap.add_argument("--log", type=Path, default=Path("output/synthesis71_run.log"))
    args = ap.parse_args()

    known = load_known_privs(args.privs)
    strategies = [s.strip() for s in args.strategies.split(",") if s.strip()]

    if args.keep_trying > 0:
        result = keep_trying(known, args.keep_trying, args.workers, args.log)
    else:
        result = run_search(
            known,
            strategies=strategies,
            num_samples=args.samples,
            max_orbits=args.orbits,
            combos_per_orbit=args.combos,
            workers=args.workers,
            orbit_offset=args.orbit_offset,
            anchor_span=args.anchor_span,
            anchor_stride=args.anchor_stride,
            verify_all=args.verify_all,
            log_path=args.log,
        )
    return 0 if result else 1


if __name__ == "__main__":
    raise SystemExit(main())
