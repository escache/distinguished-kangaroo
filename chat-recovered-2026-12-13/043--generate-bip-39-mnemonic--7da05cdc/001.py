# Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
# Conversation: Generate BIP-39 Mnemonic
# Conversation ID: 7da05cdc-1ef3-4d8c-bd60-788569624854
# Created: 2024-05-16T06:45:05.635375+00:00  Concepts: BIP39/32/44 derivation
# Export path: scripts/1292--generate-bip-39-mnemonic--7da05cdc-1ef3-4d8c-bd60-788569624854/006.py  SHA256: fb89148b83e057100ac4ad0bab98ea7383f5fa402cca37c3dae880d441489174
import hashlib
from mnemonic import Mnemonic

def text_to_entropy(text):
    # Step 1: Compute the SHA-256 hash of the text
    hash_bytes = hashlib.sha256(text.encode('utf-8')).digest()
    
    # Step 2: Use the hash as entropy
    return hash_bytes

def add_checksum(entropy):
    # Calculate the checksum
    hash_bytes = hashlib.sha256(entropy).digest()
    checksum_length = len(entropy) * 8 // 32
    checksum_bits = int.from_bytes(hash_bytes, byteorder='big') >> (256 - checksum_length)
    
    # Add the checksum to the entropy
    entropy_bits = int.from_bytes(entropy, byteorder='big')
    entropy_with_checksum = (entropy_bits << checksum_length) | checksum_bits
    entropy_with_checksum_bytes = entropy_with_checksum.to_bytes(len(entropy) + 1, byteorder='big')
    
    return entropy_with_checksum_bytes

# Step 1: Define the text
text = "Shadows cast upon by the moons tender glow two hearts entwined but never allowed to grow as every try fate intervenes a true love forbidden by multiple screens."

# Step 2: Convert text to entropy
entropy = text_to_entropy(text)

# Step 3: Add checksum to entropy
entropy_with_checksum = add_checksum(entropy)

# Step 4: Generate the BIP-39 mnemonic phrase
mnemo = Mnemonic("english")
mnemonic_phrase = mnemo.to_mnemonic(entropy_with_checksum)

# Print the mnemonic phrase
print("BIP-39 Mnemonic Phrase:", mnemonic_phrase)
