# Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
# Conversation: Predicting Binary Sequences
# Conversation ID: 9c1c5e70-c75a-49d9-82dd-466394757c2a
# Created: 2024-07-20T21:58:01.959956+00:00  Concepts: secp256k1 arithmetic
# Export path: scripts/1555--predicting-binary-sequences--9c1c5e70-c75a-49d9-82dd-466394757c2a/032.py  SHA256: 3708bf2985f17ea44e0d489f7be60df2184714ae64a912fe139a18763582c684
import hashlib
import base58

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
                        # Adjust compression flag as needed
                        wif = private_key_to_wif(hex_str, compressed=False)
                        print(f"Uncompressed WIF: {wif}")
                        
                        wif_compressed = private_key_to_wif(hex_str, compressed=True)
                        print(f"Compressed WIF: {wif_compressed}")
                        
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
