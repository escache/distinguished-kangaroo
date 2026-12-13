# Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
# Conversation: Generate BIP-44 Mnemonics.
# Conversation ID: 1b65b1d0-f620-4f04-859e-de9832f68066
# Created: 2023-04-07T12:01:57.387608+00:00  Concepts: BIP39/32/44 derivation
# Export path: scripts/0063--generate-bip-44-mnemonics--1b65b1d0-f620-4f04-859e-de9832f68066/002.py  SHA256: 438fba0d1ed14b13b5913da9fc48cb066f4aca8c27f4b5b15d8a68f63cd8487f
import random
import hashlib
from bip_utils import Bip39MnemonicGenerator, Bip44, Bip44Coins

# Generate random entropy
entropy = random.getrandbits(256).to_bytes(32, byteorder='big')

# Take the first 4 bytes of the entropy as a checksum
checksum = hashlib.sha256(entropy).digest()[:4]

# Append the checksum to the entropy
entropy_with_checksum = entropy + checksum

# Generate mnemonic from entropy with checksum
mnemonic = Bip39MnemonicGenerator.FromEntropy(entropy_with_checksum)

# Generate seed from mnemonic
seed_bytes = hashlib.pbkdf2_hmac('sha512', mnemonic, b'mnemonic', 2048)
seed_hex = seed_bytes.hex()

# Generate BIP-44 path
bip44_path = Bip44.FromSeed(seed_bytes).Purpose().Coin(Bip44Coins.BITCOIN).Account(0).ToString()

# Print the generated mnemonic, seed, and BIP-44 path
print("Mnemonic: ", mnemonic)
print("Seed: ", seed_hex)
print("BIP-44 Path: ", bip44_path)
