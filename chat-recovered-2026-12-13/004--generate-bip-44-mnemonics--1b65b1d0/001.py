# Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
# Conversation: Generate BIP-44 Mnemonics.
# Conversation ID: 1b65b1d0-f620-4f04-859e-de9832f68066
# Created: 2023-04-07T12:01:57.387608+00:00  Concepts: BIP39/32/44 derivation
# Export path: scripts/0063--generate-bip-44-mnemonics--1b65b1d0-f620-4f04-859e-de9832f68066/001.py  SHA256: ad59f371e10f45d039e8928bdfa97b0ddd3db73b7e05600ddf21b174a460a077
import random
import hashlib
from bip_utils import Bip39MnemonicGenerator, Bip44, Bip44Coins

# Generate random entropy
entropy = random.getrandbits(128).to_bytes(16, byteorder='big')

# Generate mnemonic from entropy
mnemonic = Bip39MnemonicGenerator.FromEntropy(entropy)

# Generate seed from mnemonic
seed_bytes = hashlib.pbkdf2_hmac('sha512', mnemonic, b'mnemonic', 2048)
seed_hex = seed_bytes.hex()

# Generate BIP-44 path
bip44_path = Bip44.FromSeed(seed_bytes).Purpose().Coin(Bip44Coins.BITCOIN).Account(0).ToString()

# Print the generated mnemonic, seed, and BIP-44 path
print("Mnemonic: ", mnemonic)
print("Seed: ", seed_hex)
print("BIP-44 Path: ", bip44_path)
