# Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
# Conversation: Identical Keys Issue
# Conversation ID: 6a61d864-e404-83e8-88cc-8546f45036b6
# Created: 2026-07-23T09:01:53.658916+00:00  Concepts: Bitcoin puzzles; secp256k1 arithmetic
# Export path: scripts/2088--identical-keys-issue--6a61d864-e404-83e8-88cc-8546f45036b6/010.py  SHA256: fc269539483e084e2071520430d20734162ae28cb481abd578377774eb8d3f81
#!/usr/bin/env python3
"""
Deterministic Candidate Generator / Entropy Debugger

Features:
- High diffusion candidate generation
- Collision detection
- Uniqueness tracking
- Entropy analysis
- Progress statistics
"""

import time
import hashlib
import math
from collections import Counter


# ---------------------------------------------------------
# CONFIG
# ---------------------------------------------------------

BITS = 72
MASK = (1 << BITS) - 1


# ---------------------------------------------------------
# MIXING FUNCTION
# ---------------------------------------------------------

def mix64(x: int) -> int:
    """
    SplitMix-style avalanche mixer.
    Small input changes produce large output changes.
    """

    x &= 0xffffffffffffffff

    x ^= x >> 30
    x = (x * 0xbf58476d1ce4e5b9) & 0xffffffffffffffff

    x ^= x >> 27
    x = (x * 0x94d049bb133111eb) & 0xffffffffffffffff

    x ^= x >> 31

    return x


def generate_candidate(stream_id: int, index: int) -> int:

    seed = (
        (stream_id * 0x9E3779B97F4A7C15)
        ^
        (index * 0xBF58476D1CE4E5B9)
    )

    a = mix64(seed)

    b = mix64(a ^ 0xDEADBEEFCAFEBABE)

    candidate = ((a << 8) ^ b) & MASK

    return candidate


# ---------------------------------------------------------
# ENTROPY
# ---------------------------------------------------------

def shannon_entropy(values):

    counts = Counter(values)

    total = len(values)

    entropy = 0

    for c in counts.values():
        p = c / total
        entropy -= p * math.log2(p)

    return entropy


def byte_distribution(values):

    data = []

    for v in values:
        for i in range(9):
            data.append((v >> (i * 8)) & 0xff)

    return data


# ---------------------------------------------------------
# TEST RUN
# ---------------------------------------------------------

def run(samples=100000):

    print("=" * 80)
    print("Candidate Generator Entropy Test")
    print("=" * 80)

    start = time.time()

    seen = set()
    candidates = []

    duplicates = 0


    for i in range(samples):

        c = generate_candidate(
            stream_id=1,
            index=i
        )

        if c in seen:
            duplicates += 1
        else:
            seen.add(c)

        candidates.append(c)


        if i == 0 or i % 10000 == 0:

            elapsed = time.time() - start

            print(
                f"[{i:8,}] "
                f"Unique: {len(seen):8,} "
                f"Duplicates: {duplicates:8,} "
                f"Speed: {i/max(elapsed,1):,.0f}/sec"
            )


    elapsed = time.time() - start

    print()
    print("=" * 80)
    print("RESULTS")
    print("=" * 80)

    print(f"Samples       : {samples:,}")
    print(f"Unique        : {len(seen):,}")
    print(f"Duplicates    : {duplicates:,}")
    print(
        f"Collision rate: "
        f"{duplicates / samples:.8%}"
    )

    entropy = shannon_entropy(
        byte_distribution(candidates)
    )

    print(
        f"Byte entropy  : "
        f"{entropy:.4f}"
    )

    print("=" * 80)


if __name__ == "__main__":
    run(100000)
