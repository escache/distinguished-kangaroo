# Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
# Conversation: BIP-39 Mnemonic Analysis
# Conversation ID: 6a74578c-27a8-83e8-badf-e5b78ea43ebd
# Created: 2026-08-06T09:44:47.057592+00:00  Concepts: BIP39/32/44 derivation; Bitcoin puzzles
# Export path: scripts/2093--bip-39-mnemonic-analysis--6a74578c-27a8-83e8-badf-e5b78ea43ebd/059.py  SHA256: 362c2d20f9d56d7a0af8b1fd6ba56f39a3f290cea79c30eac3b886cc13be0255
#!/usr/bin/env python3

"""
BIP39 constrained tree explorer

Correct model:

[key range]
      |
      v
embed into 256-bit entropy
      |
      v
BIP39 11-bit MSB words

Example:
Puzzle 71

000000....000
       |
       +---- 71-bit key

"""

from hashlib import sha256
from mnemonic import Mnemonic


WORDS = Mnemonic("english").wordlist


# ============================================================
# SETTINGS
# ============================================================

KEY_BITS = 71

START = 1 << (KEY_BITS - 1)
END   = (1 << KEY_BITS) - 1


# ============================================================
# BIT HELPERS
# ============================================================

def bits(value, size):
    return bin(value)[2:].zfill(size)


def bit_to_int(b):
    return int(b,2)



# ============================================================
# EMBED KEY INTO 256-BIT ENTROPY
# ============================================================

def key_to_entropy_bits(key):

    return bits(
        key,
        256
    )



# ============================================================
# BIP39 CHECKSUM
# ============================================================

def checksum(entropy):

    raw = entropy.to_bytes(
        32,
        "big"
    )

    digest = sha256(raw).digest()

    return bits(
        digest[0],
        8
    )



# ============================================================
# WORD EXTRACTION
# ============================================================

def word_bits_from_entropy(
        entropy_bits,
        word_number):

    start = word_number * 11

    return entropy_bits[
        start:start+11
    ]



# ============================================================
# BUILD PREFIX RANGE
# ============================================================

def prefix_range(prefix):

    missing = 256 - len(prefix)

    low = int(
        prefix + "0"*missing,
        2
    )

    high = int(
        prefix + "1"*missing,
        2
    )

    return low, high



# ============================================================
# KEY RANGE TO ENTROPY RANGE
# ============================================================

def entropy_range():

    return (
        START,
        END
    )



# ============================================================
# WORD POSSIBILITY
# ============================================================

def possible_words(
        current_range,
        word_number):

    results=[]


    for idx in range(2048):

        word_bits = bits(
            idx,
            11
        )


        # Position inside 256-bit entropy

        prefix_start = word_number * 11


        prefix = (
            "0"*prefix_start
            +
            word_bits
        )


        low,high = prefix_range(prefix)


        # intersection

        lo=max(
            low,
            current_range[0]
        )

        hi=min(
            high,
            current_range[1]
        )


        if lo <= hi:

            results.append(
                (
                    idx,
                    WORDS[idx],
                    (lo,hi)
                )
            )


    return results



# ============================================================
# TREE
# ============================================================

nodes=0


def walk(
        current_range,
        depth=0,
        phrase=None,
        max_depth=24):


    global nodes

    nodes += 1


    if phrase is None:
        phrase=[]


    if depth == max_depth:

        print("\nLEAF")
        print(
            " ".join(phrase)
        )

        print(
            hex(current_range[0]),
            hex(current_range[1])
        )

        return



    choices = possible_words(
        current_range,
        depth
    )


    print(
        " "*depth,
        "WORD",
        depth+1,
        len(choices),
        "choices"
    )


    for idx,word,rng in choices:


        print(
            " "*depth,
            idx,
            word,
            hex(rng[0]),
            hex(rng[1])
        )


        walk(
            rng,
            depth+1,
            phrase+[word],
            max_depth
        )



# ============================================================
# RUN
# ============================================================

if __name__=="__main__":


    print(
        "BIP39 words:",
        len(WORDS)
    )


    print(
        "Key range:"
    )

    print(
        hex(START)
    )

    print(
        hex(END)
    )


    print("\nTREE\n")


    walk(
        entropy_range()
    )


    print(
        "\nNodes:",
        nodes
    )
