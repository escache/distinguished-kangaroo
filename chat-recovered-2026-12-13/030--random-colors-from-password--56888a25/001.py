# Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
# Conversation: Random Colors from Password
# Conversation ID: 56888a25-f8e5-43e2-bbed-93e17d7da1f6
# Created: 2024-04-02T08:55:57.485755+00:00  Concepts: secp256k1 arithmetic
# Export path: scripts/1188--random-colors-from-password--56888a25-f8e5-43e2-bbed-93e17d7da1f6/001.py  SHA256: 92d8c935141069f21e2675ede4fa083ca37aab2b56982d324cc55b1a29fe6b3c
import os
import ecdsa
from Crypto.Hash import keccak
from PIL import Image

def generate_color_array(seed):
    # Generate a random private key using the input seed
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
    colors = []

    # Map Ethereum address bytes to colors
    for i in range(image_size):
        for j in range(image_size):
            # Get three bytes to form an RGB color
            start = 3 * (i * image_size + j) % len(eth_address)
            color = list(eth_address[start:start + 3])

            # Ensure the color tuple has three elements
            while len(color) < 3:
                color.append(0)

            # Add a unique offset to each color
            offset = (i + j * image_size) % 256
            color = [(c + offset) % 256 for c in color]
            colors.append(tuple(color))

            img.putpixel((j, i), tuple(color))

    return img, colors

# Example usage
password = input("Enter a password: ")
img, colors = generate_color_array(password.encode())
img.show()
