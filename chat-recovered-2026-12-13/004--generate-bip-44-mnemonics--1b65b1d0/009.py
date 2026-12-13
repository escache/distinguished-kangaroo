# Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
# Conversation: Generate BIP-44 Mnemonics.
# Conversation ID: 1b65b1d0-f620-4f04-859e-de9832f68066
# Created: 2023-04-07T12:01:57.387608+00:00  Concepts: BIP39/32/44 derivation
# Export path: scripts/0063--generate-bip-44-mnemonics--1b65b1d0-f620-4f04-859e-de9832f68066/010.py  SHA256: e1b885f74fec2e6f3eda1572ed9a74fcf630c29cc85ce0b8e447eee29d6bd913
import random
import hashlib
from bip_utils import Bip39MnemonicGenerator, Bip44, Bip44Coins

# Generate 256 bits of entropy (32 bytes)
entropy = random.getrandbits(256).to_bytes(32, byteorder='big')

# Take the first 4 bytes of the SHA-256 hash of the entropy as a checksum
checksum = hashlib.sha256(entropy).digest()[:4]

# Append the checksum to the entropy
entropy_with_checksum = entropy + checksum

# Generate mnemonic from entropy with checksum
mnemonic = Bip39MnemonicGenerator.FromBytes(entropy_with_checksum)

# Generate seed from mnemonic
seed_bytes = hashlib.pbkdf2_hmac('sha512', mnemonic.encode(), b'mnemonic', 2048)

# Generate BIP-44 path for Bitcoin
bip44_path = Bip44.FromSeed(seed_bytes).Purpose().Coin(Bip44Coins.BITCOIN).Account(0).ToString()

# Print the generated mnemonic, seed, and BIP-44 path
print("Mnemonic: ", mnemonic)
print("Seed: ", seed_bytes.hex())
print("BIP-44 Path: ", bip44_path)
