# Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
# Conversation: Word List Clarification
# Conversation ID: 67a23910-dbf4-8004-9756-38a0040759e3
# Created: 2025-02-04T15:58:09.335786+00:00  Concepts: BIP39/32/44 derivation; Bitcoin puzzles; secp256k1 arithmetic
# Export path: scripts/1886--word-list-clarification--67a23910-dbf4-8004-9756-38a0040759e3/005.py  SHA256: 3ebb5b779e13cdf71a8cebaf9d2af93f6db38802dbff0df9dccb32e4a265962b
import hashlib
import ecdsa

# Base58 alphabet used in Bitcoin
ALPHABET = '123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz'

# -------------------------------
# Step 1: Pad the private key
# -------------------------------
def pad_private_key(key_hex: str) -> str:
    """
    Ensure the private key is 64 hex characters (256 bits) by adding leading zeroes.
    """
    return key_hex.zfill(64)

# -------------------------------
# Step 2: Derive the compressed public key
# -------------------------------
def private_key_to_compressed_public_key(private_key_hex: str) -> bytes:
    """
    Given a 64-character hex private key, derive the compressed public key.
    Compressed public key is 33 bytes: 1-byte prefix (02 or 03) + 32 bytes of X coordinate.
    """
    # Convert hex to bytes
    private_key_bytes = bytes.fromhex(private_key_hex)
    
    # Use ecdsa library to get the signing key (private key) and verifying key (public key)
    sk = ecdsa.SigningKey.from_string(private_key_bytes, curve=ecdsa.SECP256k1)
    vk = sk.get_verifying_key()
    
    # The uncompressed public key is 65 bytes:
    # 0x04 || 32-byte X coordinate || 32-byte Y coordinate
    uncompressed_pubkey = b'\x04' + vk.to_string()
    
    # Split into X and Y coordinates (each 32 bytes)
    x = vk.to_string()[:32]
    y = vk.to_string()[32:]
    
    # Convert y to an integer to decide the prefix:
    y_int = int.from_bytes(y, 'big')
    if y_int % 2 == 0:
        prefix = b'\x02'
    else:
        prefix = b'\x03'
    
    # The compressed public key is: prefix + X coordinate
    compressed_pubkey = prefix + x
    return compressed_pubkey

# -------------------------------
# Step 3: Compute Hash160
# -------------------------------
def hash160(data: bytes) -> bytes:
    """
    Hash160 = RIPEMD-160(SHA-256(data))
    """
    sha256_hash = hashlib.sha256(data).digest()
    ripemd160 = hashlib.new('ripemd160', sha256_hash).digest()
    return ripemd160

# -------------------------------
# Step 4: Build the binary Bitcoin address
# -------------------------------
def build_binary_address(pubkey_hash: bytes) -> bytes:
    """
    Create the 25-byte binary Bitcoin address.
    Steps:
      - Prepend version byte (0x00 for mainnet).
      - Compute the double SHA-256 checksum and take the first 4 bytes.
      - Append the checksum.
    """
    # Prepend version byte: 0x00 for mainnet P2PKH addresses
    extended = b'\x00' + pubkey_hash
    
    # Compute checksum: double SHA256 of extended, then take first 4 bytes
    checksum = hashlib.sha256(hashlib.sha256(extended).digest()).digest()[:4]
    
    # Concatenate extended and checksum to form 25-byte binary address
    binary_address = extended + checksum
    return binary_address

# -------------------------------
# Step 5: Base58Check encoding
# -------------------------------
def base58_encode(b: bytes) -> str:
    """
    Encode bytes using Base58Check encoding.
    """
    # Convert bytes to integer
    num = int.from_bytes(b, 'big')
    
    # Encode to Base58 string
    encode = ''
    while num > 0:
        num, rem = divmod(num, 58)
        encode = ALPHABET[rem] + encode
    
    # Add '1' for each leading 0 byte in the binary data
    n_pad = 0
    for byte in b:
        if byte == 0:
            n_pad += 1
        else:
            break
    return '1' * n_pad + encode

# -------------------------------
# Final Function: Private Key to Bitcoin Address
# -------------------------------
def privkey_to_address(private_key_hex: str) -> str:
    """
    Convert a hex private key into its corresponding Bitcoin address.
    """
    # 1. Pad the key to 64 hex characters
    padded_key = pad_private_key(private_key_hex)
    
    # 2. Derive the compressed public key
    pubkey = private_key_to_compressed_public_key(padded_key)
    
    # 3. Compute the hash160 of the public key
    pubkey_hash = hash160(pubkey)
    
    # 4. Build the binary address (version + pubkey_hash + checksum)
    binary_address = build_binary_address(pubkey_hash)
    
    # 5. Base58Check encode the binary address
    address = base58_encode(binary_address)
    return address

# -------------------------------
# Example Usage
# -------------------------------
if __name__ == '__main__':
    # Original short private key
    private_key_hex = "5065dae9e56bc6bdd"
    
    # Pad the private key
    padded_key = pad_private_key(private_key_hex)
    print("Padded Private Key:", padded_key)
    
    # Convert to Bitcoin address
    address = privkey_to_address(private_key_hex)
    print("Derived Bitcoin Address:", address)
