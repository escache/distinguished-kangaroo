# Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
# Conversation: Solution Verification Results
# Conversation ID: 67aea66a-c4f0-8004-9464-c9626b56b826
# Created: 2025-02-14T02:11:54.975423+00:00  Concepts: secp256k1 arithmetic
# Export path: scripts/1924--solution-verification-results--67aea66a-c4f0-8004-9464-c9626b56b826/001.py  SHA256: 59d9c6bfcba9ac428a6ea4a030a8099be7e0b2c4beefa586a76f47cf2dc1b5f6
import hashlib
import base58
from ecdsa import SigningKey, SECP256k1

def private_key_to_address(private_key_hex):
    # Remove potential "0x" prefix and convert hex string to bytes.
    if private_key_hex.startswith("0x"):
        private_key_hex = private_key_hex[2:]
    private_key_bytes = bytes.fromhex(private_key_hex)

    # Generate the public key using the secp256k1 curve.
    sk = SigningKey.from_string(private_key_bytes, curve=SECP256k1)
    vk = sk.get_verifying_key()

    # Get the raw public key bytes (uncompressed, 64 bytes).
    public_key_bytes = vk.to_string()

    # Split into X and Y coordinates.
    x = public_key_bytes[:32]
    y = public_key_bytes[32:]
    y_int = int.from_bytes(y, byteorder='big')

    # Determine the prefix for the compressed public key.
    prefix = b'\x02' if (y_int % 2 == 0) else b'\x03'
    compressed_pubkey = prefix + x

    # Perform SHA-256 hashing on the compressed public key.
    sha256_pk = hashlib.sha256(compressed_pubkey).digest()

    # Then perform RIPEMD-160 hashing.
    ripemd160 = hashlib.new('ripemd160')
    ripemd160.update(sha256_pk)
    hashed_pubkey = ripemd160.digest()

    # Prepend the network byte (0x00 for Bitcoin mainnet).
    network_byte = b'\x00'
    network_hashed_pk = network_byte + hashed_pubkey

    # Compute the checksum by taking a double SHA-256 and then the first 4 bytes.
    checksum = hashlib.sha256(hashlib.sha256(network_hashed_pk).digest()).digest()[:4]

    # Append the checksum to the network_hashed_pk.
    binary_address = network_hashed_pk + checksum

    # Convert to a Base58Check encoded string.
    address = base58.b58encode(binary_address)
    return address.decode()

# Example: Private key at index 148
private_key_148 = "f341d75e39e4c07776587f41b4aaffdefcb239da3e3ed3e4a833053125d0ffff"
address_148 = private_key_to_address(private_key_148)
print("Index 148 Address:", address_148)
