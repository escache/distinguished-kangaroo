# Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
# Conversation: Binary to Decimal Conversion
# Conversation ID: 685209d9-2ca0-8004-bb43-af0402de47e2
# Created: 2025-06-18T00:35:37.330136+00:00  Concepts: BIP39/32/44 derivation
# Export path: scripts/2052--binary-to-decimal-conversion--685209d9-2ca0-8004-bb43-af0402de47e2/010.py  SHA256: 01bef446c2c998b0f08657ef9c383d97ce5f1821bb94f5035eda0cb98ec228f0
sequence = [
    1, 3, 7, 8, 21, 49, 76, 224, 467, 514, 1155, 2683, 5216, 10544, 26867, 51510,
    95823, 197133, 359967, 863061, 1814324, 3013647, 5593938, 14494724, 33238437,
    54595950, 111860981, 227606120, 401027742, 1031934948, 2101064519, 3094755630,
    7139162328, 14120621564, 25074001084, 62606694739, 97944414672, 200368658921,
    353097496425, 799660212457, 2514677567446, 4567783848337, 7324876651665,
    16219677531215, 30194435650746, 73885021405659, 160942828010189,
    260161369732308, 512380789710292, 1047398497779516, 1611545807585260,
    3262064312789868, 6453898405829564, 12391574000505755, 25624603483182861,
    39062566238854113, 80317884866561748, 136210774326211691,
    258835183267021468, 468061798052110883, 1259726789603188415,
    2735385973983402042, 5644859146884402054, 856144680257897702
]

def count_bits(n):
    return bin(n).count('1')

def printable_ascii(n):
    c = n % 256
    if 32 <= c <= 126:
        return chr(c)
    return '.'

for i in range(len(sequence)-1):
    mask = sequence[i]
    val = sequence[i+1]
    masked = val & mask
    print(f"Mask[{i}]: {mask} (bin:{bin(mask)})")
    print(f"Value[{i+1}]: {val} (bin:{bin(val)})")
    print(f"Masked: {masked} (bin:{bin(masked)})")
    print(f"Bits in masked: {count_bits(masked)}")
    print(f"ASCII (mod 256) from masked: '{printable_ascii(masked)}'")
    print("---")
