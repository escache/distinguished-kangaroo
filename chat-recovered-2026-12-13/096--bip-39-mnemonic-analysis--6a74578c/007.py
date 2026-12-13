# Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
# Conversation: BIP-39 Mnemonic Analysis
# Conversation ID: 6a74578c-27a8-83e8-badf-e5b78ea43ebd
# Created: 2026-08-06T09:44:47.057592+00:00  Concepts: BIP39/32/44 derivation; Bitcoin puzzles
# Export path: scripts/2093--bip-39-mnemonic-analysis--6a74578c-27a8-83e8-badf-e5b78ea43ebd/080.py  SHA256: 0b37de9c4be82a5ffbfbd50146cf9000b6c7a257e58e566e3583470d627041ba
#!/usr/bin/env python3

"""
BIP39 Keyspace Range Tree

Recursive interval reduction.

Model:

KEY RANGE
    |
    +--> word bucket
             |
             +--> reduced key range
                       |
                       +--> next word bucket

NOT:
entropy prefix matching

"""


from mnemonic import Mnemonic


WORDS = Mnemonic("english").wordlist


# ============================================================
# SETTINGS
# ============================================================

KEY_BITS = 71


START = 1 << (KEY_BITS - 1)
END   = (1 << KEY_BITS) - 1


# BIP39 relevant word bits

WORD_BITS = 11



# ============================================================
# HELPERS
# ============================================================

def bits(x,n):
    return bin(x)[2:].zfill(n)



def overlap(a,b):

    low=max(a[0],b[0])
    high=min(a[1],b[1])

    if low > high:
        return None

    return low,high



# ============================================================
# RANGE REPRESENTATION OF A WORD
# ============================================================

def word_range(
        low,
        high,
        bit_position,
        word_index):

    """
    Find numbers in [low,high]
    where the next 11 bits equal word_index.

    bit_position:
        counted from MSB of the key
    """


    target = bits(
        word_index,
        WORD_BITS
    )


    result_low = None
    result_high = None


    # remaining key width

    remaining = KEY_BITS - bit_position - WORD_BITS


    if remaining < 0:
        return None



    # construct the minimum and maximum
    # numbers having this prefix

    prefix_start = bit_position


    total_suffix = remaining



    min_bits = (
        target +
        ("0"*total_suffix)
    )


    max_bits = (
        target +
        ("1"*total_suffix)
    )


    child_low = int(
        min_bits,
        2
    )


    child_high = int(
        max_bits,
        2
    )


    return overlap(
        (low,high),
        (child_low,child_high)
    )



# ============================================================
# FIND NEXT WORDS
# ============================================================

def next_words(
        low,
        high,
        bit_position):


    results=[]


    for idx in range(2048):


        r = word_range(
            low,
            high,
            bit_position,
            idx
        )


        if r:

            results.append(
                (
                    idx,
                    WORDS[idx],
                    r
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
        bit_position,
        phrase,
        depth):


    global nodes

    nodes += 1



    if bit_position >= KEY_BITS:

        print("\nFOUND PATH")

        print(
            " ".join(phrase)
        )

        print(
            hex(low),
            hex(high)
        )

        return



    choices = next_words(
        low,
        high,
        bit_position
    )


    print(
        " "*depth,
        "bits",
        bit_position,
        "range",
        hex(low),
        hex(high),
        "choices",
        len(choices)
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
            rng[0],
            rng[1],
            bit_position + WORD_BITS,
            phrase+[word],
            depth+1
        )



# ============================================================
# RUN
# ============================================================

if __name__ == "__main__":


    print()

    print(
        "KEY RANGE"
    )

    print(
        hex(START)
    )

    print(
        hex(END)
    )


    print()

    print(
        "START TREE"
    )


    walk(
        START,
        END,
        0,
        [],
        0
    )


    print()

    print(
        "NODES:",
        nodes
    )
