# Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
# Conversation: BIP-39 Mnemonic Analysis
# Conversation ID: 6a74578c-27a8-83e8-badf-e5b78ea43ebd
# Created: 2026-08-06T09:44:47.057592+00:00  Concepts: BIP39/32/44 derivation; Bitcoin puzzles
# Export path: scripts/2093--bip-39-mnemonic-analysis--6a74578c-27a8-83e8-badf-e5b78ea43ebd/042.py  SHA256: bb7a7d048a384ac3bde51b68e94f73ec829a0ce0e14393ec05a33cc88f1fd47c
#!/usr/bin/env python3

from hashlib import sha256
from math import ceil

# Load BIP39 wordlist
# Put english.txt from the BIP39 wordlist in same folder
WORDS = open("english.txt").read().splitlines()


# ------------------------------------------------------------
# Convert entropy integer into 256-bit padded entropy
# ------------------------------------------------------------

def entropy_bits(value, bits=256):
    return bin(value)[2:].zfill(bits)


# ------------------------------------------------------------
# BIP39 checksum
# ------------------------------------------------------------

def checksum_bits(entropy):
    raw = entropy.to_bytes(32, "big")
    digest = sha256(raw).digest()

    return bin(digest[0])[2:].zfill(8)


# ------------------------------------------------------------
# Build full 264-bit BIP39 stream
# ------------------------------------------------------------

def bip39_stream(entropy):

    bits = entropy_bits(entropy)

    cs = checksum_bits(entropy)

    return bits + cs



# ------------------------------------------------------------
# Extract 11-bit word index
# ------------------------------------------------------------

def word_index(stream, position):

    start = position * 11

    chunk = stream[start:start+11]

    if len(chunk) < 11:
        return None

    return int(chunk, 2)



# ------------------------------------------------------------
# Does a candidate word match an interval?
# ------------------------------------------------------------

def interval_for_prefix(prefix_bits, total_bits=256):

    low = int(prefix_bits + "0"*(total_bits-len(prefix_bits)),2)

    high = int(prefix_bits + "1"*(total_bits-len(prefix_bits)),2)

    return low, high



def intersect(a,b):

    lo=max(a[0],b[0])
    hi=min(a[1],b[1])

    if lo>hi:
        return None

    return lo,hi



# ------------------------------------------------------------
# Find valid words for current interval
# ------------------------------------------------------------

def possible_words(current_range, word_number):

    result=[]

    offset=word_number*11


    for idx in range(2048):

        prefix=bin(idx)[2:].zfill(11)

        # prefix position in entropy stream
        prefix_bits = prefix

        lo,hi=interval_for_prefix(
            prefix_bits
        )


        hit=intersect(
            current_range,
            (lo,hi)
        )

        if hit:
            result.append(
                (idx,WORDS[idx],hit)
            )

    return result



# ------------------------------------------------------------
# Recursive tree walker
# ------------------------------------------------------------

nodes=0


def walk(current_range,
         depth=0,
         path=[],
         max_depth=24):

    global nodes

    nodes+=1


    if depth >= max_depth:

        print("\nLEAF")
        print(path)
        print(current_range)

        return


    choices = possible_words(
        current_range,
        depth
    )


    print(
        "  "*depth,
        "WORD",
        depth+1,
        "choices:",
        len(choices)
    )


    for idx,word,new_range in choices:

        print(
            "  "*depth,
            idx,
            word,
            new_range
        )


        walk(
            new_range,
            depth+1,
            path+[word],
            max_depth
        )



# ------------------------------------------------------------
# START HERE
# ------------------------------------------------------------

if __name__=="__main__":

    # Puzzle 71 range

    START = 1 << 70
    END   = (1 << 71)-1


    print(
        "Range:",
        hex(START),
        hex(END)
    )


    # convert puzzle interval into 256-bit space

    root=(START,END)


    walk(
        root,
        max_depth=24
    )


    print(
        "Nodes explored:",
        nodes
    )
