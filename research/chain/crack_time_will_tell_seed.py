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

from kangaroo_solver.bip32 import HARDENED, derive_path, master_from_seed
from kangaroo_solver.block1 import (
    ADDRESS_COMPRESSED,
    ADDRESS_UNCOMPRESSED,
    PUBLIC_KEY_COMPRESSED,
    SIGNER_PUBLIC_KEY,
)
from kangaroo_solver.puzzle_db import get_puzzle
from kangaroo_solver.secp256k1 import compress_pubkey, scalar_mul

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
    "m/44'/0'/0'/1/0",
    "m/49'/0'/0'/0/0",
    "m/84'/0'/0'/0/0",
    "m/84'/0'/0'/0/1",
    "m/0'/0/0",
    "m/0'/0/1",
    "m/0/0",
    "m/0/1",
    "m/44'/0'/0'/0/0",  # duplicate ok; set() later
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


def sweep_seed(seed: bytes, hits: list[dict], meta: dict, paths: list[str]) -> None:
    # Also check master key itself
    try:
        master = master_from_seed(seed)
        check_priv(master.key, hits, {**meta, "path": "m"})
    except ValueError:
        return
    seen = set()
    for path in paths:
        if path in seen:
            continue
        seen.add(path)
        try:
            child = derive_path(seed, path)
        except ValueError:
            continue
        check_priv(child.key, hits, {**meta, "path": path})


def subsets_of_length(words: list[str], n: int):
    return itertools.combinations(words, n)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--deep", action="store_true", help="Also try C(25,15) and C(25,18) BIP39 subsets")
    ap.add_argument("--out", type=Path, default=Path("output/time_will_tell_seed_crack.json"))
    ap.add_argument("--max-paths", type=int, default=0, help="Extra receive indices 0..N-1 per account")
    args = ap.parse_args()

    wordlist = load_wordlist()
    wl_set = set(wordlist)
    unknown = [w for w in WORDS_25 if w not in wl_set]
    print(f"words25={len(WORDS_25)} unknown_bip39={unknown}", flush=True)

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
        # Electrum legacy paths
        epaths = paths + [f"m/0/{i}" for i in range(5)] + [f"m/0'/0/{i}" for i in range(5)]
        sweep_seed(seed, hits, {"kind": "electrum", "tag": tag, "type": t, "seed": phrase}, epaths)

    # --- Phase 1: drop-one / keep-24 / keep-21 / keep-18 / keep-12 ---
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

    # First 12 / last 12 / middle
    consider_bip39(WORDS_25[:12], "first12")
    consider_bip39(WORDS_25[-12:], "last12")
    consider_bip39(WORDS_25[6:18], "mid12")
    consider_bip39(WORDS_25[:24], "first24")
    consider_bip39(WORDS_25[1:], "last24")

    # PIN as word indices (1-based digit → word) already tiny; try reshuffle by PIN
    # Account ID digits as selectors
    digits = [int(d) for d in ACCOUNT_ID if d.isdigit()]
    picked = [WORDS_25[d % 25] for d in digits]
    if len(picked) >= 12:
        consider_bip39(picked[:12], "acct_idx12")
        consider_bip39(picked[:24] if len(picked) >= 24 else picked, "acct_idx")

    print("=== phase2: C(25,21) with empty+PIN passphrases ===", flush=True)
    lean_pp = ["", PIN]
    for combo in subsets_of_length(WORDS_25, 21):
        consider_bip39(list(combo), "c25_21", passphrases=lean_pp)

    print("=== phase2b: C(25,12) with empty+PIN ===", flush=True)
    n12 = 0
    for combo in subsets_of_length(WORDS_25, 12):
        consider_bip39(list(combo), "c25_12", passphrases=lean_pp)
        n12 += 1
        if n12 % 500_000 == 0:
            print(f"  ... C(25,12) progress {n12} valid={stats['bip39_valid']}", flush=True)
    print(f"  C(25,12) done tried_subsets={n12}", flush=True)

    if args.deep:
        print("=== deep: C(25,15) ===", flush=True)
        for combo in subsets_of_length(WORDS_25, 15):
            consider_bip39(list(combo), "c25_15", passphrases=lean_pp)
        print("=== deep: C(25,18) ===", flush=True)
        for combo in subsets_of_length(WORDS_25, 18):
            consider_bip39(list(combo), "c25_18", passphrases=lean_pp)

    # Silent-hash probes: treat sha256(phrase) as priv? (unlikely but cheap)
    print("=== phase3: silent-hash scalar probes ===", flush=True)
    for label, raw in [
        ("phrase", " ".join(WORDS_25)),
        ("aranyn_secret", "ARANYN SECRET"),
        ("you_took", "YOU TOOK THE OPPORTUNITY"),
        ("account", ACCOUNT_ID),
        ("pin", PIN),
    ]:
        h = hashlib.sha256(raw.encode()).digest()
        priv = int.from_bytes(h, "big") % 0xFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFEBAAEDCE6AF48A03BBFD25E8CD0364141
        if priv:
            check_priv(priv, hits, {"kind": "sha256_as_priv", "tag": label})

    stats["elapsed_s"] = round(time.time() - stats["started"], 2)
    out = {
        "stats": stats,
        "hits": hits,
        "targets": TARGETS,
        "words25": WORDS_25,
        "note": "Recovery phrase + PIN from Time Will Tell PDF; not committed as secrets file.",
    }
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(out, indent=2) + "\n")
    print(json.dumps({"stats": stats, "n_hits": len(hits), "hits": hits[:10]}, indent=2), flush=True)
    print(f"wrote {args.out}", flush=True)
    return 0 if not hits else 0


if __name__ == "__main__":
    sys.exit(main())
