# Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
# Conversation: BIP-39 Mnemonic Analysis
# Conversation ID: 6a74578c-27a8-83e8-badf-e5b78ea43ebd
# Created: 2026-08-06T09:44:47.057592+00:00  Concepts: BIP39/32/44 derivation; Bitcoin puzzles
# Export path: scripts/2093--bip-39-mnemonic-analysis--6a74578c-27a8-83e8-badf-e5b78ea43ebd/164.py  SHA256: 55bdf1eb732a33c749a78df20c8e90bc5af1a9b072596551ad14a8d9388ed7e7
#!/usr/bin/env python3

"""
Recursive puzzle-width keyspace reduction tree

Logic:

Current interval
        |
        v
calculate remaining bits
        |
        v
find solved puzzle with same bit width
        |
        v
use mnemonic words as candidate pool
        |
        v
reduce interval
        |
        v
repeat


No padding.
No fixed BIP39 word positions.
"""


import json
import math



# ============================================================
# LOAD SOLVED PUZZLES
# ============================================================

with open("solved_puzzles.json","r") as f:
    DATA=json.load(f)



# ============================================================
# INDEX BY BIT WIDTH
# ============================================================

PUZZLES={}


for item in DATA:

    key=int(
        item["private_key"],
        16
    )

    width=key.bit_length()


    PUZZLES[width]={
        "key":key,
        "mnemonic":item["mnemonic"]
    }



# ============================================================
# RANGE FUNCTIONS
# ============================================================

def bit_width(low,high):

    size=high-low+1

    return math.ceil(
        math.log2(size)
    )



def intersect(a,b):

    low=max(a[0],b[0])
    high=min(a[1],b[1])

    if low<=high:
        return (
            low,
            high
        )

    return None



# ============================================================
# WORD POOL FROM MATCHING PUZZLE WIDTH
# ============================================================

def get_word_pool(low,high):


    width=bit_width(
        low,
        high
    )


    puzzle=PUZZLES.get(
        width
    )


    if puzzle is None:

        return []


    return puzzle["mnemonic"]



# ============================================================
# SPLIT CURRENT RANGE USING WORD INDEX
# ============================================================

def word_range(
        low,
        high,
        index,
        total=2048):


    size=high-low+1


    start = (
        low +
        (size*index)//total
    )


    end = (
        low +
        (size*(index+1))//total
        -1
    )


    if index==total-1:
        end=high


    return (
        start,
        end
    )



# ============================================================
# FIND NEXT CHILD RANGES
# ============================================================

def expand_words(
        low,
        high):


    pool=get_word_pool(
        low,
        high
    )


    children=[]


    for idx,word in enumerate(pool):


        r=word_range(
            low,
            high,
            idx
        )


        children.append(
            (
                word,
                r
            )
        )


    return children



# ============================================================
# TREE WALK
# ============================================================

nodes=0


def walk(
        low,
        high,
        path,
        depth=0,
        max_depth=12):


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
        "RANGE:",
        hex(low),
        "-",
        hex(high)
    )

    print(
        " "*depth,
        "PATH:",
        " ".join(path)
    )



    if depth>=max_depth:
        return



    children=expand_words(
        low,
        high
    )


    print(
        " "*depth,
        "WORDS:",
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
# MAIN
# ============================================================

if __name__=="__main__":


    # Puzzle 71 starting range

    START=0x400000000000000000

    END=0x7fffffffffffffffff



    print(
        "Loaded widths:"
    )

    print(
        sorted(PUZZLES.keys())
    )


    walk(
        START,
        END,
        []
    )


    print()

    print(
        "TOTAL NODES:",
        nodes
    )
