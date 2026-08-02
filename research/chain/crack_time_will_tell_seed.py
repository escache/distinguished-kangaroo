#!/usr/bin/env python3
"""Crack the Time-Will-Tell PDF recovery phrase against Aranyn / Prestige targets.

The PDF ends with Account ID + 25-word recovery phrase + PIN. BIP39 wants
12/15/18/21/24 words, so we search drop-subsets, passphrases, Electrum seeds,
and common HD paths. Matches are reported against Block 1 / Aranyn signer /
Prestige / hub / cold / #135.

Usage:
  PYTHONPATH=. python3 -m research.chain.crack_time_will_tell_seed
  PYTHONPATH=. python3 -m research.chain.crack_time_will_tell_seed --deep
"""

from __future__ import annotations

import argparse
import hashlib
import hmac
import itertools
import json
import sys
import time
from pathlib import Path

from kangaroo_solver.bip32 import derive_path, master_from_seed, puzzle_mask
from kangaroo_solver.block1 import (
    ADDRESS_COMPRESSED,
    ADDRESS_UNCOMPRESSED,
    PUBLIC_KEY_COMPRESSED,
    SIGNER_PUBLIC_KEY,
)
from kangaroo_solver.puzzle_db import get_puzzle, load_puzzles
from kangaroo_solver.secp256k1 import compress_pubkey, scalar_mul, verify_private_key

WORDS_25 = (
    "mechanic gauge basket trend sunset giggle abuse neutral "
    "sustain mistake crumble matrix produce fold edit motor "
    "decade more fence vague iron impose list heavy foot"
).split()

PIN = "6985"
ACCOUNT_ID = "3801520397"

# Known cluster / Aranyn targets (hash160 hex or compressed pub hex).
TARGETS: dict[str, str] = {
    "block1_pub": PUBLIC_KEY_COMPRESSED.lower(),
    "signer_pub": SIGNER_PUBLIC_KEY.lower(),
    "block1_addr_u": ADDRESS_UNCOMPRESSED,
    "block1_addr_c": ADDRESS_COMPRESSED,
    "signer_addr": "1HkWjBS5vPkCTgdJAJZJd4y4AY1mY6oE2E",
    "prestige": "1Prestige1zSYorBdz94KA2UbJW3hYLTn4",
    "hub": "3Emiwzxme7Mrj4d89uqohXNncnRM15YESs",
    "hop": "bc1q0fm3tkmhel9vuvq4fzpv6mq3nx2shqsmpc65pf",
    "cold": "bc1qrvyn8teh3nalcq4dlnq4plskuuvncjpku76mka",
    "p135": get_puzzle(135).address,
    "p135_pub": (get_puzzle(135).public_key or "").lower(),
}

PATHS = [
    "m/44'/0'/0'/0/0",
    "m/44'/0'/0'/0/1",
    "m/49'/0'/0'/0/0",
    "m/84'/0'/0'/0/0",
    "m/84'/0'/0'/0/1",
    "m/0'/0/0",
    "m/0/0",
]

# Lean set for deep combinatorial sweeps (EC derive is the bottleneck).
LEAN_PATHS = [
    "m/44'/0'/0'/0/0",
    "m/84'/0'/0'/0/0",
    "m/0'/0/0",
    "m/0/0",
]

# Phase-2 combinatorial sweeps: include lore passphrases, not just PIN.
LEAN_PASSPHRASES = [
    "",
    PIN,
    "Silent Hash",
    "Time Will Tell!",
    "time will tell",
    "Jancsinak!",
    "ARANYN SECRET",
]

PASSPHRASES = [
    "",
    PIN,
    ACCOUNT_ID,
    "Aranyn",
    "aranyn",
    "ARANYN",
    "ARANYN SECRET",
    "Aranyn Secret",
    "Silent Hash",
    "Jancsinak!",
    "Jancsinak",
    "Time Will Tell!",
    "time will tell",
    f"{PIN}",
    f"{ACCOUNT_ID}{PIN}",
    f"{PIN}{ACCOUNT_ID}",
]


def _b58decode_p2pkh(addr: str) -> bytes:
    """Return 20-byte hash160 payload from a P2PKH address."""
    alphabet = "123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz"
    n = 0
    for ch in addr:
        n = n * 58 + alphabet.index(ch)
    raw = n.to_bytes(25, "big")
    return raw[1:21]


def hash160(pub_hex: str) -> bytes:
    pub = bytes.fromhex(pub_hex)
    return hashlib.new("ripemd160", hashlib.sha256(pub).digest()).digest()


def p2pkh(pub_hex: str) -> str:
    payload = b"\x00" + hash160(pub_hex)
    chk = hashlib.sha256(hashlib.sha256(payload).digest()).digest()[:4]
    raw = payload + chk
    alphabet = "123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz"
    n = int.from_bytes(raw, "big")
    out = ""
    while n:
        n, r = divmod(n, 58)
        out = alphabet[r] + out
    pad = 0
    for b in raw:
        if b == 0:
            pad += 1
        else:
            break
    return "1" * pad + out


# Precompute target hash160s for P2PKH compares.
_TARGET_H160: dict[str, bytes] = {}
_TARGET_PUB: dict[str, str] = {}
for name, val in TARGETS.items():
    if val.startswith("02") or val.startswith("03"):
        _TARGET_PUB[name] = val.lower()
        _TARGET_H160[name] = hash160(val)
    elif val.startswith("1") and len(val) >= 26:
        try:
            _TARGET_H160[name] = _b58decode_p2pkh(val)
        except Exception:
            pass


MIN_PUZZLE_MASK_TIER = 16


def puzzle_pubkeys() -> dict[int, str]:
    """Solved tiers plus #135 (unsolved but pubkey-known)."""
    out: dict[int, str] = {}
    for p in load_puzzles():
        if p.public_key and (p.solved or p.number == 135):
            out[p.number] = p.public_key.lower()
    return out


_PUZZLE_PUBS = puzzle_pubkeys()


def load_wordlist() -> list[str]:
    path = Path(__file__).resolve().parents[2] / "assets" / "bip39_english.txt"
    return path.read_text().splitlines()


def bip39_check(words: list[str], wordlist: list[str]) -> bool:
    """Validate BIP39 checksum for 12/15/18/21/24 words."""
    if len(words) not in (12, 15, 18, 21, 24):
        return False
    try:
        idxs = [wordlist.index(w) for w in words]
    except ValueError:
        return False
    bits = "".join(f"{i:011b}" for i in idxs)
    ent_len = {12: 128, 15: 160, 18: 192, 21: 224, 24: 256}[len(words)]
    cs_len = ent_len // 32
    ent_bits, cs_bits = bits[:ent_len], bits[ent_len:]
    entropy = int(ent_bits, 2).to_bytes(ent_len // 8, "big")
    digest = hashlib.sha256(entropy).digest()
    got = f"{int.from_bytes(digest, 'big'):0256b}"[:cs_len]
    return got == cs_bits


def mnemonic_to_seed(mnemonic: str, passphrase: str = "") -> bytes:
    return hashlib.pbkdf2_hmac(
        "sha512",
        mnemonic.encode("utf-8"),
        ("mnemonic" + passphrase).encode("utf-8"),
        2048,
        dklen=64,
    )


def electrum_seed_type(seed_str: str) -> str | None:
    h = hmac.new(b"Seed version", seed_str.encode(), hashlib.sha512).hexdigest()
    if h.startswith("01"):
        return "standard"
    if h.startswith("100"):
        return "segwit"
    if h.startswith("101"):
        return "2fa"
    return None


def electrum_seed_bytes(seed_str: str) -> bytes:
    """Electrum stretches the seed string with PBKDF2(salt='electrum')."""
    return hashlib.pbkdf2_hmac("sha512", seed_str.encode("utf-8"), b"electrum", 2048, dklen=64)


def check_priv(priv: int, hits: list[dict], meta: dict) -> None:
    pub = compress_pubkey(scalar_mul(priv)).lower()
    h = hash160(pub)
    addr = p2pkh(pub)
    for name, tpub in _TARGET_PUB.items():
        if pub == tpub:
            hits.append({**meta, "match": name, "path_or": "raw", "addr": addr, "pub": pub})
    for name, th in _TARGET_H160.items():
        if h == th:
            hits.append({**meta, "match": name, "addr": addr, "pub": pub})


def check_puzzle_mask(wallet_key: int, hits: list[dict], meta: dict) -> None:
    """Creator mask: k_n = 2^(n-1) + (wallet_key & (2^(n-1)-1))."""
    for n, pub in _PUZZLE_PUBS.items():
        if n < MIN_PUZZLE_MASK_TIER and n != 135:
            continue
        masked = puzzle_mask(wallet_key, n)
        if verify_private_key(masked, pub):
            hits.append(
                {
                    **meta,
                    "kind": "puzzle_mask",
                    "match": f"p{n}",
                    "tier": n,
                    "masked_key": hex(masked),
                }
            )


def sweep_key(wallet_key: int, hits: list[dict], meta: dict) -> None:
    check_priv(wallet_key, hits, meta)
    check_puzzle_mask(wallet_key, hits, meta)


def sweep_seed(seed: bytes, hits: list[dict], meta: dict, paths: list[str]) -> None:
    try:
        master = master_from_seed(seed)
    except ValueError:
        return
    sweep_key(master.key, hits, {**meta, "path": "m"})
    seen: set[str] = set()
    for path in paths:
        if path in seen:
            continue
        seen.add(path)
        try:
            child = derive_path(master, path)
        except ValueError:
            continue
        sweep_key(child.key, hits, {**meta, "path": path})


def subsets_of_length(words: list[str], n: int):
    return itertools.combinations(words, n)


def _worker_combo(payload: tuple) -> dict:
    """Sweep one already-checksum-valid mnemonic against targets."""
    words, tag, passphrases, paths = payload
    from research.chain import crack_time_will_tell_seed as m

    phrase = " ".join(words)
    hits: list[dict] = []
    swept = 0
    for pp in passphrases:
        seed = m.mnemonic_to_seed(phrase, pp)
        swept += 1
        m.sweep_seed(
            seed,
            hits,
            {"kind": "bip39", "tag": tag, "mnemonic": phrase, "passphrase": pp},
            paths,
        )
    return {"tried": 1, "valid": 1, "swept": swept, "hits": hits, "phrase": phrase}


_WORDLIST: list[str] = []


def parallel_combos(
    words: list[str],
    n: int,
    tag: str,
    passphrases: list[str],
    paths: list[str],
    workers: int,
) -> tuple[list[dict], dict]:
    """Two-phase: checksum-filter all C(len,n), then parallel-sweep valids only."""
    from concurrent.futures import ProcessPoolExecutor, as_completed
    import os

    global _WORDLIST
    if not _WORDLIST:
        _WORDLIST = load_wordlist()

    import research.chain.crack_time_will_tell_seed as self_mod

    self_mod._WORDLIST = _WORDLIST

    workers = workers or max(1, (os.cpu_count() or 2) - 1)
    print(f"  phaseA checksum C({len(words)},{n}) ...", flush=True)
    t0 = time.time()
    valids: list[tuple[str, ...]] = []
    tried = 0
    for combo in itertools.combinations(words, n):
        tried += 1
        if bip39_check(list(combo), _WORDLIST):
            valids.append(combo)
        if tried % 1_000_000 == 0:
            print(f"    checksum {tried} valid={len(valids)}", flush=True)
    print(
        f"  phaseA done tried={tried} valid={len(valids)} in {time.time()-t0:.1f}s; "
        f"phaseB sweep workers={workers}",
        flush=True,
    )

    hits: list[dict] = []
    stats = {"bip39_tried": tried, "bip39_valid": len(valids), "seeds_swept": 0}
    if not valids:
        return hits, stats

    payloads = [(v, tag, passphrases, paths) for v in valids]
    t1 = time.time()
    done = 0
    with ProcessPoolExecutor(max_workers=workers) as ex:
        # map in chunks
        chunk = 512
        for i in range(0, len(payloads), chunk):
            batch = payloads[i : i + chunk]
            for r in ex.map(_worker_combo, batch, chunksize=16):
                stats["seeds_swept"] += r["swept"]
                done += 1
                if r["hits"]:
                    hits.extend(r["hits"])
                    print(f"  HIT: {r['hits'][0]}", flush=True)
            rate = done / max(time.time() - t1, 1e-6)
            if (i // chunk) % 10 == 0 or i + chunk >= len(payloads):
                print(
                    f"  ... {tag} swept={done}/{len(valids)} hits={len(hits)} {rate:.1f} valid/s",
                    flush=True,
                )
    return hits, stats


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--deep", action="store_true", help="Also try C(25,15) and C(25,18) BIP39 subsets")
    ap.add_argument("--out", type=Path, default=Path("output/time_will_tell_seed_crack.json"))
    ap.add_argument("--max-paths", type=int, default=0, help="Extra receive indices 0..N-1 per account")
    ap.add_argument("--workers", type=int, default=0, help="Process workers for combo sweeps (0=auto)")
    ap.add_argument("--skip-combos", action="store_true", help="Only run phase1 quick probes")
    args = ap.parse_args()

    global _WORDLIST
    wordlist = load_wordlist()
    _WORDLIST = wordlist
    wl_set = set(wordlist)
    unknown = [w for w in WORDS_25 if w not in wl_set]
    print(
        f"words25={len(WORDS_25)} unknown_bip39={unknown} puzzle_tiers={len(_PUZZLE_PUBS)}",
        flush=True,
    )

    paths = list(PATHS)
    if args.max_paths > 1:
        for i in range(args.max_paths):
            paths += [
                f"m/44'/0'/0'/0/{i}",
                f"m/84'/0'/0'/0/{i}",
                f"m/0'/0/{i}",
            ]

    hits: list[dict] = []
    stats = {
        "bip39_valid": 0,
        "bip39_tried": 0,
        "electrum_valid": 0,
        "seeds_swept": 0,
        "started": time.time(),
    }

    def consider_bip39(words: list[str], tag: str, passphrases: list[str] | None = None) -> None:
        stats["bip39_tried"] += 1
        if not bip39_check(words, wordlist):
            return
        stats["bip39_valid"] += 1
        phrase = " ".join(words)
        print(f"  BIP39 VALID [{tag}] {phrase}", flush=True)
        pps = passphrases if passphrases is not None else PASSPHRASES
        for pp in pps:
            seed = mnemonic_to_seed(phrase, pp)
            stats["seeds_swept"] += 1
            sweep_seed(
                seed,
                hits,
                {"kind": "bip39", "tag": tag, "mnemonic": phrase, "passphrase": pp},
                paths,
            )
            if hits:
                print(f"  HIT: {hits[-1]}", flush=True)

    def consider_electrum(phrase: str, tag: str) -> None:
        t = electrum_seed_type(phrase)
        if not t:
            return
        stats["electrum_valid"] += 1
        print(f"  ELECTRUM VALID [{tag}] type={t} ({len(phrase.split())} words)", flush=True)
        seed = electrum_seed_bytes(phrase)
        stats["seeds_swept"] += 1
        epaths = paths + [f"m/0/{i}" for i in range(5)] + [f"m/0'/0/{i}" for i in range(5)]
        sweep_seed(seed, hits, {"kind": "electrum", "tag": tag, "type": t, "seed": phrase}, epaths)

    print("=== phase1: drop-one (24-word) ===", flush=True)
    for i, w in enumerate(WORDS_25):
        trial = WORDS_25[:i] + WORDS_25[i + 1 :]
        consider_bip39(trial, f"drop[{i}]={w}")
        consider_electrum(" ".join(trial), f"drop[{i}]={w}")

    print("=== phase1b: full 25 as electrum ===", flush=True)
    consider_electrum(" ".join(WORDS_25), "full25")

    print("=== phase1c: contiguous 12/15/18/21/24 windows ===", flush=True)
    for n in (12, 15, 18, 21, 24):
        for start in range(0, len(WORDS_25) - n + 1):
            trial = WORDS_25[start : start + n]
            consider_bip39(trial, f"window[{start}:{start+n}]")

    print("=== phase1d: odd/even split ===", flush=True)
    odd = WORDS_25[0::2]
    even = WORDS_25[1::2]
    for label, trial in [("odd", odd), ("even", even), ("odd+even", odd + even), ("even+odd", even + odd)]:
        if len(trial) in (12, 15, 18, 21, 24):
            consider_bip39(trial, label)
        consider_electrum(" ".join(trial), label)

    consider_bip39(WORDS_25[:12], "first12")
    consider_bip39(WORDS_25[-12:], "last12")
    consider_bip39(WORDS_25[6:18], "mid12")
    consider_bip39(WORDS_25[:24], "first24")
    consider_bip39(WORDS_25[1:], "last24")

    digits = [int(d) for d in ACCOUNT_ID if d.isdigit()]
    picked = [WORDS_25[d % 25] for d in digits]
    if len(picked) >= 12:
        consider_bip39(picked[:12], "acct_idx12")
        if len(picked) >= 24:
            consider_bip39(picked[:24], "acct_idx24")

    if not args.skip_combos:
        lean_pp = LEAN_PASSPHRASES
        print("=== phase2: parallel C(25,21) ===", flush=True)
        h, s = parallel_combos(WORDS_25, 21, "c25_21", lean_pp, LEAN_PATHS, args.workers)
        hits.extend(h)
        for k in ("bip39_tried", "bip39_valid", "seeds_swept"):
            stats[k] += s[k]

        print("=== phase2b: parallel C(25,12) ===", flush=True)
        h, s = parallel_combos(WORDS_25, 12, "c25_12", lean_pp, LEAN_PATHS, args.workers)
        hits.extend(h)
        for k in ("bip39_tried", "bip39_valid", "seeds_swept"):
            stats[k] += s[k]

        if args.deep:
            print("=== deep: parallel C(25,15) ===", flush=True)
            h, s = parallel_combos(WORDS_25, 15, "c25_15", lean_pp, LEAN_PATHS, args.workers)
            hits.extend(h)
            for k in ("bip39_tried", "bip39_valid", "seeds_swept"):
                stats[k] += s[k]
            print("=== deep: parallel C(25,18) ===", flush=True)
            h, s = parallel_combos(WORDS_25, 18, "c25_18", lean_pp, LEAN_PATHS, args.workers)
            hits.extend(h)
            for k in ("bip39_tried", "bip39_valid", "seeds_swept"):
                stats[k] += s[k]

    print("=== phase3: silent-hash scalar probes ===", flush=True)
    for label, raw in [
        ("phrase", " ".join(WORDS_25)),
        ("aranyn_secret", "ARANYN SECRET"),
        ("you_took", "YOU TOOK THE OPPORTUNITY"),
        ("account", ACCOUNT_ID),
        ("pin", PIN),
        ("jancsinak", "Jancsinak!"),
        ("silent_hash", "Silent Hash"),
    ]:
        digest = hashlib.sha256(raw.encode()).digest()
        priv = int.from_bytes(digest, "big") % 0xFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFEBAAEDCE6AF48A03BBFD25E8CD0364141
        if priv:
            sweep_key(priv, hits, {"kind": "sha256_as_priv", "tag": label})
        # double sha / sha512 truncated
        digest2 = hashlib.sha256(digest).digest()
        priv2 = int.from_bytes(digest2, "big") % 0xFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFEBAAEDCE6AF48A03BBFD25E8CD0364141
        if priv2:
            sweep_key(priv2, hits, {"kind": "sha256d_as_priv", "tag": label})

    stats["elapsed_s"] = round(time.time() - stats["started"], 2)
    out = {
        "stats": stats,
        "hits": hits,
        "targets": TARGETS,
        "words25": WORDS_25,
        "puzzle_tiers_checked": sorted(_PUZZLE_PUBS),
        "note": "Recovery phrase + PIN from Time Will Tell PDF; not committed as secrets file.",
    }
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(out, indent=2) + "\n")
    print(json.dumps({"stats": stats, "n_hits": len(hits), "hits": hits[:10]}, indent=2), flush=True)
    print(f"wrote {args.out}", flush=True)
    return 0


if __name__ == "__main__":
    # Required for macOS/spawn; harmless on Linux fork.
    import multiprocessing as _mp

    _mp.set_start_method("fork", force=True)
    sys.exit(main())
