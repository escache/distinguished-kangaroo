# Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
# Conversation: BIP-39 Mnemonic Analysis
# Conversation ID: 6a74578c-27a8-83e8-badf-e5b78ea43ebd
# Created: 2026-08-06T09:44:47.057592+00:00  Concepts: BIP39/32/44 derivation; Bitcoin puzzles
# Export path: scripts/2093--bip-39-mnemonic-analysis--6a74578c-27a8-83e8-badf-e5b78ea43ebd/065.py  SHA256: 66ccaa7c5ed9a847259b2fdea8d760edd046dedc22758b2c773cca7d9a2013a8
#!/usr/bin/env python3

"""
BIP39 constrained tree explorer

Maps a restricted Bitcoin-style key range into:
    256-bit entropy space
    -> BIP39 11-bit word indexes
    -> mnemonic tree

Example:
    KEY_BITS = 71

The key is placed in the LOW 71 bits of the 256-bit entropy.
"""


from mnemonic import Mnemonic


# ============================================================
# BIP39 WORDLIST
# ============================================================

WORDS = Mnemonic("english").wordlist


# ============================================================
# CONFIGURATION
# ============================================================

KEY_BITS = 71


# Puzzle-style range

KEY_START = 1 << (KEY_BITS - 1)
KEY_END   = (1 << KEY_BITS) - 1


# Key occupies low bits of 256-bit entropy

KEY_SHIFT = 256 - KEY_BITS



# ============================================================
# BIT FUNCTIONS
# ============================================================

def int_to_bits(value, length):

    return bin(value)[2:].zfill(length)



def bits_to_int(value):

    return int(value,2)



# ============================================================
# CONVERT KEY RANGE TO ENTROPY RANGE
# ============================================================

def entropy_interval():

    low = KEY_START << KEY_SHIFT
    high = KEY_END << KEY_SHIFT

    return low, high



# ============================================================
# PREFIX INTERVAL
# ============================================================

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
# INTERSECTION
# ============================================================

def intersect(a,b):

    low = max(
        a[0],
        b[0]
    )

    high = min(
        a[1],
        b[1]
    )


    if low > high:
        return None


    return low,high



# ============================================================
# FIND VALID WORDS
# ============================================================

def get_possible_words(
        current_interval,
        prefix):


    results=[]


    for index in range(2048):

        word_bits = int_to_bits(
            index,
            11
        )


        candidate_prefix = (
            prefix +
            word_bits
        )


        candidate_interval = prefix_interval(
            candidate_prefix
        )


        overlap = intersect(
            current_interval,
            candidate_interval
        )


        if overlap:

            results.append(
                {
                    "index": index,
                    "word": WORDS[index],
                    "interval": overlap,
                    "prefix": candidate_prefix
                }
            )


    return results



# ============================================================
# TREE WALK
# ============================================================

node_count=0


def walk(
        interval,
        prefix="",
        words=None,
        depth=0,
        max_depth=24):


    global node_count

    node_count += 1


    if words is None:
        words=[]



    if depth >= max_depth:


        print("\n========== LEAF ==========")

        print(
            " ".join(words)
        )

        print(
            "Range:",
            hex(interval[0]),
            "-",
            hex(interval[1])
        )

        return



    choices = get_possible_words(
        interval,
        prefix
    )


    print(
        "  " * depth,
        f"WORD {depth+1}: {len(choices)} choices"
    )



    for item in choices:


        print(
            "  " * depth,
            f"{item['index']:4}",
            item["word"],
            hex(item["interval"][0]),
            "-",
            hex(item["interval"][1])
        )


        walk(

            item["interval"],

            item["prefix"],

            words + [item["word"]],

            depth + 1,

            max_depth
        )



# ============================================================
# MAIN
# ============================================================

if __name__ == "__main__":


    print()
    print(
        "BIP39 WORD COUNT:",
        len(WORDS)
    )


    print()

    print(
        "KEY RANGE:"
    )

    print(
        hex(KEY_START)
    )

    print(
        hex(KEY_END)
    )


    entropy = entropy_interval()


    print()

    print(
        "ENTROPY RANGE:"
    )

    print(
        hex(entropy[0])
    )

    print(
        hex(entropy[1])
    )


    print()
    print(
        "STARTING TREE"
    )
    print()


    walk(
        entropy
    )


    print()

    print(
        "NODES:",
        node_count
    )
