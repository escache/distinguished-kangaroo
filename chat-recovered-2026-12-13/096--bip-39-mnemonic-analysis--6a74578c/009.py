# Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
# Conversation: BIP-39 Mnemonic Analysis
# Conversation ID: 6a74578c-27a8-83e8-badf-e5b78ea43ebd
# Created: 2026-08-06T09:44:47.057592+00:00  Concepts: BIP39/32/44 derivation; Bitcoin puzzles
# Export path: scripts/2093--bip-39-mnemonic-analysis--6a74578c-27a8-83e8-badf-e5b78ea43ebd/103.py  SHA256: 9ed83322b563ccc7e1c1e2fda9b7fec7935a844ae5f0cff20c7e83562a2783a1
#!/usr/bin/env python3

"""
Recursive keyspace -> mnemonic word range reducer

Model:

Current key interval
        |
        v
Find words compatible with this interval
        |
        v
Each word creates smaller key interval
        |
        v
Repeat


This is NOT direct BIP39 sequential decoding.
"""


from mnemonic import Mnemonic
from math import ceil, log2


WORDS = Mnemonic("english").wordlist


# ============================================================
# SETTINGS
# ============================================================

KEY_BITS = 71

START = 1 << (KEY_BITS - 1)
END   = (1 << KEY_BITS) - 1


WORD_BITS = 11



# ============================================================
# HELPERS
# ============================================================

def bitlen_range(low, high):

    size = high - low + 1

    return ceil(log2(size))



def bits(value, length):

    return bin(value)[2:].zfill(length)



def intersect(a,b):

    lo=max(a[0],b[0])
    hi=min(a[1],b[1])

    if lo <= hi:
        return lo,hi

    return None



# ============================================================
# WORD -> RANGE
# ============================================================

def word_bucket(
        low,
        high,
        word_index,
        active_bits):


    """
    Split current range according to
    next 11 bits of the active keyspace.

    """


    if active_bits <= WORD_BITS:

        prefix_bits = active_bits

        word = word_index >> (WORD_BITS-active_bits)

        bucket_size = 1

    else:

        prefix_bits = WORD_BITS

        word = word_index

        remaining = active_bits-WORD_BITS

        bucket_size = 1 << remaining



    min_value = word << (active_bits-prefix_bits)

    max_value = (
        min_value +
        bucket_size -
        1
    )


    return intersect(
        (low,high),
        (min_value,max_value)
    )



# ============================================================
# FIND WORDS FOR CURRENT RANGE
# ============================================================

def possible_words(
        low,
        high):


    active_bits = bitlen_range(
        low,
        high
    )


    results=[]


    for i in range(2048):

        r = word_bucket(
            low,
            high,
            i,
            active_bits
        )


        if r:

            results.append(
                (
                    i,
                    WORDS[i],
                    r,
                    active_bits
                )
            )


    return results



# ============================================================
# TREE
# ============================================================

nodes=0


def walk(
        low,
        high,
        path,
        depth,
        max_depth=10):


    global nodes

    nodes += 1


    active_bits = bitlen_range(
        low,
        high
    )


    print(
        "\n"*0,
        "  "*depth,
        f"Range bits={active_bits}",
        hex(low),
        "-",
        hex(high)
    )


    if depth >= max_depth:
        return



    choices = possible_words(
        low,
        high
    )


    print(
        "  "*depth,
        "Words:",
        len(choices)
    )


    for idx,word,rng,bitsize in choices:


        print(
            "  "*depth,
            idx,
            word,
            "=>",
            hex(rng[0]),
            hex(rng[1]),
            "bits:",
            bitlen_range(
                rng[0],
                rng[1]
            )
        )


        walk(
            rng[0],
            rng[1],
            path+[word],
            depth+1,
            max_depth
        )



# ============================================================
# RUN
# ============================================================

if __name__ == "__main__":


    print(
        "Starting range:"
    )

    print(
        hex(START)
    )

    print(
        hex(END)
    )


    walk(
        START,
        END,
        [],
        0,
        8
    )


    print()

    print(
        "Nodes:",
        nodes
    )
