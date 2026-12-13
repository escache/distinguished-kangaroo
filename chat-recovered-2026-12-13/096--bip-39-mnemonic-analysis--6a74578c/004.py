# Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
# Conversation: BIP-39 Mnemonic Analysis
# Conversation ID: 6a74578c-27a8-83e8-badf-e5b78ea43ebd
# Created: 2026-08-06T09:44:47.057592+00:00  Concepts: BIP39/32/44 derivation; Bitcoin puzzles
# Export path: scripts/2093--bip-39-mnemonic-analysis--6a74578c-27a8-83e8-badf-e5b78ea43ebd/062.py  SHA256: ce503cdff5939e6a80a819695532ac6e4a2c37370079a8a18e2d45f9e0c8f3ac
#!/usr/bin/env python3

from mnemonic import Mnemonic


WORDS = Mnemonic("english").wordlist


# ============================================================
# SETTINGS
# ============================================================

KEY_BITS = 71

SHIFT = 256 - KEY_BITS


START_KEY = 1 << (KEY_BITS - 1)
END_KEY   = (1 << KEY_BITS) - 1


# ============================================================
# HELPERS
# ============================================================

def bits(x, n):
    return bin(x)[2:].zfill(n)



# ============================================================
# EMBED KEY INTO 256-BIT ENTROPY SPACE
# ============================================================

def key_to_entropy_range():

    low = START_KEY << SHIFT
    high = END_KEY << SHIFT

    return low, high



# ============================================================
# PREFIX -> 256 BIT RANGE
# ============================================================

def prefix_to_range(prefix):

    remaining = 256 - len(prefix)

    low = int(
        prefix + ("0" * remaining),
        2
    )

    high = int(
        prefix + ("1" * remaining),
        2
    )

    return low, high



def intersect(a,b):

    lo=max(a[0],b[0])
    hi=min(a[1],b[1])

    if lo > hi:
        return None

    return lo,hi



# ============================================================
# FIND WORDS VALID FOR CURRENT PREFIX
# ============================================================

def possible_words(current_range, depth, prefix):

    results=[]

    for idx in range(2048):

        word_bits = bits(idx,11)

        new_prefix = prefix + word_bits

        lo,hi = prefix_to_range(new_prefix)


        hit = intersect(
            current_range,
            (lo,hi)
        )


        if hit:

            results.append(
                (
                    idx,
                    WORDS[idx],
                    hit,
                    new_prefix
                )
            )


    return results



# ============================================================
# TREE WALK
# ============================================================

nodes=0


def walk(
        current_range,
        depth=0,
        prefix="",
        phrase=None):


    global nodes

    nodes += 1


    if phrase is None:
        phrase=[]


    if depth == 24:

        print("\nLEAF")
        print(" ".join(phrase))
        print(
            hex(current_range[0]),
            hex(current_range[1])
        )
        return


    choices = possible_words(
        current_range,
        depth,
        prefix
    )


    print(
        " "*depth,
        "WORD",
        depth+1,
        "choices:",
        len(choices)
    )


    for idx,word,rng,new_prefix in choices:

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
            new_prefix,
            phrase+[word]
        )



# ============================================================
# RUN
# ============================================================

if __name__ == "__main__":


    print(
        "BIP39 words:",
        len(WORDS)
    )


    entropy_range = key_to_entropy_range()


    print("\nEntropy range:")
    print(
        hex(entropy_range[0])
    )
    print(
        hex(entropy_range[1])
    )


    print("\nTREE\n")


    walk(
        entropy_range
    )


    print(
        "\nNodes:",
        nodes
    )
