# Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
# Conversation: BIP39 Word Sentence
# Conversation ID: 6750b633-0640-8004-9c10-c5848bfb7751
# Created: 2024-12-04T20:06:11.164663+00:00  Concepts: BIP39/32/44 derivation; Kangaroo/BSGS/Pollard
# Export path: scripts/1745--bip39-word-sentence--6750b633-0640-8004-9c10-c5848bfb7751/009.py  SHA256: b0b37f719e97cff6deb1d7a73934b62ebd0f6b8779c87b3372da9d11e8eca53f
from mnemonic import Mnemonic
from itertools import permutations

# Provided mnemonic phrase
invalid_mnemonic = "true aim forge dust honey split cage rival merge lamp nest vast"

# Initialize BIP-39 generator
mnemo = Mnemonic("english")

def find_valid_mnemonic(mnemonic_phrase):
    words = mnemonic_phrase.split()
    for perm in permutations(words):
        perm_phrase = " ".join(perm)
        if mnemo.check(perm_phrase):
            return perm_phrase
    return None

# Attempt to find a valid permutation
valid_mnemonic = find_valid_mnemonic(invalid_mnemonic)

if valid_mnemonic:
    print("Valid mnemonic found:", valid_mnemonic)
else:
    print("No valid permutation found.")
