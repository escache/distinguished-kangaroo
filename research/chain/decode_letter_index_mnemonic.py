#!/usr/bin/env python3
"""Decode a BIP39 "first letter + index" cipher into candidate mnemonics and sweep them.

A cipher token is a letter plus a number, e.g. ``a6m5s5p6w4l5r5a5w7b3g3w6``: the
letter selects the BIP39 sub-list of words starting with it, the number selects a
word inside that sub-list. Because the index base is unknown, every position has
two readings (0-based and 1-based), so a 12-token cipher spans 2^12 phrases; only
1/16 of them carry a valid BIP39 checksum.

The final word of a 12-word mnemonic only holds 7 entropy bits, so 128 of the
2048 words complete any 11-word prefix. ``--repair-last`` enumerates those, which
recovers phrases whose last cipher token was mistyped, at the cost of dropping
the cipher constraint on that position.

Checksum-valid phrases are swept over passphrases and HD paths against the
Aranyn / Block 1 / puzzle targets shared with ``crack_time_will_tell_seed``.

Usage:
  PYTHONPATH=. python3 -m research.chain.decode_letter_index_mnemonic
  PYTHONPATH=. python3 -m research.chain.decode_letter_index_mnemonic \
      --cipher a6m5s5p6w4l5r5a5w7b3g3w6 --repair-last
"""

from __future__ import annotations

import argparse
import hashlib
import itertools
import json
import os
import re
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from kangaroo_solver.bip32 import derive_path, master_from_seed, puzzle_mask
from kangaroo_solver.secp256k1 import verify_private_key
from research.chain.crack_time_will_tell_seed import (
    LEAN_PASSPHRASES,
    LEAN_PATHS,
    PATHS,
    TARGETS,
    bip39_check,
    check_priv,
    load_wordlist,
    mnemonic_to_seed,
    puzzle_pubkeys,
)

DEFAULT_CIPHER = "a6m5s5p6w4l5r5a5w7b3g3w6"

# A token is a letter then a number, with any non-alphanumeric glue between them
# so ``a6``, ``a:6``, ``a=6`` and ``('a', 6)`` all parse.
_TOKEN_RE = re.compile(r"([a-z])[^0-9a-z]*(\d+)")

ENT_BITS = {12: 128, 15: 160, 18: 192, 21: 224, 24: 256}
WORDS_PER_MNEMONIC = tuple(ENT_BITS)


def parse_cipher(spec: str) -> list[tuple[str, int]]:
    """Parse ``a6m5...`` / ``a:6, m:5`` / ``[('a', 6), ('m', 5)]`` into pairs."""
    pairs = [(letter, int(num)) for letter, num in _TOKEN_RE.findall(spec.lower())]
    if not pairs:
        raise ValueError(f"no (letter, index) pairs found in {spec!r}")
    return pairs


def letter_group(letter: str, wordlist: list[str]) -> list[str]:
    return [w for w in wordlist if w.startswith(letter)]


def readings(pair: tuple[str, int], wordlist: list[str], bases: tuple[int, ...]) -> list[str]:
    """Words a single cipher token can denote under the given index bases."""
    letter, num = pair
    group = letter_group(letter, wordlist)
    out: list[str] = []
    for base in bases:
        i = num - base
        if 0 <= i < len(group) and group[i] not in out:
            out.append(group[i])
    return out


def phrases_from_cipher(
    pairs: list[tuple[str, int]],
    wordlist: list[str],
    bases: tuple[int, ...] = (0, 1),
) -> list[tuple[str, list[str]]]:
    """All phrases the cipher admits, tagged by the per-position index base used.

    With a single base the tag is e.g. ``base0``; with several it is a per-token
    base string such as ``mixed:010...`` so a hit can be traced back.
    """
    per_pos: list[list[tuple[int, str]]] = []
    for pair in pairs:
        options: list[tuple[int, str]] = []
        for base in bases:
            words = readings(pair, wordlist, (base,))
            if words:
                options.append((base, words[0]))
        if not options:
            raise ValueError(f"cipher token {pair} out of range for its letter group")
        per_pos.append(options)

    out: list[tuple[str, list[str]]] = []
    seen: set[tuple[str, ...]] = set()
    for combo in itertools.product(*per_pos):
        words = [word for _, word in combo]
        key = tuple(words)
        if key in seen:
            continue
        seen.add(key)
        used = {base for base, _ in combo}
        tag = f"base{used.pop()}" if len(used) == 1 else "mixed:" + "".join(str(b) for b, _ in combo)
        out.append((tag, words))
    return out


def checksum_last_words(prefix: list[str], wordlist: list[str]) -> list[str]:
    """Every final word that completes ``prefix`` into a checksum-valid mnemonic.

    The final word carries the leftover entropy bits plus all checksum bits, so
    each choice of those entropy bits pins the checksum exactly: 2^(11-cs_len)
    words qualify (128 for a 12-word phrase), enumerated directly instead of
    checksum-testing all 2048.
    """
    n_words = len(prefix) + 1
    if n_words not in WORDS_PER_MNEMONIC:
        raise ValueError(f"prefix of {len(prefix)} words cannot precede a final word")
    ent_len = ENT_BITS[n_words]
    cs_len = ent_len // 32
    index = {w: i for i, w in enumerate(wordlist)}
    prefix_bits = "".join(f"{index[w]:011b}" for w in prefix)
    tail_ent_len = ent_len - len(prefix_bits)

    out: list[str] = []
    for tail in range(1 << tail_ent_len):
        ent_bits = prefix_bits + f"{tail:0{tail_ent_len}b}"
        entropy = int(ent_bits, 2).to_bytes(ent_len // 8, "big")
        digest = hashlib.sha256(entropy).digest()
        cs_bits = f"{int.from_bytes(digest, 'big'):0256b}"[:cs_len]
        out.append(wordlist[(tail << cs_len) | int(cs_bits, 2)])
    return out


def candidate_phrases(
    pairs: list[tuple[str, int]],
    wordlist: list[str],
    *,
    bases: tuple[int, ...] = (0, 1),
    repair_last: bool = False,
    keep_last_letter: bool = True,
) -> list[dict]:
    """Checksum-valid candidates, each tagged with how it was obtained."""
    last_letter = pairs[-1][0]
    out: list[dict] = []
    seen: set[str] = set()

    def add(words: list[str], tag: str, origin: str) -> None:
        phrase = " ".join(words)
        if phrase in seen or not bip39_check(words, wordlist):
            return
        seen.add(phrase)
        out.append({"mnemonic": phrase, "tag": tag, "origin": origin})

    variants = phrases_from_cipher(pairs, wordlist, bases)
    for tag, words in variants:
        add(words, tag, "cipher")

    if repair_last:
        for tag, words in variants:
            for word in checksum_last_words(words[:-1], wordlist):
                if keep_last_letter and not word.startswith(last_letter):
                    continue
                add([*words[:-1], word], f"{tag}+last={word}", "repair_last")
    return out


# A masked key only has to agree with a tier's pubkey on n-1 bits, so low tiers
# collide by chance (~2^-(n-1) per trial) and swamp a wide sweep with noise.
DEFAULT_MIN_MASK_TIER = 40


def mask_tiers(min_tier: int) -> dict[int, str]:
    """Puzzle tiers worth mask-testing: wide enough to be evidence, plus #135."""
    return {n: pub for n, pub in puzzle_pubkeys().items() if n >= min_tier or n == 135}


def sweep_seed(
    seed: bytes,
    hits: list[dict],
    meta: dict,
    paths: list[str],
    tiers: dict[int, str],
) -> None:
    """Check master + path keys as private keys, and the master under puzzle masks.

    Mask testing is confined to the master key: the creator-mask hypothesis is
    about a wallet root, and testing every derived key multiplies the dominant
    cost (one EC multiply per tier) by the path count.
    """
    try:
        master = master_from_seed(seed)
    except ValueError:
        return
    check_priv(master.key, hits, {**meta, "path": "m"})
    for n, pub in tiers.items():
        masked = puzzle_mask(master.key, n)
        if verify_private_key(masked, pub):
            hits.append(
                {**meta, "kind": "puzzle_mask", "match": f"p{n}", "tier": n, "masked_key": hex(masked)}
            )
    for path in dict.fromkeys(paths):
        try:
            child = derive_path(master, path)
        except ValueError:
            continue
        check_priv(child.key, hits, {**meta, "path": path})


def sweep_one(payload: tuple[dict, list[str], list[str], dict[int, str]]) -> dict:
    """Sweep a single candidate over passphrases and paths (process-pool unit)."""
    cand, passphrases, paths, tiers = payload
    hits: list[dict] = []
    for passphrase in passphrases:
        seed = mnemonic_to_seed(cand["mnemonic"], passphrase)
        sweep_seed(
            seed,
            hits,
            {
                "kind": "bip39",
                "tag": cand["tag"],
                "origin": cand["origin"],
                "mnemonic": cand["mnemonic"],
                "passphrase": passphrase,
            },
            paths,
            tiers,
        )
    return {"swept": len(passphrases), "hits": hits}


def sweep_candidates(
    candidates: list[dict],
    passphrases: list[str],
    paths: list[str],
    *,
    workers: int = 0,
    min_mask_tier: int = DEFAULT_MIN_MASK_TIER,
    verbose: bool = True,
) -> tuple[list[dict], dict]:
    hits: list[dict] = []
    tiers = mask_tiers(min_mask_tier)
    stats = {"candidates": len(candidates), "seeds_swept": 0, "mask_tiers": sorted(tiers)}
    payloads = [(cand, passphrases, paths, tiers) for cand in candidates]
    workers = workers or max(1, (os.cpu_count() or 2) - 1)
    started = time.time()

    def absorb(i: int, result: dict) -> None:
        stats["seeds_swept"] += result["swept"]
        if result["hits"]:
            hits.extend(result["hits"])
            print(f"  HIT: {result['hits'][0]}", flush=True)
        if verbose and (i % 200 == 0 or i == len(payloads)):
            rate = i / max(time.time() - started, 1e-6)
            print(f"  swept {i}/{len(payloads)} hits={len(hits)} {rate:.1f} cand/s", flush=True)

    if workers == 1 or len(payloads) < 8:
        for i, payload in enumerate(payloads, 1):
            absorb(i, sweep_one(payload))
        return hits, stats

    with ProcessPoolExecutor(max_workers=workers) as ex:
        for i, result in enumerate(ex.map(sweep_one, payloads, chunksize=8), 1):
            absorb(i, result)
    return hits, stats


def render_markdown(report: dict, wordlist: list[str]) -> str:
    """Human-readable summary of a decode run."""
    pairs = [(letter, int(num)) for letter, num in report["pairs"]]
    stats = report["stats"]
    n_variants = 1
    for letter, num in pairs:
        n_variants *= len(report["readings"][f"{letter}{num}"])
    cipher_valid = [c for c in report["candidates"] if c["origin"] == "cipher"]

    lines = [
        "# BIP39 letter+index cipher decode",
        "",
        f"Cipher `{report['cipher']}` \u2014 {len(pairs)} tokens, index bases "
        f"{report['bases']}.",
        "",
        "| token | base-0 word | base-1 word |",
        "|-------|-------------|-------------|",
    ]
    for letter, num in pairs:
        cells = []
        for base in (0, 1):
            words = readings((letter, num), wordlist, (base,))
            cells.append(words[0] if words else "\u2014")
        lines.append(f"| `{letter}{num}` | {cells[0]} | {cells[1]} |")

    prefix_ok = len(pairs) == 12
    lines += [
        "",
        "## Checksum",
        "",
        f"- phrases the cipher admits: {n_variants}",
        f"- of those, checksum-valid: {len(cipher_valid)} "
        f"({100 * len(cipher_valid) / n_variants:.1f}%, expected \u22486.25% = 1/16)",
    ]
    if prefix_ok:
        lines.append(
            "- a 12-word phrase spends only 7 entropy bits on its final word, so "
            "128 of the 2048 words complete any 11-word prefix: a checksum-valid "
            "final word is weak evidence, not a derivation"
        )
    lines += [
        "",
        "## Target sweep",
        "",
        f"- candidates swept: {stats['candidates']} "
        f"(seeds: {stats['seeds_swept']}, {stats['elapsed_s']}s)",
        f"- passphrases: {', '.join(repr(p) for p in report['passphrases'])}",
        f"- paths: {', '.join(f'`{p}`' for p in report['paths'])}",
        f"- puzzle mask tiers: {min(stats['mask_tiers'])}\u2013{max(stats['mask_tiers'])}",
        f"- targets: {', '.join(sorted(report['targets']))}",
        "",
        f"**Hits: {len(report['hits'])}**",
    ]
    for hit in report["hits"]:
        lines.append(f"- `{hit['match']}` via {hit['kind']} \u2014 {hit['mnemonic']}")
    if not report["hits"]:
        lines.append("")
        lines.append(
            "No candidate reproduces any cluster address, public key, or puzzle "
            "mask, so nothing here supports the phrase being a live wallet root."
        )
    return "\n".join(lines) + "\n"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--cipher", default=DEFAULT_CIPHER, help="e.g. a6m5s5p6w4l5r5a5w7b3g3w6")
    ap.add_argument(
        "--bases",
        default="0,1",
        help="index bases to try per token (default both 0 and 1)",
    )
    ap.add_argument(
        "--repair-last",
        action="store_true",
        help="also try every checksum-valid final word (keeps the cipher letter)",
    )
    ap.add_argument(
        "--any-last-letter",
        action="store_true",
        help="with --repair-last, allow final words outside the cipher letter group",
    )
    ap.add_argument("--all-paths", action="store_true", help="sweep the wide path set")
    ap.add_argument("--no-passphrases", action="store_true", help="only the empty passphrase")
    ap.add_argument("--workers", type=int, default=0, help="sweep process workers (0=auto)")
    ap.add_argument("--show", type=int, default=20, help="cipher candidates to print")
    ap.add_argument(
        "--min-mask-tier",
        type=int,
        default=DEFAULT_MIN_MASK_TIER,
        help="lowest puzzle tier to mask-test (lower tiers collide by chance)",
    )
    ap.add_argument(
        "--max-candidates",
        type=int,
        default=0,
        help="cap swept candidates (cipher-derived ones are kept first)",
    )
    ap.add_argument("--out", type=Path, default=Path("output/letter_index_mnemonic.json"))
    ap.add_argument("--md", type=Path, default=None, help="markdown summary (default: --out with .md)")
    args = ap.parse_args()

    wordlist = load_wordlist()
    pairs = parse_cipher(args.cipher)
    bases = tuple(int(b) for b in args.bases.split(",") if b.strip())

    print(f"cipher={args.cipher} tokens={len(pairs)} bases={bases}", flush=True)
    for letter, num in pairs:
        opts = readings((letter, num), wordlist, bases)
        print(f"  {letter}{num} -> {', '.join(opts)}", flush=True)

    started = time.time()
    candidates = candidate_phrases(
        pairs,
        wordlist,
        bases=bases,
        repair_last=args.repair_last,
        keep_last_letter=not args.any_last_letter,
    )
    print(
        f"checksum-valid candidates={len(candidates)} "
        f"(cipher-only={sum(c['origin'] == 'cipher' for c in candidates)})",
        flush=True,
    )
    cipher_valid = [c for c in candidates if c["origin"] == "cipher"]
    for cand in cipher_valid[: args.show]:
        print(f"  VALID [{cand['tag']}] {cand['mnemonic']}", flush=True)
    if len(cipher_valid) > args.show:
        print(f"  ... {len(cipher_valid) - args.show} more in {args.out}", flush=True)

    if args.max_candidates:
        candidates = candidates[: args.max_candidates]

    passphrases = [""] if args.no_passphrases else list(LEAN_PASSPHRASES)
    paths = list(PATHS) if args.all_paths else list(LEAN_PATHS)
    hits, stats = sweep_candidates(
        candidates,
        passphrases,
        paths,
        workers=args.workers,
        min_mask_tier=args.min_mask_tier,
    )
    stats["elapsed_s"] = round(time.time() - started, 2)

    out = {
        "cipher": args.cipher,
        "bases": list(bases),
        "pairs": [[letter, num] for letter, num in pairs],
        "readings": {
            f"{letter}{num}": readings((letter, num), wordlist, bases) for letter, num in pairs
        },
        "stats": stats,
        "candidates": candidates,
        "hits": hits,
        "passphrases": passphrases,
        "paths": paths,
        "targets": TARGETS,
    }
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(out, indent=2) + "\n")
    md_path = args.md or args.out.with_suffix(".md")
    md_path.write_text(render_markdown(out, wordlist))
    print(json.dumps({"stats": stats, "n_hits": len(hits), "hits": hits[:10]}, indent=2), flush=True)
    print(f"wrote {args.out} and {md_path}", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
