# Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
# Conversation: Random Colors from Password
# Conversation ID: 56888a25-f8e5-43e2-bbed-93e17d7da1f6
# Created: 2024-04-02T08:55:57.485755+00:00  Concepts: secp256k1 arithmetic
# Export path: scripts/1188--random-colors-from-password--56888a25-f8e5-43e2-bbed-93e17d7da1f6/009.py  SHA256: 7d9ecea9491f7cca5d84917c93343c9ccf838eb51499ef25b9f7aaca4f3d26b8
import os
import ecdsa
from Crypto.Hash import keccak
from PIL import Image, ImageTk
import tkinter as tk
from tkinter import filedialog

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

    return img, colors, eth_address.hex(), private_key.hex()

def generate_image():
    password = password_entry.get()
    img, _, eth_address, private_key = generate_color_array(password.encode())
    eth_address_label.config(text=f"Ethereum Address: {eth_address}")
    private_key_label.config(text=f"Private Key: {private_key}")
    file_path = filedialog.asksaveasfilename(defaultextension=".png", filetypes=[("PNG files", "*.png")])
    if file_path:
        img.save(file_path)

def on_drop(event):
    file_path = root.tk.splitlist(event.data)[0]
    img = Image.open(file_path)
    img_tk = ImageTk.PhotoImage(img)
    image_label.config(image=img_tk)
    image_label.image = img_tk

# Create a Tkinter window
root = tk.Tk()
root.title("Ethereum Address and Private Key Revealer")
root.geometry("400x400")

# Create a label for dropping the image
drop_label = tk.Label(root, text="Drop Image Here", bg="gray", fg="white", width=30, height=10)
drop_label.pack(pady=20)

# Allow dropping files into the label
drop_label.bind("<Drop>", on_drop)
drop_label.bind("<DragEnter>", lambda event: drop_label.config(bg="blue"))
drop_label.bind("<DragLeave>", lambda event: drop_label.config(bg="gray"))
drop_label.drop_target_register(tk.Tk.DND_FILES)
drop_label.drop_target_register(tk.Tk.DND_TEXT)
drop_label.dnd_bind('<<Drop>>', on_drop)

# Create a password entry widget
password_label = tk.Label(root, text="Enter a password:")
password_label.pack()
password_entry = tk.Entry(root, show="*")
password_entry.pack()

# Create a button to generate the image
generate_button = tk.Button(root, text="Generate Ethereum Address and Private Key", command=generate_image)
generate_button.pack(pady=10)

# Create labels to display the Ethereum address and private key
eth_address_label = tk.Label(root, text="Ethereum Address: ")
eth_address_label.pack()
private_key_label = tk.Label(root, text="Private Key: ")
private_key_label.pack()

# Create a label to display the dropped image
image_label = tk.Label(root)
image_label.pack()

root.mainloop()
