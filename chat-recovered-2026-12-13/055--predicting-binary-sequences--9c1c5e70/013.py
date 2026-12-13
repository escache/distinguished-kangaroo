# Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
# Conversation: Predicting Binary Sequences
# Conversation ID: 9c1c5e70-c75a-49d9-82dd-466394757c2a
# Created: 2024-07-20T21:58:01.959956+00:00  Concepts: secp256k1 arithmetic
# Export path: scripts/1555--predicting-binary-sequences--9c1c5e70-c75a-49d9-82dd-466394757c2a/019.py  SHA256: f1bf4ea9f7968237e518eb42a85760d611e1954a144864b0f360604ad160657a
import os
import re

def extract_binary_strings(file_path):
    """Extract binary strings from a given file."""
    binary_strings = []
    # Define a regular expression pattern to match binary strings
    binary_pattern = re.compile(r'\b[01]{8,}\b')
    
    try:
        with open(file_path, 'r') as file:
            for line in file:
                # Find all binary strings in the line
                binary_strings.extend(binary_pattern.findall(line))
    except Exception as e:
        print(f"Error reading file {file_path}: {e}")
    
    return binary_strings

def format_binary_string(binary_str, length=256):
    """Format a binary string to ensure it is exactly `length` bits long."""
    # Remove leading zeros
    binary_str = binary_str.lstrip('0')
    # Pad with leading zeros or truncate if necessary
    if len(binary_str) < length:
        binary_str = binary_str.zfill(length)
    elif len(binary_str) > length:
        binary_str = binary_str[-length:]
    return binary_str

def binary_to_hex(binary_str):
    """Convert a binary string to a hexadecimal string."""
    integer_value = int(binary_str, 2)
    hex_str = hex(integer_value)[2:].upper()  # Remove '0x' prefix and convert to uppercase
    return hex_str

def format_hex_string(hex_str, length=64):
    """Format a hexadecimal string to ensure it is exactly `length` characters long."""
    # Pad with leading zeros or truncate if necessary
    if len(hex_str) < length:
        hex_str = hex_str.zfill(length)
    elif len(hex_str) > length:
        hex_str = hex_str[:length]
    return hex_str

def extract_all_binaries_from_directory(directory_path):
    """Extract binary strings from all files in the specified directory."""
    all_binary_strings = []
    
    # Walk through the directory
    for root, dirs, files in os.walk(directory_path):
        for file in files:
            file_path = os.path.join(root, file)
            # Extract binary strings from each file
            binary_strings = extract_binary_strings(file_path)
            all_binary_strings.extend(binary_strings)
    
    return all_binary_strings

def main():
    # Directory to scan
    directory_path = '/home/dot/isolated_root'
    
    # Extract binary strings
    binary_strings = extract_all_binaries_from_directory(directory_path)
    
    if binary_strings:
        print(f"Extracted {len(binary_strings)} binary strings:")
        for binary in binary_strings:
            formatted_binary = format_binary_string(binary, length=256)
            hex_value = binary_to_hex(formatted_binary)
            formatted_hex = format_hex_string(hex_value, length=64)
            print(f"Binary: {formatted_binary} -> Hex: {formatted_hex}")
    else:
        print("No binary strings found.")

if __name__ == "__main__":
    main()
