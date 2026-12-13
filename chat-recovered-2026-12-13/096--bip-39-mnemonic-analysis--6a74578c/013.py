# Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
# Conversation: BIP-39 Mnemonic Analysis
# Conversation ID: 6a74578c-27a8-83e8-badf-e5b78ea43ebd
# Created: 2026-08-06T09:44:47.057592+00:00  Concepts: BIP39/32/44 derivation; Bitcoin puzzles
# Export path: scripts/2093--bip-39-mnemonic-analysis--6a74578c-27a8-83e8-badf-e5b78ea43ebd/136.py  SHA256: dfabc0a497b4ae461023335161e7344b1ea1e14785c5dbf0ff68aff57d584207
#!/usr/bin/env python3

"""
Recursive puzzle-width mnemonic range explorer

Concept:

Puzzle N range
      |
      v
Determine current bit width
      |
      v
Use solved puzzle of that width
      |
      v
Get candidate words + their ranges
      |
      v
Intersect with current range
      |
      v
Recurse into smaller range


No BIP39 padding.
No fixed word positions.
Pure keyspace reduction.
"""


import math



# ============================================================
# SOLVED PUZZLE DATABASE
#
# Format:
#
# puzzle_width:
#       word:
#           low
#           high
#
# Replace with real solved mappings.
#
# ============================================================


SOLVED = {


    71:
    {

        "abandon":
        {
            "low": 0x400000000000000000,
            "high":0x47ffffffffffffffff
        },

        "ability":
        {
            "low":0x480000000000000000,
            "high":0x4fffffffffffffff
        },

        "able":
        {
            "low":0x500000000000000000,
            "high":0x57fffffffffffffff
        }

    },


    66:
    {

        "abandon":
        {
            "low":0x1000000000000000,
            "high":0x11ffffffffffffff
        },


        "sun":
        {
            "low":0x1200000000000000,
            "high":0x13ffffffffffffff
        }

    }

}



# ============================================================
# RANGE HELPERS
# ============================================================


def effective_bits(low,high):

    size = high-low+1

    return math.ceil(
        math.log2(size)
    )



def intersect(a,b):

    low=max(
        a[0],
        b[0]
    )

    high=min(
        a[1],
        b[1]
    )


    if low <= high:
        return (
            low,
            high
        )

    return None



# ============================================================
# FIND MATCHING PUZZLE WIDTH
# ============================================================


def get_width_table(low,high):

    width = effective_bits(
        low,
        high
    )

    return SOLVED.get(
        width
    )



# ============================================================
# FIND WORD CANDIDATES
# ============================================================


def candidates(low,high):


    table = get_width_table(
        low,
        high
    )


    if table is None:

        return []



    results=[]


    for word,data in table.items():


        hit = intersect(

            (
                low,
                high
            ),

            (
                data["low"],
                data["high"]
            )
        )


        if hit:


            results.append(
                (
                    word,
                    hit
                )
            )


    return results



# ============================================================
# TREE SEARCH
# ============================================================


nodes=0



def explore(
        low,
        high,
        path,
        depth=0,
        max_depth=10):


    global nodes

    nodes += 1


    width = effective_bits(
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



    if depth >= max_depth:

        print(
            " "*depth,
            "PATH:",
            " ".join(path)
        )

        return



    words = candidates(
        low,
        high
    )


    print(
        " "*depth,
        "CANDIDATES:",
        len(words)
    )


    for word,rng in words:


        print(
            " "*depth,
            word,
            "=>",
            hex(rng[0]),
            "-",
            hex(rng[1])
        )


        explore(

            rng[0],
            rng[1],

            path+[word],

            depth+1,

            max_depth
        )



# ============================================================
# MAIN
# ============================================================


if __name__ == "__main__":


    # Example puzzle 71 range

    START = 0x400000000000000000

    END   = 0x7fffffffffffffffff



    print(
        "STARTING"
    )


    explore(

        START,

        END,

        []

    )


    print()

    print(
        "TOTAL NODES:",
        nodes
    )
