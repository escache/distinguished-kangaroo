# Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
# Conversation: Non-mnemonic Words
# Conversation ID: 738784c5-3167-4989-ac8a-21c28aded477
# Created: 2023-06-22T00:11:02.397407+00:00  Concepts: BIP39/32/44 derivation
# Export path: scripts/0219--non-mnemonic-words--738784c5-3167-4989-ac8a-21c28aded477/009.py  SHA256: 5b87e897b241e95b4851a58971983a9e7129397e79436e3055d2c82398c6ba0f
import os
from hashlib import sha256
from mnemonic import Mnemonic
from eth_keys import keys
from eth_utils import decode_hex, to_checksum_address

# Generate 32 bits (4 bytes) of random entropy
entropy = os.urandom(4)
entropy_hex = entropy.hex()
print("Entropy (hex):", entropy_hex)

# Calculate the checksum using SHA256
checksum = sha256(entropy).digest()[:1]
checksum_hex = checksum.hex()
print("Checksum (hex):", checksum_hex)

# Concatenate the entropy and checksum
seed = entropy + checksum

# Convert the seed to a mnemonic phrase
mnemonic = Mnemonic("english")
mnemonic_phrase = mnemonic.to_mnemonic(seed)
print("Mnemonic Phrase:", mnemonic_phrase)

# Generate the Ethereum address and private key from the seed
seed_bytes = decode_hex(mnemonic.phrase_to_seed(mnemonic_phrase))
private_key = keys.PrivateKey(sha256(seed_bytes))
address = to_checksum_address(private_key.public_key.to_canonical_address())

print("Ethereum Address:", address)
print("Private Key:", private_key.to_hex())
