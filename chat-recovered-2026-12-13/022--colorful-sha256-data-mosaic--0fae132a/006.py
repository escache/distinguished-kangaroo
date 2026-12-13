# Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
# Conversation: Colorful SHA256 Data Mosaic
# Conversation ID: 0fae132a-ddfe-4e47-9c6b-23239aebae00
# Created: 2023-11-11T23:05:27.744020+00:00  Concepts: secp256k1 arithmetic
# Export path: scripts/0648--colorful-sha256-data-mosaic--0fae132a-ddfe-4e47-9c6b-23239aebae00/008.py  SHA256: 38e003ac5d15560645918af285e73016736ca1586b70351e210b55b4f9317294
import os
import ecdsa
from Crypto.Hash import keccak
from PIL import Image

def calculate_checksum(data_bytes, grid_size=8):
    checksum = 0
    for index, byte in enumerate(data_bytes):
        pixel_position_value = index % (grid_size * grid_size)
        checksum += (byte + pixel_position_value)
    return checksum % 256

# Generate a random Ethereum private key
private_key = os.urandom(32)

# Derive the public key
sk = ecdsa.SigningKey.from_string(private_key, curve=ecdsa.SECP256k1)
public_key = sk.verifying_key.to_string()

# Compute the Ethereum address
k = keccak.new(digest_bits=256)
k.update(public_key)
eth_address = k.digest()[-20:]

# Prepare data for encoding
data = private_key + public_key + eth_address
checksum = calculate_checksum(data)
data += bytes([checksum])

# Create an 8x8 image grid
grid_size = 8
img = Image.new('RGB', (grid_size, grid_size))

# Encode data into the image
for i in range(grid_size):
    for j in range(grid_size):
        index = 3 * (i * grid_size + j)
        color = tuple(data[index:index + 3]) if index < len(data) else (0, 0, 0)
        img.putpixel((j, i), color)

# Save the image
img.save('ethereum_key_image.png')
