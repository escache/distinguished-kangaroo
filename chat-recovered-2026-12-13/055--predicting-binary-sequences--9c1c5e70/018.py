# Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
# Conversation: Predicting Binary Sequences
# Conversation ID: 9c1c5e70-c75a-49d9-82dd-466394757c2a
# Created: 2024-07-20T21:58:01.959956+00:00  Concepts: secp256k1 arithmetic
# Export path: scripts/1555--predicting-binary-sequences--9c1c5e70-c75a-49d9-82dd-466394757c2a/024.py  SHA256: 52b79a83556f468d9acd4db54fa0133f9c8119b272ea4c5858131e2308cc95d1
import hashlib
import base58
import ecdsa
import re

def wif_to_hex(wif):
    """Convert WIF to hexadecimal private key."""
    # Validate WIF format
    if not re.match(r'^[5KL][1-9A-Za-z][^OIl]{50,51}$', wif):
        raise ValueError("Invalid WIF format")
    
    decoded = base58.b58decode(wif)
    hex_str = decoded[1:-4].hex()  # Remove the prefix byte (0x80) and checksum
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
    ripemd160 = hashlib.new('ripemd160', sha256).digest()
    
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
                match = re.search(r'[5KL][1-9A-Za-z][^OIl]{50,51}', line.strip())
                if match:
                    wif = match.group(0)
                    try:
                        # Convert WIF to hexadecimal private key
                        private_key_hex = wif_to_hex(wif)
                        # Convert private key to public key
                        public_key_hex = private_key_to_public_key(private_key_hex)
                        # Convert public key to Bitcoin address
                        address = public_key_to_address(public_key_hex)
                        print(f"{address}")
                    except Exception as e:
                        print(f"Error processing WIF '{wif}': {e}")
                else:
                    print(f"Invalid WIF in line: '{line.strip()}'")
    except Exception as e:
        print(f"Error reading file: {e}")

if __name__ == "__main__":
    import sys
    if len(sys.argv) != 2:
        print("Usage: python wif_to_address.py wif.txt")
        sys.exit(1)

    file_path = sys.argv[1]
    process_file(file_path)
