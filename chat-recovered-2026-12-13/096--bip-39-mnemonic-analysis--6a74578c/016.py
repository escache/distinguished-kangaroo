# Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
# Conversation: BIP-39 Mnemonic Analysis
# Conversation ID: 6a74578c-27a8-83e8-badf-e5b78ea43ebd
# Created: 2026-08-06T09:44:47.057592+00:00  Concepts: BIP39/32/44 derivation; Bitcoin puzzles
# Export path: scripts/2093--bip-39-mnemonic-analysis--6a74578c-27a8-83e8-badf-e5b78ea43ebd/168.py  SHA256: 4688988e31c31134d5697c6f837f06a4b7a383fc09559da611e221cf564ad9f9
#!/usr/bin/env python3

"""
Recursive puzzle-width mnemonic range explorer

Model:

current key range
        |
        v
calculate remaining bit width
        |
        v
find solved puzzle with same width
        |
        v
use mnemonic as next word pool
        |
        v
reduce range
        |
        v
repeat

No padding.
No fixed BIP39 offsets.
"""


import math



# ============================================================
# EMBEDDED SOLVED PUZZLE DATABASE
#
# Add solved puzzles here.
#
# key = puzzle width
#
# ============================================================


PUZZLES = {

    71:
    {
        "key":
        0x6d9392a16883f90903d5f78da57af07eb2,

        "mnemonic":
        [
            "abandon",
            "abandon",
            "abandon",
            "abandon",
            "abandon",
            "abandon",
            "abandon",
            "abandon",
            "abandon",
            "abandon",
            "abandon",
            "absorb",
            "sun",
            "sing",
            "magnet",
            "away",
            "wheat",
            "embody",
            "wagon",
            "useful",
            "surprise",
            "sad",
            "season",
            "stool"
        ]
    },


    # Add more solved widths here:
    #
    # 70:{...},
    # 69:{...},
    # 68:{...},

}



# ============================================================
# BIT WIDTH
# ============================================================


def bit_width(low, high):

    size = high-low+1

    return math.ceil(
        math.log2(size)
    )



# ============================================================
# RANGE INTERSECTION
# ============================================================


def intersect(a,b):

    low=max(
        a[0],
        b[0]
    )

    high=min(
        a[1],
        b[1]
    )


    if low<=high:

        return (
            low,
            high
        )

    return None



# ============================================================
# MATCHING PUZZLE WIDTH
# ============================================================


def reference_puzzle(low,high):

    width=bit_width(
        low,
        high
    )

    return PUZZLES.get(
        width
    )



# ============================================================
# WORD -> RANGE
#
# Temporary model:
# words divide the current range.
#
# Replace later with exact
# solved-puzzle mappings.
#
# ============================================================


def apply_word(
        low,
        high,
        word_index,
        count):


    size=high-low+1


    child_low = (
        low +
        (size*word_index)//count
    )


    child_high = (
        low +
        (size*(word_index+1))//count
        -1
    )


    if word_index==count-1:
        child_high=high


    return (
        child_low,
        child_high
    )



# ============================================================
# GET NEXT WORDS
# ============================================================


def next_words(low,high):


    puzzle=reference_puzzle(
        low,
        high
    )


    if puzzle is None:

        return []



    words=puzzle["mnemonic"]


    results=[]


    for i,word in enumerate(words):


        r=apply_word(
            low,
            high,
            i,
            len(words)
        )


        results.append(
            (
                word,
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
        path,
        depth=0,
        max_depth=8):


    global nodes

    nodes+=1


    width=bit_width(
        low,
        high
    )


    print()

    print(
        " "*depth,
        "WIDTH:",
        width
    )

    print(
        " "*depth,
        hex(low),
        "-",
        hex(high)
    )


    if depth>=max_depth:
        return



    children=next_words(
        low,
        high
    )


    print(
        " "*depth,
        "Candidates:",
        len(children)
    )


    for word,rng in children:


        print(
            " "*depth,
            word,
            "=>",
            hex(rng[0]),
            hex(rng[1])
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


if __name__=="__main__":


    START=0x400000000000000000

    END=0x7fffffffffffffffff


    print(
        "Starting"
    )

    print(
        "Width:",
        bit_width(START,END)
    )


    walk(
        START,
        END,
        []
    )


    print()

    print(
        "Nodes:",
        nodes
    )
