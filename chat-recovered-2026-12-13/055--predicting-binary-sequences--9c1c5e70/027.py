# Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
# Conversation: Predicting Binary Sequences
# Conversation ID: 9c1c5e70-c75a-49d9-82dd-466394757c2a
# Created: 2024-07-20T21:58:01.959956+00:00  Concepts: secp256k1 arithmetic
# Export path: scripts/1555--predicting-binary-sequences--9c1c5e70-c75a-49d9-82dd-466394757c2a/034.py  SHA256: dc5a12156349034944a827f776eb1c271ed37b94e2679d4b4692acb6bca21db9
import hashlib
import base58
import ecdsa
import re
from Crypto.Hash import RIPEMD160

def wif_to_hex(wif):
    """Convert WIF to hexadecimal private key."""
    # Decode WIF
    decoded = base58.b58decode(wif)
    
    # Validate length for standard WIF
    if len(decoded) != 34:
        raise ValueError("Invalid WIF length.")
    
    # Remove the prefix byte (0x80) and checksum
    hex_str = decoded[1:-4].hex()
    return hex_str

def private_key_to_public_key(private_key_hex):
    """Convert private key (hex) to public key (hex)."""
    private_key = bytes.fromhex(private_key_hex)
    sk = ecdsa.SigningKey.from_string(private_key, curve=ecdsa.SECP256k1)
    vk = sk.get_verifying_key()
    
    # Compressed public key format
    public_key = vk.to_string()
    prefix = b'\x02' if public_key[0] % 2 == 0 else b'\x03'
    compressed_public_key = prefix + public_key
    return compressed_public_key.hex()

def public_key_to_address(public_key_hex):
    """Convert public key (hex) to Bitcoin address."""
    public_key = bytes.fromhex(public_key_hex)
    
    # Compute SHA256 hash
    sha256 = hashlib.sha256(public_key).digest()
    
    # Compute RIPEMD160 hash
    ripemd160 = RIPEMD160.new(sha256).digest()
    
    # Add version byte (0x00 for mainnet)
    versioned = b'\x00' + ripemd160
    
    # Compute checksum
    checksum = hashlib.sha256(hashlib.sha256(versioned).digest()).digest()[:4]
    
    # Add checksum
    address = base58.b58encode(versioned + checksum)
    
    return address.decode()

def process_file(file_path):
    """Read WIF keys from a file and convert to Bitcoin addresses."""
    try:
        with open(file_path, 'r') as file:
            for line in file:
                # Extract valid WIF key from the line
                match = re.search(r'[5KL][1-9A-Za-z][^OIl]{50,51}', line)
                if match:
                    wif = match.group(0).strip()
                    try:
                        # Convert WIF to hexadecimal private key
                        private_key_hex = wif_to_hex(wif)
                        # Convert private key to public key
                        public_key_hex = private_key_to_public_key(private_key_hex)
                        # Convert public key to Bitcoin address
                        address = public_key_to_address(public_key_hex)
                        print(f"WIF: {wif}")
                        print(f"Hex Private Key: {private_key_hex}")
                        print(f"Bitcoin Address: {address}")
                        print('-' * 60)
                    except Exception as e:
                        print(f"Error processing WIF '{wif}': {e}")
                else:
                    print(f"No valid WIF found in line: '{line.strip()}'")
    except Exception as e:
        print(f"Error reading file: {e}")

if __name__ == "__main__":
    import sys
    if len(sys.argv) != 2:
        print("Usage: python wif_to_address.py wif.txt")
        sys.exit(1)

    file_path = sys.argv[1]
    process_file(file_path)
