# Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
# Conversation: BIP-39 Mnemonic Analysis
# Conversation ID: 6a74578c-27a8-83e8-badf-e5b78ea43ebd
# Created: 2026-08-06T09:44:47.057592+00:00  Concepts: BIP39/32/44 derivation; Bitcoin puzzles
# Export path: scripts/2093--bip-39-mnemonic-analysis--6a74578c-27a8-83e8-badf-e5b78ea43ebd/050.py  SHA256: ea61f7dfe3ad520b8dd6bde378751e6070f32a63e14ccfdad92dbf3a1813913c
#!/usr/bin/env python3

"""
BIP-39 constrained mnemonic tree explorer

Purpose:
    Explore possible BIP-39 word paths for a restricted key interval.

Uses:
    pip install mnemonic

Notes:
    - BIP-39 words are 11-bit indices.
    - Search is performed by interval intersection.
    - This version is a correctness/reference implementation.
"""

from hashlib import sha256
from mnemonic import Mnemonic


# ============================================================
# BIP39 WORDLIST
# ============================================================

WORDS = Mnemonic("english").wordlist


# ============================================================
# BIT HELPERS
# ============================================================

def int_to_bits(value, size):
    return bin(value)[2:].zfill(size)


def bits_to_int(bits):
    return int(bits, 2)


# ============================================================
# BIP39 CHECKSUM
# ============================================================

def checksum_bits(entropy):

    entropy_bytes = entropy.to_bytes(32, "big")

    digest = sha256(entropy_bytes).digest()

    checksum_length = 8

    return int_to_bits(
        digest[0],
        8
    )[:checksum_length]


# ============================================================
# BUILD 264-BIT BIP39 STREAM
# ============================================================

def bip39_stream(entropy):

    entropy_part = int_to_bits(
        entropy,
        256
    )

    checksum = checksum_bits(
        entropy
    )

    return entropy_part + checksum



# ============================================================
# 11-BIT WORD EXTRACTION
# ============================================================

def word_from_stream(stream, position):

    start = position * 11

    chunk = stream[start:start+11]

    if len(chunk) != 11:
        return None

    return bits_to_int(chunk)



# ============================================================
# INTERVAL FUNCTIONS
# ============================================================

def intersect(a, b):

    low = max(a[0], b[0])
    high = min(a[1], b[1])

    if low > high:
        return None

    return low, high



def prefix_interval(prefix):

    remaining = 256 - len(prefix)

    low = bits_to_int(
        prefix + ("0" * remaining)
    )

    high = bits_to_int(
        prefix + ("1" * remaining)
    )

    return low, high



# ============================================================
# WORD PREFIX INTERVAL
# ============================================================

def word_interval(word_index, depth):

    """
    Returns the entropy interval matching
    this 11-bit BIP39 word at this position.
    """

    bits = int_to_bits(
        word_index,
        11
    )

    prefix_length = (depth + 1) * 11

    prefix = bits

    return prefix_interval(prefix)



# ============================================================
# FIND VALID WORDS
# ============================================================

def valid_words(current_range, depth):

    results = []

    for idx in range(2048):

        candidate = word_interval(
            idx,
            depth
        )

        hit = intersect(
            current_range,
            candidate
        )

        if hit:

            results.append(
                {
                    "index": idx,
                    "word": WORDS[idx],
                    "range": hit
                }
            )

    return results



# ============================================================
# TREE WALKER
# ============================================================

nodes = 0


def walk(
    current_range,
    depth=0,
    phrase=None,
    max_depth=24
):

    global nodes

    nodes += 1

    if phrase is None:
        phrase=[]


    if depth >= max_depth:

        print("\nLEAF")
        print(
            " ".join(phrase)
        )

        print(
            "Range:",
            hex(current_range[0]),
            "-",
            hex(current_range[1])
        )

        return



    choices = valid_words(
        current_range,
        depth
    )


    print(
        "  "*depth,
        f"WORD {depth+1}:",
        len(choices),
        "possibilities"
    )


    for item in choices:

        idx = item["index"]
        word = item["word"]
        rng = item["range"]


        print(
            "  "*depth,
            f"{idx:4}",
            word,
            hex(rng[0]),
            "-",
            hex(rng[1])
        )


        walk(
            rng,
            depth+1,
            phrase+[word],
            max_depth
        )



# ============================================================
# MAIN
# ============================================================

if __name__ == "__main__":


    print(
        "Loaded BIP39 words:",
        len(WORDS)
    )


    # --------------------------------------------------------
    # CHANGE THIS RANGE
    #
    # Puzzle 71 example:
    #
    # 2^70 <= key < 2^71
    #
    # --------------------------------------------------------

    START = 1 << 70
    END   = (1 << 71) - 1


    print(
        "\nStarting range:"
    )

    print(
        hex(START)
    )

    print(
        hex(END)
    )


    print(
        "\nBeginning tree..."
    )


    walk(
        (
            START,
            END
        ),

        max_depth=24
    )


    print(
        "\nNodes explored:",
        nodes
    )
