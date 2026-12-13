# Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
# Conversation: Predicting Binary Sequences
# Conversation ID: 9c1c5e70-c75a-49d9-82dd-466394757c2a
# Created: 2024-07-20T21:58:01.959956+00:00  Concepts: secp256k1 arithmetic
# Export path: scripts/1555--predicting-binary-sequences--9c1c5e70-c75a-49d9-82dd-466394757c2a/021.py  SHA256: d1d10e6d166c187b820b1ca2cc7ca2b9bf6e68c7a68377218850708189f065db
import hashlib
import base58

def hex_to_wif(hex_str):
    """Convert a hexadecimal string to Wallet Import Format (WIF)."""
    if len(hex_str) != 64:
        raise ValueError("Hexadecimal string must be exactly 64 characters long")
    
    # Prefix for mainnet private keys
    prefix = '80'
    
    # Add prefix
    hex_str = prefix + hex_str
    
    # Calculate checksum
    sha256_1 = hashlib.sha256(bytes.fromhex(hex_str)).hexdigest()
    sha256_2 = hashlib.sha256(bytes.fromhex(sha256_1)).hexdigest()
    checksum = sha256_2[:8]
    
    # Append checksum
    hex_str += checksum
    
    # Convert to base58
    wif = base58.b58encode(bytes.fromhex(hex_str)).decode()
    print(f"Hex string: {hex_str}")  # Debug print
    print(f"WIF: {wif}")  # Debug print
    return wif

def process_file(file_path):
    """Read hexadecimal strings from a file and convert to WIF."""
    try:
        with open(file_path, 'r') as file:
            for line in file:
                hex_str = line.strip()
                if hex_str:
                    print(f"Processing hex string: {hex_str}")  # Debug print
                    try:
                        wif = hex_to_wif(hex_str)
                        print(f"{wif}")
                    except ValueError as ve:
                        print(f"Error: {ve} for hex string: {hex_str}")
    except Exception as e:
        print(f"Error reading file: {e}")

if __name__ == "__main__":
    import sys
    if len(sys.argv) != 2:
        print("Usage: python hex_to_wif_file.py hex.txt")
        sys.exit(1)

    file_path = sys.argv[1]
    process_file(file_path)
