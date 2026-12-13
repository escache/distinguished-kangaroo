# Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
# Conversation: BIP39 Word Sentence
# Conversation ID: 6750b633-0640-8004-9c10-c5848bfb7751
# Created: 2024-12-04T20:06:11.164663+00:00  Concepts: BIP39/32/44 derivation; Kangaroo/BSGS/Pollard
# Export path: scripts/1745--bip39-word-sentence--6750b633-0640-8004-9c10-c5848bfb7751/003.py  SHA256: e7f3695c49f1a169c21cf71082068a96c3122d43fbaf86b4ff3c86b992bca9d7
import sys
from mnemonic import Mnemonic

def check_mnemonic(mnemonic_phrase):
    mnemo = Mnemonic("english")
    is_valid = mnemo.check(mnemonic_phrase)
    return is_valid

if __name__ == "__main__":
    if len(sys.argv) != 2:
        print("Usage: python check_mnemonic.py '<mnemonic_phrase>'")
        sys.exit(1)

    mnemonic_phrase = sys.argv[1]
    valid = check_mnemonic(mnemonic_phrase)

    if valid:
        print("The mnemonic phrase is valid.")
    else:
        print("The mnemonic phrase is invalid.")
