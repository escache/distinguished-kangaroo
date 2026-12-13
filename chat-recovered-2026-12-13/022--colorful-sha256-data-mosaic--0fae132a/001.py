# Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
# Conversation: Colorful SHA256 Data Mosaic
# Conversation ID: 0fae132a-ddfe-4e47-9c6b-23239aebae00
# Created: 2023-11-11T23:05:27.744020+00:00  Concepts: secp256k1 arithmetic
# Export path: scripts/0648--colorful-sha256-data-mosaic--0fae132a-ddfe-4e47-9c6b-23239aebae00/001.py  SHA256: 0ea7d367c88d528a069b6dd44ad2e911433eb6b66bb7b24ace66fccae3aaf5fa
import os
import ecdsa
import sha3
from PIL import Image

# Generate a random private key
private_key = os.urandom(32)
sk = ecdsa.SigningKey.from_string(private_key, curve=ecdsa.SECP256k1)
public_key = sk.verifying_key.to_string()

# Compute Keccak-256 hash of the public key
keccak = sha3.keccak_256()
keccak.update(public_key)
eth_address = keccak.digest()

# Create a 4x4 image grid
image_size = 4
img = Image.new('RGB', (image_size, image_size))

# Map Ethereum address bytes to colors
for i in range(image_size):
    for j in range(image_size):
        # Get three bytes to form an RGB color
        start = 3 * (i * image_size + j)
        color = tuple(eth_address[start:start + 3])
        img.putpixel((j, i), color)

img.show()
