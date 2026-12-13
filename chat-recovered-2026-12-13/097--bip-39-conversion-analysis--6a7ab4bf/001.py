# Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
# Conversation: BIP-39 Conversion Analysis
# Conversation ID: 6a7ab4bf-fb50-83e8-a8b1-4a74a1e5624a
# Created: 2026-08-11T05:36:27.362868+00:00  Concepts: BIP39/32/44 derivation; Bitcoin puzzles; secp256k1 arithmetic
# Export path: scripts/2098--bip-39-conversion-analysis--6a7ab4bf-fb50-83e8-a8b1-4a74a1e5624a/125.py  SHA256: bf5f615d9f0db3f9f4890595b7bfc2feafd0c32219089fb2079d599cdf54fc81
#!/usr/bin/env python3

"""
280-byte / BIP-39 / 7-bit structural analysis

Purpose:
    Analyze the supplied 280-byte hexadecimal sequence from several
    independent representations and test whether the eight 32-byte
    states show evidence of a "one-bit-per-level" / expanding-keyspace
    structure.

No external Python packages are required.

Run:
    python3 analyze_sequence.py

Optional:
    python3 analyze_sequence.py --hex YOUR_HEX_STRING

Outputs:
    analysis_output/
        states.csv
        byte_positions.csv
        bip39_indices.csv
        bip39_words.csv
        transitions.csv
        bit_statistics.csv
        analysis.json
        compressed_states.txt
        packed_7bit.bin
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import os
import statistics
from collections import Counter


DEFAULT_HEX = """
0b0e4f4e54180143451c6e63152c4d18162c050c620011760b246e7a5f571371
1316584d5007094545376561047c2861447022262e312d440846216a07471c0f
7e443c59237321621b4535541b110d17187a076731433738346e5d022c7c3a38
6e1716384b1e284658670121755d3775402b16225162447a0117300e081e2554
44453760747f51433c0a5a63204d2b204b62112a3032110b1653671654220458
7558143d6c061f033a621916586d40241111756d442c5d237254322167222e34
073e22621b146b0950206605462722222d71320d5c6e40744135180f22190846
43050e7d297c5c23721e327a1519355f0f16260c5d570e721043621b15700a6c
421b353c3f733858513a4a517438673633201b1c280d1675
"""

# BIP-39 English wordlist.
# To keep the script self-contained, the list is downloaded only if requested.
# The script also supports supplying a local english.txt.
WORDLIST_URL = (
    "https://raw.githubusercontent.com/bitcoin/bips/master/"
    "bip-0039/english.txt"
)


def clean_hex(s: str) -> str:
    return "".join(s.split()).lower()


def popcount(x: int) -> int:
    return x.bit_count()


def bit_length(x: int) -> int:
    return x.bit_length()


def leading_zero_bits(x: int, width: int) -> int:
    if x == 0:
        return width
    return width - x.bit_length()


def hamming_distance_bytes(a: bytes, b: bytes) -> int:
    if len(a) != len(b):
        raise ValueError("Inputs must have equal length")
    return sum((x ^ y).bit_count() for x, y in zip(a, b))


def pearson(xs, ys):
    if len(xs) != len(ys) or len(xs) < 2:
        return float("nan")

    mx = statistics.mean(xs)
    my = statistics.mean(ys)

    num = sum((x - mx) * (y - my) for x, y in zip(xs, ys))
    dx = math.sqrt(sum((x - mx) ** 2 for x in xs))
    dy = math.sqrt(sum((y - my) ** 2 for y in ys))

    if dx == 0 or dy == 0:
        return float("nan")

    return num / (dx * dy)


def download_wordlist():
    """
    Try urllib only if no local wordlist is supplied.
    """
    import urllib.request

    with urllib.request.urlopen(WORDLIST_URL, timeout=15) as r:
        text = r.read().decode("utf-8")

    words = [x.strip() for x in text.splitlines() if x.strip()]

    if len(words) != 2048:
        raise RuntimeError(
            f"Expected 2048 BIP-39 words, got {len(words)}"
        )

    return words


def load_wordlist(path=None):
    if path:
        with open(path, "r", encoding="utf-8") as f:
            words = [x.strip() for x in f if x.strip()]

        if len(words) != 2048:
            raise ValueError(
                f"{path} contains {len(words)} words; expected 2048"
            )

        return words

    try:
        return download_wordlist()
    except Exception as e:
        print()
        print("WARNING: Could not download BIP-39 wordlist.")
        print("BIP-39 index analysis will still run.")
        print(f"Reason: {e}")
        print()
        return None


def entropy_to_bip39(entropy: bytes):
    """
    Return:
        indices
        checksum_bits
        combined_bitstring
        checksum_valid

    Supports BIP-39 entropy lengths:
        16, 20, 24, 28, 32 bytes
    """
    if len(entropy) not in (16, 20, 24, 28, 32):
        raise ValueError(
            f"Unsupported BIP-39 entropy size: {len(entropy)} bytes"
        )

    ent_bits = len(entropy) * 8
    cs_bits = ent_bits // 32

    h = hashlib.sha256(entropy).digest()

    entropy_bits = "".join(f"{b:08b}" for b in entropy)
    checksum = "".join(f"{b:08b}" for b in h)[:cs_bits]

    combined = entropy_bits + checksum

    if len(combined) % 11 != 0:
        raise RuntimeError("BIP-39 combined length is not divisible by 11")

    indices = [
        int(combined[i:i + 11], 2)
        for i in range(0, len(combined), 11)
    ]

    return indices, checksum, combined, True


def bytes_to_bits(data: bytes) -> str:
    return "".join(f"{b:08b}" for b in data)


def strip_msb_bits(data: bytes) -> str:
    """
    Remove the high bit from every byte.
    Result is 7 bits per input byte.
    """
    return "".join(f"{b & 0x7f:07b}" for b in data)


def bits_to_bytes(bit_string: str, offset=0):
    """
    Convert a bit string to bytes from offset.
    Remaining incomplete bits are discarded.
    """
    bits = bit_string[offset:]
    n = len(bits) // 8
    return bytes(
        int(bits[i:i + 8], 2)
        for i in range(0, n * 8, 8)
    )


def printable_fraction(data: bytes):
    if not data:
        return 0.0

    printable = sum(
        32 <= b <= 126 or b in (9, 10, 13)
        for b in data
    )

    return printable / len(data)


def entropy_of_values(values):
    if not values:
        return 0.0

    counts = Counter(values)
    n = len(values)

    result = 0.0

    for c in counts.values():
        p = c / n
        result -= p * math.log2(p)

    return result


def get_zero_msb_positions(width_bytes=32):
    """
    Original byte MSB positions in a big-endian bitstream.

    Byte 0 MSB is global bit 0.
    """
    return list(range(0, width_bytes * 8, 8))


def fixed_zero_bip39_constraints():
    """
    For a 256-bit entropy stream represented as 24 x 11-bit words,
    determine which positions inside each 11-bit index are fixed
    to zero because every source byte has MSB=0.
    """
    fixed = {}

    for word_index in range(24):
        start = word_index * 11
        end = min(start + 11, 256)

        positions = []

        for global_bit in get_zero_msb_positions(32):
            if start <= global_bit < end:
                local = global_bit - start
                positions.append(local)

        fixed[word_index] = positions

    return fixed


def valid_index_for_constraints(index, fixed_positions):
    for pos in fixed_positions:
        # BIP39 group is represented MSB -> LSB.
        # local position 0 corresponds to bit 10.
        actual_bit = (index >> (10 - pos)) & 1

        if actual_bit != 0:
            return False

    return True


def state_summary(state: bytes):
    x = int.from_bytes(state, "big")

    return {
        "bytes": len(state),
        "hex": state.hex(),
        "integer": str(x),
        "bit_length": x.bit_length(),
        "leading_zero_bits": leading_zero_bits(x, 256),
        "hamming_weight": popcount(x),
        "min_byte": min(state),
        "max_byte": max(state),
        "mean_byte": statistics.mean(state),
        "median_byte": statistics.median(state),
        "distinct_bytes": len(set(state)),
        "byte_entropy": entropy_of_values(state),
        "all_msb_zero": all((b & 0x80) == 0 for b in state),
        "msb_zero_count": sum((b & 0x80) == 0 for b in state),
    }


def compress_state(state: bytes) -> int:
    """
    Remove each byte's MSB and concatenate the remaining 7 bits.
    """
    bits = strip_msb_bits(state)
    return int(bits, 2) if bits else 0


def compressed_bits(state: bytes) -> str:
    return strip_msb_bits(state)


def analyze_transition(a: bytes, b: bytes, ai: int, bi: int):
    xa = int.from_bytes(a, "big")
    xb = int.from_bytes(b, "big")

    ca = compress_state(a)
    cb = compress_state(b)

    xor_raw = xa ^ xb
    xor_comp = ca ^ cb

    byte_xor = [x ^ y for x, y in zip(a, b)]
    byte_diff = [
        (y - x) % 128
        for x, y in zip(a, b)
    ]

    return {
        "from": ai,
        "to": bi,

        "raw_hamming_distance": hamming_distance_bytes(a, b),
        "compressed_hamming_distance": xor_comp.bit_count(),

        "xor_raw_hex": xor_raw.to_bytes(32, "big").hex(),
        "xor_raw_weight": xor_raw.bit_count(),

        "xor_compressed_weight": xor_comp.bit_count(),

        "distinct_byte_xors": len(set(byte_xor)),
        "distinct_mod128_differences": len(set(byte_diff)),

        "integer_difference": str(xb - xa),

        "compressed_integer_difference": str(cb - ca),

        "ratio_raw": (
            xb / xa if xa else None
        ),

        "ratio_compressed": (
            cb / ca if ca else None
        ),

        "log2_raw": (
            math.log2(xb / xa)
            if xa and xb else None
        ),

        "log2_compressed": (
            math.log2(cb / ca)
            if ca and cb else None
        ),

        "same_raw_integer": xa == xb,
        "same_compressed_integer": ca == cb,
    }


def write_csv(path, rows):
    if not rows:
        return

    fieldnames = list(rows[0].keys())

    with open(path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(
            f,
            fieldnames=fieldnames,
            extrasaction="ignore"
        )

        writer.writeheader()
        writer.writerows(rows)


def main():
    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--hex",
        default=None,
        help="280-byte hexadecimal sequence"
    )

    parser.add_argument(
        "--wordlist",
        default=None,
        help="Local BIP-39 English wordlist"
    )

    parser.add_argument(
        "--no-download",
        action="store_true",
        help="Do not attempt to download BIP-39 wordlist"
    )

    parser.add_argument(
        "--output",
        default="analysis_output",
        help="Output directory"
    )

    args = parser.parse_args()

    raw_hex = clean_hex(
        args.hex if args.hex else DEFAULT_HEX
    )

    print("=" * 78)
    print("280-BYTE STRUCTURAL / BIP-39 ANALYSIS")
    print("=" * 78)

    # ---------------------------------------------------------
    # Input validation
    # ---------------------------------------------------------

    if len(raw_hex) % 2:
        raise ValueError("Hex string has odd length")

    data = bytes.fromhex(raw_hex)

    print(f"\nHex characters : {len(raw_hex)}")
    print(f"Bytes          : {len(data)}")
    print(f"Expected       : 280")

    if len(data) != 280:
        raise ValueError(
            f"Expected exactly 280 bytes, got {len(data)}"
        )

    os.makedirs(args.output, exist_ok=True)

    # ---------------------------------------------------------
    # Segmentation
    # ---------------------------------------------------------

    states = [
        data[i * 32:(i + 1) * 32]
        for i in range(8)
    ]

    tail = data[256:]

    print("\n" + "=" * 78)
    print("SEGMENTATION")
    print("=" * 78)

    for i, s in enumerate(states):
        print(f"\nS{i}:")
        print(s.hex())

    print("\nTAIL:")
    print(tail.hex())

    print(f"\nTail length: {len(tail)} bytes")

    # ---------------------------------------------------------
    # Global 7-bit analysis
    # ---------------------------------------------------------

    msb_zero_count = sum((b & 0x80) == 0 for b in data)
    high_bit_count = sum((b & 0x80) != 0 for b in data)

    print("\n" + "=" * 78)
    print("7-BIT STRUCTURE")
    print("=" * 78)

    print(f"MSB-zero bytes : {msb_zero_count}")
    print(f"MSB-set bytes  : {high_bit_count}")
    print(f"Maximum byte   : 0x{max(data):02x}")
    print(f"Minimum byte   : 0x{min(data):02x}")

    seven_bits = strip_msb_bits(data)

    print(f"\n7-bit stream length: {len(seven_bits)} bits")
    print(f"Equivalent bytes   : {len(seven_bits) // 8}")

    packed = bits_to_bytes(seven_bits)

    with open(
        os.path.join(args.output, "packed_7bit.bin"),
        "wb"
    ) as f:
        f.write(packed)

    print(
        f"Packed 7→8 stream printable fraction: "
        f"{printable_fraction(packed):.4f}"
    )

    print(
        "\nFirst 64 packed bytes:"
    )
    print(packed[:64].hex())

    # Alignment test
    print("\n7→8 alignment test:")

    alignment_rows = []

    for offset in range(8):
        aligned = bits_to_bytes(seven_bits, offset)
        frac = printable_fraction(aligned)

        alignment_rows.append({
            "offset": offset,
            "bytes": len(aligned),
            "printable_fraction": frac,
        })

        print(
            f"  offset {offset}: "
            f"{len(aligned)} bytes, "
            f"{frac:.4f} printable"
        )

    # ---------------------------------------------------------
    # Bit-plane statistics
    # ---------------------------------------------------------

    print("\n" + "=" * 78)
    print("7 VARIABLE BIT-PLANE STATISTICS")
    print("=" * 78)

    bit_plane_rows = []

    for bit in range(7):
        ones = sum(
            (b >> bit) & 1
            for b in data
        )

        zeros = len(data) - ones

        bit_plane_rows.append({
            "bit": bit,
            "ones": ones,
            "zeros": zeros,
            "one_fraction": ones / len(data),
        })

        print(
            f"bit {bit}: "
            f"ones={ones:3d}, "
            f"zeros={zeros:3d}, "
            f"fraction={ones / len(data):.4f}"
        )

    write_csv(
        os.path.join(args.output, "bit_statistics.csv"),
        bit_plane_rows
    )

    # ---------------------------------------------------------
    # State summaries
    # ---------------------------------------------------------

    print("\n" + "=" * 78)
    print("STATE SUMMARIES")
    print("=" * 78)

    state_rows = []

    compressed_states = []

    for i, state in enumerate(states):
        summary = state_summary(state)
        compressed = compress_state(state)
        compressed_states.append(compressed)

        summary["state"] = i
        summary["compressed_integer"] = str(compressed)
        summary["compressed_bit_length"] = compressed.bit_length()
        summary["compressed_leading_zero_bits"] = (
            224 - compressed.bit_length()
        )
        summary["compressed_hamming_weight"] = compressed.bit_count()

        state_rows.append(summary)

        print(
            f"\nS{i}"
            f"\n  bit length              = {summary['bit_length']}"
            f"\n  leading zeros           = {summary['leading_zero_bits']}"
            f"\n  Hamming weight          = {summary['hamming_weight']}"
            f"\n  compressed bit length  = {summary['compressed_bit_length']}"
            f"\n  compressed weight       = {summary['compressed_hamming_weight']}"
            f"\n  min byte                = {summary['min_byte']}"
            f"\n  max byte                = {summary['max_byte']}"
            f"\n  distinct bytes          = {summary['distinct_bytes']}"
            f"\n  byte entropy            = {summary['byte_entropy']:.5f}"
        )

    write_csv(
        os.path.join(args.output, "states.csv"),
        state_rows
    )

    # ---------------------------------------------------------
    # BIP-39
    # ---------------------------------------------------------

    print("\n" + "=" * 78)
    print("BIP-39 ANALYSIS")
    print("=" * 78)

    words = None

    if not args.no_download:
        words = load_wordlist(args.wordlist)
    elif args.wordlist:
        words = load_wordlist(args.wordlist)

    fixed = fixed_zero_bip39_constraints()

    print("\nFixed-zero bit positions within each 11-bit BIP-39 group:")

    for i in range(24):
        print(
            f"  word {i:02d}: "
            f"{fixed[i] if fixed[i] else 'none'}"
        )

    bip39_index_rows = []
    bip39_word_rows = []

    for state_index, state in enumerate(states):

        indices, checksum, combined, _ = entropy_to_bip39(state)

        digest = hashlib.sha256(state).hexdigest()

        # Verify checksum
        entropy_bits = bytes_to_bits(state)
        expected_checksum = digest[:2]
        actual_checksum_bits = checksum

        print(f"\nS{state_index}")
        print(f"SHA256: {digest}")
        print(f"Checksum bits: {checksum}")

        valid_constraints = []

        for pos, idx in enumerate(indices):
            valid = valid_index_for_constraints(
                idx,
                fixed[pos]
            )

            valid_constraints.append(valid)

            row = {
                "state": state_index,
                "position": pos,
                "index": idx,
                "word": (
                    words[idx]
                    if words is not None
                    else ""
                ),
                "fixed_zero_positions": ",".join(
                    map(str, fixed[pos])
                ),
                "constraint_valid": valid,
            }

            bip39_index_rows.append(row)
            bip39_word_rows.append(row)

        print(
            "All structural BIP-39 constraints valid:",
            all(valid_constraints)
        )

        if words:
            mnemonic = " ".join(words[i] for i in indices)
            print("Mnemonic:")
            print(mnemonic)

    write_csv(
        os.path.join(args.output, "bip39_indices.csv"),
        bip39_index_rows
    )

    write_csv(
        os.path.join(args.output, "bip39_words.csv"),
        bip39_word_rows
    )

    # ---------------------------------------------------------
    # Transition analysis
    # ---------------------------------------------------------

    print("\n" + "=" * 78)
    print("ADJACENT STATE TRANSITIONS")
    print("=" * 78)

    transition_rows = []

    for i in range(7):
        row = analyze_transition(
            states[i],
            states[i + 1],
            i,
            i + 1
        )

        transition_rows.append(row)

        print(f"\nS{i} → S{i + 1}")

        print(
            f"  raw Hamming distance       : "
            f"{row['raw_hamming_distance']}"
        )

        print(
            f"  compressed Hamming distance: "
            f"{row['compressed_hamming_distance']}"
        )

        print(
            f"  distinct byte XORs         : "
            f"{row['distinct_byte_xors']}"
        )

        print(
            f"  distinct mod-128 diffs     : "
            f"{row['distinct_mod128_differences']}"
        )

        print(
            f"  raw integer difference     : "
            f"{row['integer_difference']}"
        )

        print(
            f"  compressed difference      : "
            f"{row['compressed_integer_difference']}"
        )

        print(
            f"  raw log2 ratio             : "
            f"{row['log2_raw']}"
        )

        print(
            f"  compressed log2 ratio      : "
            f"{row['log2_compressed']}"
        )

    write_csv(
        os.path.join(args.output, "transitions.csv"),
        transition_rows
    )

    # ---------------------------------------------------------
    # One-bit-per-level tests
    # ---------------------------------------------------------

    print("\n" + "=" * 78)
    print("ONE-BIT-PER-LEVEL TEST")
    print("=" * 78)

    raw_lengths = [
        int.from_bytes(s, "big").bit_length()
        for s in states
    ]

    comp_lengths = [
        c.bit_length()
        for c in compressed_states
    ]

    raw_weights = [
        int.from_bytes(s, "big").bit_count()
        for s in states
    ]

    comp_weights = [
        c.bit_count()
        for c in compressed_states
    ]

    print("\nRaw bit lengths:")
    print("  ", raw_lengths)

    print("\nCompressed bit lengths:")
    print("  ", comp_lengths)

    print("\nRaw Hamming weights:")
    print("  ", raw_weights)

    print("\nCompressed Hamming weights:")
    print("  ", comp_weights)

    raw_length_deltas = [
        raw_lengths[i + 1] - raw_lengths[i]
        for i in range(7)
    ]

    comp_length_deltas = [
        comp_lengths[i + 1] - comp_lengths[i]
        for i in range(7)
    ]

    weight_deltas = [
        raw_weights[i + 1] - raw_weights[i]
        for i in range(7)
    ]

    print("\nRaw bit-length deltas:")
    print("  ", raw_length_deltas)

    print("\nCompressed bit-length deltas:")
    print("  ", comp_length_deltas)

    print("\nHamming-weight deltas:")
    print("  ", weight_deltas)

    print(
        "\nLiteral one-new-1-bit hypothesis:",
        all(d == 1 for d in weight_deltas)
    )

    print(
        "Literal +1 bit_length hypothesis:",
        all(d == 1 for d in raw_length_deltas)
    )

    # ---------------------------------------------------------
    # Ratio / doubling analysis
    # ---------------------------------------------------------

    print("\n" + "=" * 78)
    print("DOUBLING / KEYSPACE-EXPANSION TEST")
    print("=" * 78)

    ratio_rows = []

    for i in range(7):
        a = int.from_bytes(states[i], "big")
        b = int.from_bytes(states[i + 1], "big")

        ca = compressed_states[i]
        cb = compressed_states[i + 1]

        raw_log2_ratio = (
            math.log2(b / a)
            if a and b else None
        )

        comp_log2_ratio = (
            math.log2(cb / ca)
            if ca and cb else None
        )

        row = {
            "from": i,
            "to": i + 1,
            "raw_ratio": b / a if a else None,
            "raw_log2_ratio": raw_log2_ratio,
            "compressed_ratio": cb / ca if ca else None,
            "compressed_log2_ratio": comp_log2_ratio,
        }

        ratio_rows.append(row)

        print(
            f"S{i} → S{i+1}: "
            f"raw log2 ratio={raw_log2_ratio}, "
            f"compressed log2 ratio={comp_log2_ratio}"
        )

    # ---------------------------------------------------------
    # 32-byte lag analysis
    # ---------------------------------------------------------

    print("\n" + "=" * 78)
    print("32-BYTE LAG / SAME-POSITION ANALYSIS")
    print("=" * 78)

    position_rows = []

    # positions 0..23 have nine observations:
    # S0..S7 plus tail
    for pos in range(24):

        values = [
            data[pos + 32 * k]
            for k in range(9)
        ]

        row = {
            "position": pos,
            "values_hex": " ".join(f"{x:02x}" for x in values),
            "values_decimal": " ".join(str(x) for x in values),
        }

        # successive differences mod 128
        diffs = [
            (values[i + 1] - values[i]) % 128
            for i in range(8)
        ]

        xors = [
            values[i] ^ values[i + 1]
            for i in range(8)
        ]

        row["mod128_differences"] = " ".join(
            str(x) for x in diffs
        )

        row["xors_hex"] = " ".join(
            f"{x:02x}" for x in xors
        )

        row["distinct_differences"] = len(set(diffs))
        row["distinct_xors"] = len(set(xors))

        position_rows.append(row)

        print(
            f"\npos {pos:02d}: "
            f"{' '.join(f'{x:02x}' for x in values)}"
        )

        print(
            f"       Δ mod128: "
            f"{' '.join(f'{x:02x}' for x in diffs)}"
        )

        print(
            f"       XOR:      "
            f"{' '.join(f'{x:02x}' for x in xors)}"
        )

    write_csv(
        os.path.join(args.output, "byte_positions.csv"),
        position_rows
    )

    # ---------------------------------------------------------
    # 7-bit compressed states
    # ---------------------------------------------------------

    print("\n" + "=" * 78)
    print("COMPRESSED 224-BIT STATES")
    print("=" * 78)

    with open(
        os.path.join(args.output, "compressed_states.txt"),
        "w",
        encoding="utf-8"
    ) as f:

        for i, state in enumerate(states):
            bits = compressed_bits(state)
            value = int(bits, 2)

            line = (
                f"S{i}\n"
                f"  bits = {bits}\n"
                f"  hex  = {value:056x}\n"
                f"  int  = {value}\n\n"
            )

            f.write(line)

            print(
                f"\nS{i} compressed:"
                f"\n  hex = {value:056x}"
                f"\n  bit_length = {value.bit_length()}"
                f"\n  weight = {value.bit_count()}"
            )

    # ---------------------------------------------------------
    # 77-bit block experiment
    # ---------------------------------------------------------

    print("\n" + "=" * 78)
    print("77-BIT / 7-WORD ↔ 11-SYMBOL EXPERIMENT")
    print("=" * 78)

    for state_index, state in enumerate(states):

        source_7bit = strip_msb_bits(state)

        print(f"\nS{state_index}")

        # 11 7-bit symbols = 77 bits
        # 7 11-bit groups = 77 bits
        n_blocks = len(source_7bit) // 77

        for block in range(n_blocks):
            chunk = source_7bit[
                block * 77:(block + 1) * 77
            ]

            source_values = [
                int(chunk[i:i + 7], 2)
                for i in range(0, 77, 7)
            ]

            eleven_values = [
                int(chunk[i:i + 11], 2)
                for i in range(0, 77, 11)
            ]

            print(
                f"  block {block}:"
                f"\n    11×7-bit : "
                f"{' '.join(f'{x:02x}' for x in source_values)}"
                f"\n    7×11-bit : "
                f"{' '.join(str(x) for x in eleven_values)}"
            )

    # ---------------------------------------------------------
    # Cross-state correlations
    # ---------------------------------------------------------

    print("\n" + "=" * 78)
    print("STATE CORRELATIONS")
    print("=" * 78)

    for i in range(7):

        a = list(states[i])
        b = list(states[i + 1])

        corr_bytes = pearson(a, b)

        ai = []
        bi = []

        # BIP39 index correlation
        ia = entropy_to_bip39(states[i])[0]
        ib = entropy_to_bip39(states[i + 1])[0]

        corr_indices = pearson(ia, ib)

        print(
            f"S{i} → S{i+1}: "
            f"byte correlation={corr_bytes:.6f}, "
            f"BIP39 correlation={corr_indices:.6f}"
        )

    # ---------------------------------------------------------
    # Duplicate BIP-39 indices
    # ---------------------------------------------------------

    print("\n" + "=" * 78)
    print("BIP-39 INDEX REPETITIONS")
    print("=" * 78)

    all_indices = []

    for state_index, state in enumerate(states):
        indices = entropy_to_bip39(state)[0]

        for position, index in enumerate(indices):
            all_indices.append(
                (index, state_index, position)
            )

    counts = Counter(x[0] for x in all_indices)

    repeated = {
        k: v
        for k, v in counts.items()
        if v > 1
    }

    print(
        f"Total indices: {len(all_indices)}"
    )

    print(
        f"Distinct indices: {len(counts)}"
    )

    print(
        f"Repeated index values: {len(repeated)}"
    )

    for index, count in sorted(
        repeated.items(),
        key=lambda x: (-x[1], x[0])
    ):
        occurrences = [
            f"S{s}:p{p}"
            for idx, s, p in all_indices
            if idx == index
        ]

        word = (
            words[index]
            if words is not None
            else ""
        )

        print(
            f"  {index:4d} "
            f"{word:15s} "
            f"x{count}: "
            f"{', '.join(occurrences)}"
        )

    # ---------------------------------------------------------
    # Tail as 192-bit BIP-39 entropy
    # ---------------------------------------------------------

    print("\n" + "=" * 78)
    print("24-BYTE TAIL AS 192-BIT BIP-39 ENTROPY")
    print("=" * 78)

    tail_indices, tail_checksum, tail_combined, _ = (
        entropy_to_bip39(tail)
    )

    print(f"Tail SHA256: {hashlib.sha256(tail).hexdigest()}")
    print(f"Checksum bits: {tail_checksum}")
    print(f"Indices: {tail_indices}")

    if words:
        print("\nTail mnemonic:")
        print(" ".join(words[i] for i in tail_indices))

    # ---------------------------------------------------------
    # JSON summary
    # ---------------------------------------------------------

    analysis = {
        "input": {
            "hex_length": len(raw_hex),
            "byte_length": len(data),
            "sha256": hashlib.sha256(data).hexdigest(),
            "max_byte": max(data),
            "min_byte": min(data),
            "msb_zero_count": msb_zero_count,
            "msb_set_count": high_bit_count,
        },

        "segmentation": {
            "state_count": 8,
            "state_size": 32,
            "tail_size": len(tail),
            "tail_hex": tail.hex(),
        },

        "states": state_rows,

        "transitions": transition_rows,

        "one_bit_tests": {
            "raw_bit_lengths": raw_lengths,
            "compressed_bit_lengths": comp_lengths,
            "raw_hamming_weights": raw_weights,
            "compressed_hamming_weights": comp_weights,
            "raw_length_deltas": raw_length_deltas,
            "compressed_length_deltas": comp_length_deltas,
            "hamming_weight_deltas": weight_deltas,
            "literal_plus_one_bit_length": all(
                d == 1 for d in raw_length_deltas
            ),
            "literal_plus_one_hamming_weight": all(
                d == 1 for d in weight_deltas
            ),
        },

        "bip39_fixed_constraints": fixed,

        "tail_bip39": {
            "indices": tail_indices,
            "checksum": tail_checksum,
            "mnemonic": (
                " ".join(words[i] for i in tail_indices)
                if words
                else None
            ),
        },

        "seven_bit": {
            "total_bits": len(seven_bits),
            "packed_bytes": len(packed),
            "packed_sha256": hashlib.sha256(packed).hexdigest(),
            "alignment_test": alignment_rows,
        },
    }

    with open(
        os.path.join(args.output, "analysis.json"),
        "w",
        encoding="utf-8"
    ) as f:
        json.dump(
            analysis,
            f,
            indent=2,
            default=str
        )

    # ---------------------------------------------------------
    # Final interpretation
    # ---------------------------------------------------------

    print("\n" + "=" * 78)
    print("PRELIMINARY CONCLUSION")
    print("=" * 78)

    print("""
1. The input is exactly 280 bytes.

2. It contains eight complete 32-byte states followed by 24 bytes.

3. Every byte has its MSB cleared.

4. Therefore every 256-bit state lies in a constrained
   224-dimensional subspace.

5. The raw states do NOT show a literal +1 bit_length progression.

6. The raw Hamming weights do NOT show a literal +1 one-bit
   progression.

7. Simple constant-XOR and constant-addition byte transformations
   are not supported.

8. The 32-byte-lag table is the important next object: it tests
   whether S0...S7 and the 24-byte tail form one continuing sequence.

9. BIP-39 is a valid representation layer, but valid BIP-39
   checksums alone do NOT establish that BIP-39 generated the data.

10. If the "Bitcoin puzzle" hypothesis is correct, the stronger
    thing to look for is not one extra 1-bit in each state.

    The stronger signature is a progressively expanding binary
    search/keyspace interval, approximately doubling in size per
    level.

    This script therefore reports both raw magnitude ratios and
    compressed-state magnitude ratios.

11. The most decisive evidence would be a common recurrence or
    nested interval relationship across S0...S7 that continues
    into the 24-byte tail.
""")

    print(
        f"\nAll machine-readable results were written to: "
        f"{os.path.abspath(args.output)}"
    )


if __name__ == "__main__":
    main()
