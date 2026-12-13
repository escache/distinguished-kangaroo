# Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
# Conversation: Colorful SHA256 Data Mosaic
# Conversation ID: 0fae132a-ddfe-4e47-9c6b-23239aebae00
# Created: 2023-11-11T23:05:27.744020+00:00  Concepts: secp256k1 arithmetic
# Export path: scripts/0648--colorful-sha256-data-mosaic--0fae132a-ddfe-4e47-9c6b-23239aebae00/025.py  SHA256: 10a493924b5f833eafc66eb616f27c4e8a391275b439049fc59758ab75c7ed96
from PIL import Image

def decode_image(image_path, image_size=4):
    # Open the image
    img = Image.open(image_path)

    # Initialize a list to store the decoded bytes
    decoded_bytes = []

    # Iterate through each pixel in the image
    for i in range(image_size):
        for j in range(image_size):
            # Get the color of the pixel
            color = img.getpixel((j, i))

            # Reverse the offset applied during encoding
            offset = (i + j * image_size) % 256
            original_color = [(c - offset) % 256 for c in color]

            # Extend the decoded bytes with the original color
            decoded_bytes.extend(original_color)

    # Convert the list of bytes to a byte array
    return bytes(decoded_bytes[:len(decoded_bytes) - len(decoded_bytes) % 3])

# Example usage
image_path = 'ethereum_key_image.png'  # Replace with your image path
decoded_data = decode_image(image_path)

# Print the decoded data
print(decoded_data)
