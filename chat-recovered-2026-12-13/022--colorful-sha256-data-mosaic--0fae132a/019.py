# Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
# Conversation: Colorful SHA256 Data Mosaic
# Conversation ID: 0fae132a-ddfe-4e47-9c6b-23239aebae00
# Created: 2023-11-11T23:05:27.744020+00:00  Concepts: secp256k1 arithmetic
# Export path: scripts/0648--colorful-sha256-data-mosaic--0fae132a-ddfe-4e47-9c6b-23239aebae00/036.py  SHA256: 1d99016e7b7f14bf18fa4f86b67c3181eefc0a70fead8f64dd4462f50b90a5fa
import tkinter as tk
from tkinter import filedialog, Label, Entry, Button, messagebox
from tkinterdnd2 import DND_FILES, TkinterDnD
from PIL import Image, ImageTk
import hashlib
import os
import random

def generate_and_save_image():
    password = password_entry.get()
    if not password:
        messagebox.showwarning("Warning", "Please enter a password")
        return

    hashed_password = hashlib.sha256(password.encode()).hexdigest()
    random.seed(hashed_password)

    img = Image.new('RGB', (100, 100))  # Example size
    pixels = img.load()
    for i in range(img.size[0]):
        for j in range(img.size[1]):
            pixels[i, j] = (random.randint(0, 255), random.randint(0, 255), random.randint(0, 255))

    file_path = filedialog.asksaveasfilename(defaultextension=".png", filetypes=[("PNG files", "*.png")])
    if file_path:
        img.save(file_path)
        messagebox.showinfo("Success", f"Image saved to {file_path}")

def on_drop(event):
    global current_image_path
    file_path = event.data
    if os.path.isfile(file_path):
        current_image_path = file_path
        img = Image.open(file_path)
        img.thumbnail((250, 250))  # Resize for display
        img = ImageTk.PhotoImage(img)
        panel.configure(image=img)
        panel.image = img

def decode():
    password = password_entry.get()
    if not password:
        messagebox.showwarning("Warning", "Please enter a password")
        return

    if not current_image_path:
        messagebox.showwarning("Warning", "Please drop an image file")
        return

    try:
        img = decode_image(current_image_path, password)
        img.thumbnail((250, 250))  # Resize for display
        img = ImageTk.PhotoImage(img)
        panel.configure(image=img)
        panel.image = img
    except Exception as e:
        messagebox.showerror("Error", str(e))

def decode_image(file_path, password):
    hashed_password = hashlib.sha256(password.encode()).hexdigest()
    random.seed(hashed_password)

    img = Image.open(file_path)
    pixels = img.load()
    for i in range(img.size[0]):
        for j in range(img.size[1]):
            r, g, b = pixels[i, j]
            pixels[i, j] = (r ^ random.randint(0, 255),
                            g ^ random.randint(0, 255),
                            b ^ random.randint(0, 255))

    return img

window = TkinterDnD.Tk()
window.title("Image Encryptor and Decryptor")

# Global variable for the current image path
current_image_path = None

# Password input
password_label = Label(window, text="Password:")
password_label.pack()

password_entry = Entry(window, show="*")
password_entry.pack()

# Generate Image button
generate_button = Button(window, text="Generate Image", command=generate_and_save_image)
generate_button.pack()

# Decode button
decode_button = Button(window, text="Decode", command=decode)
decode_button.pack()

# Image panel for display
panel = Label(window)
panel.pack()

# Configure drag and drop
window.drop_target_register(DND_FILES)
window.dnd_bind('<<Drop>>', on_drop)

window.mainloop()
