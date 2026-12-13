# Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
# Conversation: Predicting Binary Sequences
# Conversation ID: 9c1c5e70-c75a-49d9-82dd-466394757c2a
# Created: 2024-07-20T21:58:01.959956+00:00  Concepts: secp256k1 arithmetic
# Export path: scripts/1555--predicting-binary-sequences--9c1c5e70-c75a-49d9-82dd-466394757c2a/031.py  SHA256: feb57ad15ce925f85816635546324bea06dfda4cfa8960bed489ec5d0963e4ef
import hashlib
import base58
import ecdsa

def private_key_to_wif(private_key_hex, compressed=True):
    """Convert hexadecimal private key to WIF."""
    # Convert hex to bytes
    private_key = bytes.fromhex(private_key_hex)
    
    # Add prefix byte (0x80) for mainnet
    prefix = b'\x80'
    key_with_prefix = prefix + private_key
    
    # Add compression flag if needed
    if compressed:
        key_with_prefix += b'\x01'
    
    # Compute checksum
    sha256_1 = hashlib.sha256(key_with_prefix).digest()
    sha256_2 = hashlib.sha256(sha256_1).digest()
    checksum = sha256_2[:4]
    
    # Add checksum
    wif_bytes = key_with_prefix + checksum
    
    # Encode to WIF
    wif = base58.b58encode(wif_bytes).decode()
    return wif

def process_file(file_path):
    """Read hexadecimal private keys from a file and convert to WIF."""
    try:
        with open(file_path, 'r') as file:
            for line in file:
                hex_str = line.strip()
                if hex_str:
                    try:
                        # Convert hexadecimal private key to WIF
                        wif = private_key_to_wif(hex_str)
                        print(f"{wif}")
                    except Exception as e:
                        print(f"Error processing hex '{hex_str}': {e}")
    except Exception as e:
        print(f"Error reading file: {e}")

if __name__ == "__main__":
    import sys
    if len(sys.argv) != 2:
        print("Usage: python hex_to_wif.py hex.txt")
        sys.exit(1)

    file_path = sys.argv[1]
    process_file(file_path)
