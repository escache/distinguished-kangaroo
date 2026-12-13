# Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
# Conversation: Private key address generation
# Conversation ID: 67ae43ed-16d8-8004-a0f9-2d5fc34530f5
# Created: 2025-02-13T19:11:41.291490+00:00  Concepts: secp256k1 arithmetic
# Export path: scripts/1923--private-key-address-generation--67ae43ed-16d8-8004-a0f9-2d5fc34530f5/005.py  SHA256: fd1554b8c688ddb861942e19a19bf8502aa7f3297315269c8f9de560df430265
import hashlib
import base58
import logging
from ecdsa import SigningKey, SECP256k1

def private_key_to_address(private_key: int) -> str:
    """Generate an uncompressed Bitcoin address from a private key integer"""
    # Convert private key to a 64-character hex string
    privkey_hex = format(private_key, '064x')
    logging.debug(f"Private key hex: {privkey_hex}")
    privkey_bytes = bytes.fromhex(privkey_hex)
    
    # Generate public key using secp256k1 (uncompressed)
    sk = SigningKey.from_string(privkey_bytes, curve=SECP256k1)
    vk = sk.get_verifying_key().to_string()  # uncompressed key (64 bytes)
    pubkey_bytes = b'\x04' + vk  # prepend 0x04 for uncompressed format
    
    # First SHA256 of the public key
    sha256_hash = hashlib.sha256(pubkey_bytes).digest()
    
    # RIPEMD160 hash of the SHA256 hash
    ripemd160 = hashlib.new('ripemd160')
    ripemd160.update(sha256_hash)
    hash160 = ripemd160.digest()
    
    # Add version byte (0x00 for mainnet)
    versioned = b'\x00' + hash160
    
    # Compute the checksum: first 4 bytes of double SHA256 of the versioned hash
    checksum = hashlib.sha256(hashlib.sha256(versioned).digest()).digest()[:4]
    
    # Construct the full binary Bitcoin address
    binary_addr = versioned + checksum
    
    # Encode in Base58Check
    address = base58.b58encode(binary_addr).decode()
    
    logging.debug(f"Generated address {address} from private key 0x{private_key:x}")
    return address
