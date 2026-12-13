# Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
# Conversation: Colorful SHA256 Data Mosaic
# Conversation ID: 0fae132a-ddfe-4e47-9c6b-23239aebae00
# Created: 2023-11-11T23:05:27.744020+00:00  Concepts: secp256k1 arithmetic
# Export path: scripts/0648--colorful-sha256-data-mosaic--0fae132a-ddfe-4e47-9c6b-23239aebae00/032.py  SHA256: bd024f93842bedcf4e8601d71f75d3c7117c23e7737734451d75521cb79e9b0a
from PIL import Image
import random

def generate_small_image():
    """Generate a small 4x4 image with random colors."""
    img = Image.new('RGB', (4, 4), (random.randint(0, 255), random.randint(0, 255), random.randint(0, 255)))
    return img

def place_images_on_grid(large_image):
    """Place small images onto the large image in a grid."""
    for i in range(0, 1024, 4):
        for j in range(0, 1024, 4):
            small_img = generate_small_image()
            large_image.paste(small_img, (i, j))

# Create a large blank image
large_img = Image.new('RGB', (1024, 1024))

# Place small images on the grid
place_images_on_grid(large_img)

# Save or show the final image
large_img.save('final_image.png')
# large_img.show()
