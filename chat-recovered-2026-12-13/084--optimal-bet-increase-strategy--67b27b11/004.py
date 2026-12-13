# Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
# Conversation: Optimal Bet Increase Strategy
# Conversation ID: 67b27b11-3c28-8004-94ba-5fef2a02e79f
# Created: 2025-02-16T23:56:01.445158+00:00  Concepts: secp256k1 arithmetic
# Export path: scripts/1935--optimal-bet-increase-strategy--67b27b11-3c28-8004-94ba-5fef2a02e79f/015.py  SHA256: ffcf245fb4f2b4ed409407a9da9ae74e8786866415cb43ee01bcb6e3bcdd24fa
import tkinter as tk
from tkinter import ttk, scrolledtext
import hashlib
import base58

def double_sha256(data):
    """Performs double SHA-256 hashing on the input bytes."""
    return hashlib.sha256(hashlib.sha256(data).digest()).digest()

def private_key_to_wif(private_key_hex, compressed=False):
    """
    Converts a private key (as a hex string) into WIF format.
    If compressed is True, the private key is appended with 0x01.
    """
    try:
        # Convert the private key from hex to bytes
        private_key_bytes = bytes.fromhex(private_key_hex.strip())
    except Exception:
        return "Invalid Hex Key"
    
    # Prepend the Bitcoin mainnet version byte (0x80)
    if compressed:
        extended_key = b'\x80' + private_key_bytes + b'\x01'
    else:
        extended_key = b'\x80' + private_key_bytes
    
    # Compute the checksum (first 4 bytes of double SHA-256)
    checksum = double_sha256(extended_key)[:4]
    
    # Append the checksum to the extended key
    final_key = extended_key + checksum
    
    # Base58 encode the final key
    wif = base58.b58encode(final_key)
    return wif.decode('utf-8')

def convert_keys():
    # Clear the output window
    output.configure(state="normal")
    output.delete("1.0", tk.END)
    
    # Retrieve the text input (one private key per line)
    keys = text_input.get("1.0", tk.END).strip().splitlines()
    
    # Get the checkbox selections
    use_compressed = compressed_var.get()
    use_uncompressed = uncompressed_var.get()
    
    # Process each key
    for key in keys:
        key = key.strip()
        if not key:
            continue
        output.insert(tk.END, f"Private Key: {key}\n")
        if use_uncompressed:
            wif_uncompressed = private_key_to_wif(key, compressed=False)
            output.insert(tk.END, f"  Uncompressed WIF: {wif_uncompressed}\n")
        if use_compressed:
            wif_compressed = private_key_to_wif(key, compressed=True)
            output.insert(tk.END, f"  Compressed WIF:   {wif_compressed}\n")
        output.insert(tk.END, "\n")
    output.configure(state="normal")  # Allow editing/selection if needed

# Set up the main window
root = tk.Tk()
root.title("Private Key to WIF Converter")

# Create a frame for content with fixed size
frame = ttk.Frame(root, padding="10")
frame.grid(row=0, column=0, sticky="nsew")
root.grid_rowconfigure(0, weight=1)
root.grid_columnconfigure(0, weight=1)

# Input label
input_label = ttk.Label(frame, text="Enter Private Keys (hex, one per line):")
input_label.grid(row=0, column=0, sticky="w")

# Input text area (fixed size with scrollbars)
text_input = scrolledtext.ScrolledText(frame, width=80, height=10, wrap="none")
text_input.grid(row=1, column=0, padx=5, pady=5)
# (No event bindings to disable selection or right-click are added)

# Checkboxes for options
compressed_var = tk.BooleanVar(value=True)
uncompressed_var = tk.BooleanVar(value=True)
chk_compressed = ttk.Checkbutton(frame, text="Compressed", variable=compressed_var)
chk_uncompressed = ttk.Checkbutton(frame, text="Uncompressed", variable=uncompressed_var)
chk_compressed.grid(row=2, column=0, sticky="w")
chk_uncompressed.grid(row=2, column=0, sticky="e", padx=5)

# Convert button
convert_button = ttk.Button(frame, text="Convert", command=convert_keys)
convert_button.grid(row=3, column=0, pady=5)

# Output label
output_label = ttk.Label(frame, text="Results:")
output_label.grid(row=4, column=0, sticky="w")

# Output text area (fixed size with scrollbars)
output = scrolledtext.ScrolledText(frame, width=80, height=15, wrap="none")
output.grid(row=5, column=0, padx=5, pady=5)
output.configure(state="normal")  # Allow selection, copying, right-click, etc.

root.mainloop()
