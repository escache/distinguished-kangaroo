# Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
# Conversation: Non-mnemonic Words
# Conversation ID: 738784c5-3167-4989-ac8a-21c28aded477
# Created: 2023-06-22T00:11:02.397407+00:00  Concepts: BIP39/32/44 derivation
# Export path: scripts/0219--non-mnemonic-words--738784c5-3167-4989-ac8a-21c28aded477/008.py  SHA256: 21af7fc7b0ba9e217ce119ab82b897729c40eee34516af7e93c6f8135c266886
import os
from hashlib import sha256
from mnemonic import Mnemonic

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
