# Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
# Conversation: Colorful SHA256 Data Mosaic
# Conversation ID: 0fae132a-ddfe-4e47-9c6b-23239aebae00
# Created: 2023-11-11T23:05:27.744020+00:00  Concepts: secp256k1 arithmetic
# Export path: scripts/0648--colorful-sha256-data-mosaic--0fae132a-ddfe-4e47-9c6b-23239aebae00/003.py  SHA256: b482edda34c6bf5e7e5e9a3347fb050711652016caca58c9ae6d333b2319d360
import os
import ecdsa
from Crypto.Hash import keccak
from PIL import Image

# Generate a random private key
private_key = os.urandom(32)
sk = ecdsa.SigningKey.from_string(private_key, curve=ecdsa.SECP256k1)
public_key = sk.verifying_key.to_string()

# Compute Keccak-256 hash of the public key
k = keccak.new(digest_bits=256)
k.update(public_key)
eth_address = k.digest()

# Create a 4x4 image grid
image_size = 4
img = Image.new('RGB', (image_size, image_size))

# Map Ethereum address bytes to colors
for i in range(image_size):
    for j in range(image_size):
        # Get three bytes to form an RGB color
        start = 3 * (i * image_size + j)
        color = eth_address[start:start + 3]

        # Ensure the color tuple has three elements
        if len(color) < 3:
            # You can choose a default color or repeat some bytes
            color = tuple(list(color) + [0] * (3 - len(color)))

        img.putpixel((j, i), color)

img.show()
