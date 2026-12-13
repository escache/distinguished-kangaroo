# Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
# Conversation: Hex to ASCII conversion
# Conversation ID: e287fe3b-37a3-460b-b353-7155b4d6dcca
# Created: 2024-04-21T09:45:56.891788+00:00  Concepts: BIP39/32/44 derivation; Kangaroo/BSGS/Pollard
# Export path: scripts/1227--hex-to-ascii-conversion--e287fe3b-37a3-460b-b353-7155b4d6dcca/018.py  SHA256: 850453eeaa83f5a5febef231f606c0a65deaf1ff8c183a9b80c687443afdf892
from bitcoinlib.keys import wifkey
from bitcoinlib.mnemonic import Mnemonic

# Target WIF to recover
target_wif = "5KJvsngHeMpm884wtkJNzQGaCErckhHJBGFsvd3VyK5qMZXj3hS"

# BIP39 wordlist path
wordlist_path = "english.txt"

def recover_recovery_phrase(target_wif, wordlist_path):
    # Load BIP39 wordlist
    with open(wordlist_path, "r") as file:
        wordlist = [line.strip() for line in file]

    # Iterate over the wordlist to find the recovery phrase
    for phrase in wordlist:
        # Derive the WIF from the phrase
        key = wifkey(phrase)
        derived_wif = key.wif(compressed=False)
        # Compare with target WIF
        if derived_wif == target_wif:
            return phrase

    return None

# Recover the recovery phrase
recovery_phrase = recover_recovery_phrase(target_wif, wordlist_path)
if recovery_phrase:
    print(f"Recovered Recovery Phrase: {recovery_phrase}")
else:
    print("Recovery Phrase not found.")
