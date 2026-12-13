# Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
# Conversation: BIP-39 Mnemonic Analysis
# Conversation ID: 6a74578c-27a8-83e8-badf-e5b78ea43ebd
# Created: 2026-08-06T09:44:47.057592+00:00  Concepts: BIP39/32/44 derivation; Bitcoin puzzles
# Export path: scripts/2093--bip-39-mnemonic-analysis--6a74578c-27a8-83e8-badf-e5b78ea43ebd/141.py  SHA256: c5ec8407613ea0027a0039ba53cc7bf32e003793a15ccf8e85a5f53cc3e33b39
#!/usr/bin/env python3

"""
Recursive puzzle-width mnemonic range explorer

Concept:

current key range
        |
        v
calculate effective bit width
        |
        v
load solved puzzle(s) of that width
        |
        v
derive candidate mnemonic pool
        |
        v
reduce key interval
        |
        v
repeat


No BIP39 padding.
No fixed word positions.
"""

import json
import math



# ============================================================
# LOAD SOLVED PUZZLES
# ============================================================


with open("solved_puzzles.json") as f:

    DATA=json.load(f)



# ============================================================
# BUILD REFERENCE DATABASE
# ============================================================


PUZZLES={}



for item in DATA:


    key=int(
        item["private_key"],
        16
    )


    bits=key.bit_length()


    if bits not in PUZZLES:

        PUZZLES[bits]=[]


    PUZZLES[bits].append(

        {
            "key":key,
            "words":item["mnemonic"]
        }

    )



# ============================================================
# HELPERS
# ============================================================


def width(low,high):

    size=high-low+1

    return math.ceil(
        math.log2(size)
    )



def intersect(a,b):

    lo=max(
        a[0],
        b[0]
    )

    hi=min(
        a[1],
        b[1]
    )

    if lo<=hi:

        return lo,hi

    return None



# ============================================================
# BUILD WORD POOL
# ============================================================


def word_pool(low,high):


    w=width(
        low,
        high
    )


    refs=PUZZLES.get(
        w,
        []
    )


    pool={}


    for puzzle in refs:


        key=puzzle["key"]


        if low <= key <= high:


            for index,word in enumerate(
                puzzle["words"]
            ):

                if index not in pool:

                    pool[index]=set()


                pool[index].add(
                    word
                )



    return pool



# ============================================================
# CREATE CHILD RANGES
# ============================================================


def split_range(
        low,
        high,
        count):


    size=high-low+1


    step=size//count


    result=[]


    for i in range(count):


        a=low+i*step


        if i==count-1:

            b=high

        else:

            b=a+step-1


        result.append(
            (a,b)
        )


    return result



# ============================================================
# REDUCE RANGE
# ============================================================


def reduce_by_word(
        low,
        high,
        word_index):


    buckets=split_range(
        low,
        high,
        2048
    )


    return buckets[word_index]



# ============================================================
# TREE
# ============================================================


nodes=0



def walk(
        low,
        high,
        phrase,
        depth=0,
        max_depth=12):


    global nodes

    nodes+=1


    w=width(
        low,
        high
    )


    print()

    print(
        " "*depth,
        "WIDTH",
        w,
        "RANGE",
        hex(low),
        hex(high)
    )


    if depth>=max_depth:

        print(
            "PATH:",
            " ".join(phrase)
        )

        return



    pool=word_pool(
        low,
        high
    )


    print(
        " "*depth,
        "POOL",
        pool
    )



    for idx,words in pool.items():


        child=reduce_by_word(
            low,
            high,
            idx
        )


        for word in words:


            print(
                " "*depth,
                word,
                "=>",
                hex(child[0]),
                hex(child[1])
            )


            walk(

                child[0],
                child[1],

                phrase+[word],

                depth+1,

                max_depth
            )



# ============================================================
# RUN
# ============================================================


if __name__=="__main__":


    # Puzzle 71 example

    START=0x400000000000000000

    END=0x7fffffffffffffffff



    print(
        "Loaded puzzle widths:"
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
        "Nodes:",
        nodes
    )
