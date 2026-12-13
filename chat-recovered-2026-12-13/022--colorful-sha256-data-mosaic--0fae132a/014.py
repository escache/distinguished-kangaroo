# Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
# Conversation: Colorful SHA256 Data Mosaic
# Conversation ID: 0fae132a-ddfe-4e47-9c6b-23239aebae00
# Created: 2023-11-11T23:05:27.744020+00:00  Concepts: secp256k1 arithmetic
# Export path: scripts/0648--colorful-sha256-data-mosaic--0fae132a-ddfe-4e47-9c6b-23239aebae00/029.py  SHA256: 9718e7989dc6646d36bb32f4db218449610bb425794a0ebecd53a06e96c1842d
import tkinter as tk
from tkinterdnd2 import DND_FILES, TkinterDnD
from tkinter import simpledialog, messagebox
from PIL import Image, ImageTk
import hashlib
import os
import random

def on_drop(event):
    file_path = event.data
    if os.path.isfile(file_path):
        try:
            password = simpledialog.askstring("Password", "Enter the password to decode", parent=window)
            if password:
                img = decode_image(file_path, password)
                img.thumbnail((250, 250))  # Resize for display
                img = ImageTk.PhotoImage(img)
                panel = tk.Label(window, image=img)
                panel.image = img
                panel.pack()
        except Exception as e:
            messagebox.showerror("Error", str(e))

def decode_image(file_path, password):
    # Generate a hash of the password
    hashed_password = hashlib.sha256(password.encode()).hexdigest()

    # Use the hashed password to seed a random number generator
    random.seed(hashed_password)

    # Open the image
    img = Image.open(file_path)
    pixels = img.load()

    # Apply some transformation to the pixels based on the RNG
    for i in range(img.size[0]):
        for j in range(img.size[1]):
            r, g, b = pixels[i, j]
            pixels[i, j] = (r ^ random.randint(0, 255),
                            g ^ random.randint(0, 255),
                            b ^ random.randint(0, 255))

    return img

window = TkinterDnD.Tk()
window.title("File Decoder with Drag and Drop")

window.drop_target_register(DND_FILES)
window.dnd_bind('<<Drop>>', on_drop)

window.mainloop()
