"""Base-2048 BIP39 seed-word pattern conversion.

Treats the BIP39 wordlist as a 0-indexed base-2048 digit set.  A private key
integer is encoded as its base-2048 digits (first non-zero digit is the most
significant), mapped to words, and padded on the left with the word at index 0
("abandon") to a fixed number of words.

This lets any integer private key be expressed as a standard BIP39 mnemonic
phrase that round-trips exactly, ignoring normal BIP39 checksums.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import sys

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from weak_entropy_wallet import wordlist


BASE = 2048


def _load_wordlist(path: Path | None = None) -> tuple[list[str], dict[str, int]]:
    if path is not None:
        wl = [w.strip() for w in path.read_text().splitlines() if w.strip()]
    else:
        wl = wordlist()
    if len(wl) != BASE:
        raise RuntimeError(f"wordlist has {len(wl)} words, expected {BASE}")
    return wl, {w: i for i, w in enumerate(wl)}


def int_to_mnemonic_pattern(value: int, word_count: int = 24, wordlist_file: Path | None = None) -> str:
    """Encode an integer as a base-2048 mnemonic pattern padded to `word_count` words."""
    if value < 0:
        raise ValueError("negative values cannot be encoded")
    wl, _ = _load_wordlist(wordlist_file)
    if value == 0:
        changed = [wl[0]]
    else:
        digits = []
        while value:
            value, r = divmod(value, BASE)
            digits.append(wl[r])
        changed = list(reversed(digits))
    if len(changed) > word_count:
        raise ValueError(f"value needs {len(changed)} words, exceeds {word_count}")
    return " ".join([wl[0]] * (word_count - len(changed)) + changed)


def mnemonic_pattern_to_int(mnemonic: str, wordlist_file: Path | None = None) -> int:
    """Decode a base-2048 mnemonic pattern back to an integer."""
    _, idx = _load_wordlist(wordlist_file)
    value = 0
    for word in mnemonic.split():
        if word not in idx:
            raise ValueError(f"unknown word: {word!r}")
        value = value * BASE + idx[word]
    return value


def _cli() -> None:
    parser = argparse.ArgumentParser(
        description="Regenerate seed-word patterns from private key integers."
    )
    parser.add_argument("input", type=Path, help="JSON file with puzzle entries")
    parser.add_argument("-o", "--output", type=Path, required=True, help="output JSON file")
    parser.add_argument("-c", "--word-count", type=int, default=24)
    parser.add_argument("-w", "--wordlist", type=Path, default=None, help="custom 2048-word wordlist file (one word per line)")
    parser.add_argument("--verify", action="store_true", help="verify each entry round-trips")
    args = parser.parse_args()

    data = json.loads(Path(args.input).read_text())
    if isinstance(data, dict):
        data = [data]

    corrected = []
    for entry in data:
        pk = int(entry["private_key"], 16)
        mnemonic = int_to_mnemonic_pattern(pk, args.word_count, args.wordlist)
        if args.verify and mnemonic_pattern_to_int(mnemonic, args.wordlist) != pk:
            raise RuntimeError(f"round-trip failed for puzzle {entry.get('puzzle')}")
        corrected.append({
            "puzzle": entry.get("puzzle"),
            "private_key": entry["private_key"],
            "mnemonic": mnemonic,
            "word_count": args.word_count,
        })

    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(corrected, indent=2) + "\n")
    print(f"wrote {len(corrected)} corrected entries to {args.output}")


if __name__ == "__main__":
    _cli()
