# Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
# Conversation: Bitcoin Puzzle Analysis
# Conversation ID: 6a7cf32d-d9f0-83e8-aa8b-a567731c16cf
# Created: 2026-08-12T22:26:56.147397+00:00  Concepts: Bitcoin puzzles
# Export path: scripts/2111--bitcoin-puzzle-analysis--6a7cf32d-d9f0-83e8-aa8b-a567731c16cf/002.py  SHA256: 69bf3abcedcbc7b65860d24e975351d9288134f3b2eed0f9bb0e2c7cf2ef5cde
#!/usr/bin/env python3
"""
Bitcoin Puzzle #140
Exhaustive integer-power candidate generator

Hypothesis:
    k = R^e

Exponent range:
    e = 7 .. 12

Puzzle interval:
    2^139 <= k < 2^140

This program exhaustively enumerates every integer R for which R^e
falls inside the #140 interval.

It does NOT perform private-key recovery or wallet/address cracking.
"""

from pathlib import Path
from math import ceil

# ============================================================
# CONFIGURATION
# ============================================================

LOW = 1 << 139
HIGH = 1 << 140

EXPONENTS = range(7, 13)

OUTFILE = Path("puzzle140_power_candidates.txt")


# ============================================================
# INTEGER ROOT UTILITIES
# ============================================================

def integer_nth_root(x: int, n: int) -> int:
    """
    Return floor(x ** (1/n)) exactly using integer arithmetic.
    """

    if x < 0:
        raise ValueError("x must be non-negative")

    if x in (0, 1):
        return x

    # Initial approximation.
    r = 1 << ((x.bit_length() + n - 1) // n)

    # Newton iteration.
    while True:
        nr = ((n - 1) * r + x // pow(r, n - 1)) // n

        if nr >= r:
            break

        r = nr

    # Correct rounding.
    while pow(r + 1, n) <= x:
        r += 1

    while pow(r, n) > x:
        r -= 1

    return r


def ceil_nth_root(x: int, n: int) -> int:
    """
    Return ceil(x ** (1/n)) exactly.
    """

    r = integer_nth_root(x, n)

    if pow(r, n) < x:
        r += 1

    return r


# ============================================================
# ROOT INTERVAL
# ============================================================

def power_root_interval(low: int, high: int, e: int):
    """
    Find every integer R satisfying:

        low <= R^e < high
    """

    r_min = ceil_nth_root(low, e)

    # Need R^e < high.
    r_max = integer_nth_root(high - 1, e)

    if r_min > r_max:
        return None

    return r_min, r_max


# ============================================================
# CANDIDATE GENERATION
# ============================================================

def generate_candidates():

    total = 0

    with OUTFILE.open("w") as f:

        f.write("# Bitcoin Puzzle #140\n")
        f.write("# Integer-power hypothesis: k = R^e\n")
        f.write("# Interval: 2^139 <= k < 2^140\n")
        f.write("#\n")

        for e in EXPONENTS:

            interval = power_root_interval(LOW, HIGH, e)

            if interval is None:
                continue

            r_min, r_max = interval

            count = r_max - r_min + 1
            total += count

            print()
            print("=" * 70)
            print(f"e = {e}")
            print(f"R minimum = {r_min}")
            print(f"R maximum = {r_max}")
            print(f"Candidates = {count:,}")
            print("=" * 70)

            for R in range(r_min, r_max + 1):

                k = pow(R, e)

                # Defensive verification.
                if not (LOW <= k < HIGH):
                    raise RuntimeError(
                        f"Interval error: e={e}, R={R}"
                    )

                line = (
                    f"e={e} "
                    f"R={R} "
                    f"R_hex=0x{R:x} "
                    f"k=0x{k:064x}\n"
                )

                f.write(line)

            print(
                f"Generated {count:,} candidates for e={e}"
            )

    return total


# ============================================================
# SUMMARY
# ============================================================

def print_summary():

    print()
    print("=" * 70)
    print("PUZZLE #140 INTEGER-POWER SEARCH SPACE")
    print("=" * 70)

    total = 0

    for e in EXPONENTS:

        interval = power_root_interval(LOW, HIGH, e)

        if interval is None:
            continue

        r_min, r_max = interval
        count = r_max - r_min + 1

        total += count

        print(
            f"e={e:2d}  "
            f"R={r_min:,}..{r_max:,}  "
            f"count={count:,}"
        )

    print("-" * 70)
    print(f"TOTAL CANDIDATES: {total:,}")
    print(f"Output file:      {OUTFILE}")
    print("=" * 70)


# ============================================================
# MAIN
# ============================================================

def main():

    print("=" * 70)
    print("BITCOIN PUZZLE #140")
    print("EXHAUSTIVE INTEGER-POWER CANDIDATE GENERATOR")
    print("=" * 70)

    print()
    print(f"LOW : 0x{LOW:064x}")
    print(f"HIGH: 0x{HIGH:064x}")

    print_summary()

    print()
    print("Generating candidates...")

    total = generate_candidates()

    print()
    print("=" * 70)
    print("GENERATION COMPLETE")
    print("=" * 70)
    print(f"Candidates generated: {total:,}")
    print(f"Saved to: {OUTFILE}")
    print("=" * 70)


if __name__ == "__main__":
    main()
