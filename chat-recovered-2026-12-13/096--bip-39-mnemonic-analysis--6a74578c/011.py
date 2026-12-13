# Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
# Conversation: BIP-39 Mnemonic Analysis
# Conversation ID: 6a74578c-27a8-83e8-badf-e5b78ea43ebd
# Created: 2026-08-06T09:44:47.057592+00:00  Concepts: BIP39/32/44 derivation; Bitcoin puzzles
# Export path: scripts/2093--bip-39-mnemonic-analysis--6a74578c-27a8-83e8-badf-e5b78ea43ebd/129.py  SHA256: 69b72a18c853e8874ec6fc16998fca2455da41579d8ddad434a82f20075930f2
#!/usr/bin/env python3

"""
Recursive puzzle-width mnemonic recommendation tree

Model:

Current key range
        |
        v
Determine effective bit width
        |
        v
Lookup solved puzzle of that width
        |
        v
Use its mnemonic words as recommendation pool
        |
        v
Reduce range
        |
        v
Repeat
"""


import json
import math


# ============================================================
# LOAD SOLVED PUZZLES
# ============================================================

with open("solved_puzzles.json") as f:
    PUZZLES = json.load(f)



# ============================================================
# RANGE HELPERS
# ============================================================

def effective_bits(low, high):

    size = high - low + 1

    return math.ceil(
        math.log2(size)
    )



def overlap(a,b):

    lo=max(a[0],b[0])
    hi=min(a[1],b[1])

    if lo <= hi:
        return lo,hi

    return None



# ============================================================
# GET PUZZLE REFERENCE
# ============================================================

def get_reference_puzzle(low,high):

    width = effective_bits(
        low,
        high
    )


    key=str(width)


    if key not in PUZZLES:
        return None


    return PUZZLES[key]



# ============================================================
# WORD RANGE MODEL
# ============================================================

def word_interval(
        low,
        high,
        word_position):


    """
    Approximate partitioning of current
    range by mnemonic order.

    The reference puzzle provides
    candidate word ordering.
    """


    size = high-low+1


    bucket = size // 2048


    start = low + (
        word_position * bucket
    )


    if word_position == 2047:

        end = high

    else:

        end = (
            start +
            bucket -
            1
        )


    return start,end



# ============================================================
# REDUCE RANGE USING WORD
# ============================================================

def reduce_range(
        low,
        high,
        word_index):


    return word_interval(
        low,
        high,
        word_index
    )



# ============================================================
# RECURSIVE SEARCH
# ============================================================

nodes=0


def walk(
        low,
        high,
        path,
        depth,
        max_depth=12):


    global nodes

    nodes += 1


    width = effective_bits(
        low,
        high
    )


    print(
        "\n"*0,
        " "*depth,
        "WIDTH:",
        width,
        "RANGE:",
        hex(low),
        hex(high)
    )


    if depth >= max_depth:
        return



    reference = get_reference_puzzle(
        low,
        high
    )


    if not reference:

        print(
            "No solved puzzle reference for width",
            width
        )

        return



    words = reference["words"]


    print(
        " "*depth,
        "REFERENCE WORD POOL:",
        words
    )


    for idx,word in enumerate(words):


        child = reduce_range(
            low,
            high,
            idx
        )


        if child[0] <= child[1]:


            print(
                " "*depth,
                "WORD:",
                word,
                "=>",
                hex(child[0]),
                hex(child[1])
            )


            walk(
                child[0],
                child[1],
                path+[word],
                depth+1,
                max_depth
            )



# ============================================================
# START
# ============================================================

if __name__ == "__main__":


    # Example puzzle 71

    START = 0x400000000000000000
    END   = 0x7fffffffffffffffff


    walk(
        START,
        END,
        [],
        0
    )


    print(
        "\nNodes:",
        nodes
    )
