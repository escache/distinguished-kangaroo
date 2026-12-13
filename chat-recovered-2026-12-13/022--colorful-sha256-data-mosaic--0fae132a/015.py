# Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
# Conversation: Colorful SHA256 Data Mosaic
# Conversation ID: 0fae132a-ddfe-4e47-9c6b-23239aebae00
# Created: 2023-11-11T23:05:27.744020+00:00  Concepts: secp256k1 arithmetic
# Export path: scripts/0648--colorful-sha256-data-mosaic--0fae132a-ddfe-4e47-9c6b-23239aebae00/030.py  SHA256: 6d56ace6d8241a522800d04624185d72d28dfe9fc73370e03ae9f99452a20237
import tkinter as tk
from tkinterdnd2 import DND_FILES, TkinterDnD
from tkinter import simpledialog, messagebox, Label, Entry, Button
from PIL import Image, ImageTk
import hashlib
import os
import random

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
    # [Decoding logic goes here, same as in the previous script]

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

window = TkinterDnD.Tk()
window.title("File Decoder with Drag and Drop")

# Global variable to keep track of the current image path
current_image_path = None

# Password input
password_label = Label(window, text="Password:")
password_label.pack()

password_entry = Entry(window, show="*")
password_entry.pack()

# Decode button
decode_button = Button(window, text="Decode", command=decode)
decode_button.pack()

# Image panel
panel = Label(window)
panel.pack()

# Configure drag and drop
window.drop_target_register(DND_FILES)
window.dnd_bind('<<Drop>>', on_drop)

window.mainloop()
