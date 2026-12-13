# Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
# Conversation: Predicting Binary Sequences
# Conversation ID: 9c1c5e70-c75a-49d9-82dd-466394757c2a
# Created: 2024-07-20T21:58:01.959956+00:00  Concepts: secp256k1 arithmetic
# Export path: scripts/1555--predicting-binary-sequences--9c1c5e70-c75a-49d9-82dd-466394757c2a/016.py  SHA256: f066a757a191e3a72ef5d7766b77edbba535f0076b3cd425cb1bd695a3c21d0c
import os
import re

def extract_binary_strings(file_path):
    """Extract binary strings from a given file."""
    binary_strings = []
    # Define a regular expression pattern to match binary strings
    binary_pattern = re.compile(r'\b[01]{8,}\b')
    
    with open(file_path, 'r') as file:
        for line in file:
            # Find all binary strings in the line
            binary_strings.extend(binary_pattern.findall(line))
    
    return binary_strings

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
    
    # Print results
    if binary_strings:
        print(f"Extracted {len(binary_strings)} binary strings:")
        for binary in binary_strings:
            print(binary)
    else:
        print("No binary strings found.")

if __name__ == "__main__":
    main()
