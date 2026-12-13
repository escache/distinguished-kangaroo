# Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
# Conversation: Bitcoin Puzzle 140
# Conversation ID: 6a7cd3c7-ff9c-83e8-b118-7d54a03b262b
# Created: 2026-08-12T20:12:56.911715+00:00  Concepts: BIP39/32/44 derivation; Bitcoin puzzles; Kangaroo/BSGS/Pollard; secp256k1 arithmetic
# Export path: scripts/2109--bitcoin-puzzle-140--6a7cd3c7-ff9c-83e8-b118-7d54a03b262b/012.py  SHA256: 8381d56add26e771d825a4e96a9179e1519047ffc7a64f0c58fa478b670deaa0
MASK256 = (1 << 256) - 1

def bits256(x):
    return [(x >> i) & 1 for i in range(256)]

def from_bits(bits):
    return sum(bit << i for i, bit in enumerate(bits))

def reverse_bits(x):
    b = bits256(x)
    return from_bits(b[::-1])

def reverse_bytes(x):
    b = bits256(x)
    out = []
    for i in range(0, 256, 8):
        out.extend(b[i:i+8][::-1])
    return from_bits(out)

def reverse_byte_order(x):
    b = bits256(x)
    out = []
    for i in range(31, -1, -1):
        out.extend(b[i*8:(i+1)*8])
    return from_bits(out)

def complement(x):
    return (~x) & MASK256


# Quake-inspired 256-bit transformations
def quake_transform(x, magic, shift=1):
    return (magic - (x >> shift)) & MASK256

def quake_xor_transform(x, magic, shift=1):
    return (magic ^ (x >> shift)) & MASK256

def quake_add_transform(x, magic, shift=1):
    return (magic + (x >> shift)) & MASK256


def transformation_family(x, magic):
    candidates = {}

    candidates["identity"] = x
    candidates["complement"] = complement(x)

    candidates["reverse_bits"] = reverse_bits(x)
    candidates["reverse_bytes"] = reverse_bytes(x)
    candidates["reverse_byte_order"] = reverse_byte_order(x)

    for shift in range(1, 9):
        candidates[f"subtract_shift_{shift}"] = \
            quake_transform(x, magic, shift)

        candidates[f"xor_shift_{shift}"] = \
            quake_xor_transform(x, magic, shift)

        candidates[f"add_shift_{shift}"] = \
            quake_add_transform(x, magic, shift)

    return candidates
