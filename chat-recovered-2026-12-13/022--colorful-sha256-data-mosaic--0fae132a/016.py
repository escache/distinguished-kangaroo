# Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
# Conversation: Colorful SHA256 Data Mosaic
# Conversation ID: 0fae132a-ddfe-4e47-9c6b-23239aebae00
# Created: 2023-11-11T23:05:27.744020+00:00  Concepts: secp256k1 arithmetic
# Export path: scripts/0648--colorful-sha256-data-mosaic--0fae132a-ddfe-4e47-9c6b-23239aebae00/031.py  SHA256: c95c9720856d3f9ecc004790751ec4a023d92e8f54757399cfac54d7d5300dc5
from PIL import Image
import random

def generate_small_image():
    """Generate a small 4x4 image with random colors."""
    img = Image.new('RGB', (4, 4))
    pixels = img.load()

    for i in range(4):
        for j in range(4):
            pixels[i, j] = (random.randint(0, 255), random.randint(0, 255), random.randint(0, 255))

    return img

def place_images(large_image, small_images):
    """Randomly place small images onto the large image."""
    for img in small_images:
        x = random.randint(0, large_image.size[0] - 4)
        y = random.randint(0, large_image.size[1] - 4)
        large_image.paste(img, (x, y))

# Create a large blank image
large_img = Image.new('RGB', (1024, 1024))

# Generate 256 small images
small_imgs = [generate_small_image() for _ in range(256)]

# Place small images onto the large image
place_images(large_img, small_imgs)

# Save or show the final image
large_img.save('final_image.png')
# large_img.show()
