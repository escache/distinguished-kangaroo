# Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
# Conversation: BIP39 Word Sentence
# Conversation ID: 6750b633-0640-8004-9c10-c5848bfb7751
# Created: 2024-12-04T20:06:11.164663+00:00  Concepts: BIP39/32/44 derivation; Kangaroo/BSGS/Pollard
# Export path: scripts/1745--bip39-word-sentence--6750b633-0640-8004-9c10-c5848bfb7751/010.py  SHA256: 2b389bd1d2de95458fd2234e2853cfa246b3fa27da440116f8675f688a77e0fe
import sys
from itertools import permutations
from mnemonic import Mnemonic

def find_valid_mnemonic(mnemonic_phrase):
    mnemo = Mnemonic("english")
    words = mnemonic_phrase.split()
    for perm in permutations(words):
        perm_phrase = " ".join(perm)
        if mnemo.check(perm_phrase):
            return perm_phrase
    return None

if __name__ == "__main__":
    if len(sys.argv) != 2:
        print("Usage: python find_valid_mnemonic.py '<mnemonic_phrase>'")
        sys.exit(1)

    mnemonic_phrase = sys.argv[1]

    print("Checking for valid permutations...")
    valid_mnemonic = find_valid_mnemonic(mnemonic_phrase)

    if valid_mnemonic:
        print("Valid mnemonic found:", valid_mnemonic)
    else:
        print("No valid permutation found.")
