# Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
# Conversation: Optimal Bet Increase Strategy
# Conversation ID: 67b27b11-3c28-8004-94ba-5fef2a02e79f
# Created: 2025-02-16T23:56:01.445158+00:00  Concepts: secp256k1 arithmetic
# Export path: scripts/1935--optimal-bet-increase-strategy--67b27b11-3c28-8004-94ba-5fef2a02e79f/013.py  SHA256: 443b4a9d774f8565344d5acf2d69ab0a340cd1146dd6344860db609530d3967a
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
    except Exception as e:
        return "Invalid Hex Key"
    
    # Prepend the Bitcoin mainnet version byte (0x80)
    if compressed:
        extended_key = b'\x80' + private_key_bytes + b'\x01'
    else:
        extended_key = b'\x80' + private_key_bytes
    
    # Compute the checksum (first 4 bytes of double SHA-256)
    checksum = double_sha256(extended_key)[:4]
    
    # Append checksum to the extended key
    final_key = extended_key + checksum
    
    # Base58Check encode the final key
    wif = base58.b58encode(final_key)
    return wif.decode('utf-8')

def convert_keys():
    # Clear the output window
    output.delete("1.0", tk.END)
    
    # Retrieve the text input (one private key per line)
    keys = text_input.get("1.0", tk.END).strip().splitlines()
    
    # Get the checkbox selections
    use_compressed = compressed_var.get()
    use_uncompressed = uncompressed_var.get()
    
    # Process each key
    for key in keys:
        if not key.strip():
            continue
        output.insert(tk.END, f"Private Key: {key}\n")
        if use_uncompressed:
            wif_uncompressed = private_key_to_wif(key, compressed=False)
            output.insert(tk.END, f"  Uncompressed WIF: {wif_uncompressed}\n")
        if use_compressed:
            wif_compressed = private_key_to_wif(key, compressed=True)
            output.insert(tk.END, f"  Compressed WIF:   {wif_compressed}\n")
        output.insert(tk.END, "\n")

# Set up the main window
root = tk.Tk()
root.title("Private Key to WIF Converter")

# Create a frame for content
frame = ttk.Frame(root, padding="10")
frame.grid(row=0, column=0, sticky=(tk.N, tk.W, tk.E, tk.S))

# Input label
input_label = ttk.Label(frame, text="Enter Private Keys (hex, one per line):")
input_label.grid(row=0, column=0, sticky=tk.W)

# Input text area
text_input = scrolledtext.ScrolledText(frame, width=80, height=10)
text_input.grid(row=1, column=0, columnspan=2, pady=5)

# Checkboxes for options
compressed_var = tk.BooleanVar(value=True)
uncompressed_var = tk.BooleanVar(value=True)
chk_compressed = ttk.Checkbutton(frame, text="Compressed", variable=compressed_var)
chk_uncompressed = ttk.Checkbutton(frame, text="Uncompressed", variable=uncompressed_var)
chk_compressed.grid(row=2, column=0, sticky=tk.W)
chk_uncompressed.grid(row=2, column=1, sticky=tk.W)

# Convert button
convert_button = ttk.Button(frame, text="Convert", command=convert_keys)
convert_button.grid(row=3, column=0, columnspan=2, pady=5)

# Output label
output_label = ttk.Label(frame, text="Results:")
output_label.grid(row=4, column=0, sticky=tk.W)

# Output text area
output = scrolledtext.ScrolledText(frame, width=80, height=15)
output.grid(row=5, column=0, columnspan=2, pady=5)

root.mainloop()
