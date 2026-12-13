# Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
# Conversation: Generate BIP-44 Mnemonics.
# Conversation ID: 1b65b1d0-f620-4f04-859e-de9832f68066
# Created: 2023-04-07T12:01:57.387608+00:00  Concepts: BIP39/32/44 derivation
# Export path: scripts/0063--generate-bip-44-mnemonics--1b65b1d0-f620-4f04-859e-de9832f68066/005.py  SHA256: 540c276036134d3b26036242da4d96ee2828daa689cfae7f98bc8f3795e3017e
import random
import hashlib
from bip_utils import Bip39MnemonicGenerator, Bip44, Bip44Coins

# Generate random entropy
entropy = random.getrandbits(128).to_bytes(16, byteorder='big')

# Take the first 2 bytes of the entropy as a checksum
checksum = hashlib.sha256(entropy).digest()[:2]

# Append the checksum to the entropy
entropy_with_checksum = entropy + checksum

# Convert the entropy with checksum to bytes
entropy_bytes = bytes(entropy_with_checksum)

# Generate mnemonic from entropy with checksum
mnemonic = Bip39MnemonicGenerator.FromEntropy(entropy_bytes)

# Generate seed from mnemonic
seed_bytes = hashlib.pbkdf2_hmac('sha512', mnemonic, b'mnemonic', 2048)
seed_hex = seed_bytes.hex()

# Generate BIP-44 path
bip44_path = Bip44.FromSeed(seed_bytes).Purpose().Coin(Bip44Coins.BITCOIN).Account(0).ToString()

# Print the generated mnemonic, seed, and BIP-44 path
print("Mnemonic: ", mnemonic)
print("Seed: ", seed_hex)
print("BIP-44 Path: ", bip44_path)
