# Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
# Conversation: Generate 32-bit BIP-44 Mnemonics
# Conversation ID: 0b428926-44b2-4d3e-931a-28ecc1e8da78
# Created: 2023-08-27T04:24:39.839498+00:00  Concepts: BIP39/32/44 derivation
# Export path: scripts/0397--generate-32-bit-bip-44-mnemonics--0b428926-44b2-4d3e-931a-28ecc1e8da78/001.py  SHA256: ed090595604295d73c6e21d56d45fac240b5c094a91eb5f8738d7f768fe4df5b
import hashlib
import hmac
import random
from mt19937 import MT19937

def generate_entropy(bits):
    seed = random.getrandbits(bits)
    entropy_bytes = seed.to_bytes((bits + 7) // 8, byteorder='big')
    return entropy_bytes

def generate_mnemonic(entropy):
    wordlist_file = "english.txt"  # BIP-39 English wordlist

    with open(wordlist_file, "r") as f:
        wordlist = [line.strip() for line in f]

    checksum_length = len(entropy) // 4  # Checksum length in bytes
    checksum = hashlib.sha256(entropy).hexdigest()[:checksum_length * 2]
    full_entropy = entropy + bytes.fromhex(checksum)

    mnemonic_indices = []
    for i in range(len(full_entropy) * 8 // 11):
        bits = int.from_bytes(full_entropy[i * 11 // 8: (i + 1) * 11 // 8], byteorder="big")
        bit_shift = 11 - (i * 11) % 8
        index = (bits >> bit_shift) & 0x7FF
        mnemonic_indices.append(index)

    mnemonic = " ".join([wordlist[idx] for idx in mnemonic_indices])
    return mnemonic

if __name__ == "__main__":
    entropy_bits = 32
    entropy = generate_entropy(entropy_bits)
    mnemonic = generate_mnemonic(entropy)
    print("Generated Mnemonic:", mnemonic)
