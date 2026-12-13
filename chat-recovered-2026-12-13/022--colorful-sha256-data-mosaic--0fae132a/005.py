# Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
# Conversation: Colorful SHA256 Data Mosaic
# Conversation ID: 0fae132a-ddfe-4e47-9c6b-23239aebae00
# Created: 2023-11-11T23:05:27.744020+00:00  Concepts: secp256k1 arithmetic
# Export path: scripts/0648--colorful-sha256-data-mosaic--0fae132a-ddfe-4e47-9c6b-23239aebae00/005.py  SHA256: f877d534562ed44d2d2f59d2d1605ea8feb64e5f0df412c8385b78403a4f8898
from PIL import Image

def decode_image(image_path):
    # Open the image
    img = Image.open(image_path)
    image_size = img.size[0]

    # Initialize a list to hold the decoded bytes
    decoded_bytes = []

    # Iterate over each pixel in the image
    for i in range(image_size):
        for j in range(image_size):
            # Get the color of the pixel
            color = img.getpixel((j, i))

            # Reverse the offset applied during encoding
            offset = (i + j * image_size) % 256
            original_color = [(c - offset) % 256 for c in color]

            # Add the original color bytes to the list
            decoded_bytes.extend(original_color[:3])

    # Convert the list of bytes to a byte array
    return bytes(decoded_bytes)

# Example usage
image_path = 'path_to_your_image.png'  # Replace with your image path
decoded_data = decode_image(image_path)
print(decoded_data)
