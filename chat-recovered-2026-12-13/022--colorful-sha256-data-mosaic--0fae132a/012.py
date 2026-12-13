# Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
# Conversation: Colorful SHA256 Data Mosaic
# Conversation ID: 0fae132a-ddfe-4e47-9c6b-23239aebae00
# Created: 2023-11-11T23:05:27.744020+00:00  Concepts: secp256k1 arithmetic
# Export path: scripts/0648--colorful-sha256-data-mosaic--0fae132a-ddfe-4e47-9c6b-23239aebae00/027.py  SHA256: 9a16806b9b16c87b2906b8559ae0b8ed08578719eadbc7c005fdd878b8714f73
import tkinter as tk
from tkinter import simpledialog, messagebox
from PIL import Image, ImageTk
import hashlib

def create_pixel():
    r = simpledialog.askinteger("Input", "Enter Red value (0-255)", parent=window, minvalue=0, maxvalue=255)
    g = simpledialog.askinteger("Input", "Enter Green value (0-255)", parent=window, minvalue=0, maxvalue=255)
    b = simpledialog.askinteger("Input", "Enter Blue value (0-255)", parent=window, minvalue=0, maxvalue=255)
    if r is not None and g is not None and b is not None:
        pixel = Image.new('RGB', (1, 1), (r, g, b))
        pixel.thumbnail((250, 250))  # Resize for display
        img = ImageTk.PhotoImage(pixel)
        panel = tk.Label(window, image=img)
        panel.image = img
        panel.pack()

def hash_pixel_with_password():
    password = simpledialog.askstring("Input", "Enter password", parent=window)
    if password:
        hashed = hashlib.sha256(password.encode()).hexdigest()
        messagebox.showinfo("Hash", f"SHA-256 Hash: {hashed}")

window = tk.Tk()
window.title("Pixel Creator and Hasher")

create_pixel_button = tk.Button(window, text="Create Pixel", command=create_pixel)
create_pixel_button.pack()

hash_button = tk.Button(window, text="Hash with Password", command=hash_pixel_with_password)
hash_button.pack()

window.mainloop()
