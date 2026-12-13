# Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
# Conversation: Private key address generation
# Conversation ID: 67ae43ed-16d8-8004-a0f9-2d5fc34530f5
# Created: 2025-02-13T19:11:41.291490+00:00  Concepts: secp256k1 arithmetic
# Export path: scripts/1923--private-key-address-generation--67ae43ed-16d8-8004-a0f9-2d5fc34530f5/003.py  SHA256: 37b2f037373383de39305c7248034803fd2afbd6ce3b54acf09ec12ca4e4de7f
import hashlib
import base58
import logging
from ecdsa import SigningKey, SECP256k1

def private_key_to_address(private_key: int) -> str:
    """Generate uncompressed Bitcoin address from private key integer"""
    # Convert to 64-char hex string with leading zeros
    privkey_hex = format(private_key, '064x')
    logging.debug(f"Private key hex: {privkey_hex}")
    privkey_bytes = bytes.fromhex(privkey_hex)
    
    # Generate public key using secp256k1 (uncompressed)
    sk = SigningKey.from_string(privkey_bytes, curve=SECP256k1)
    # For uncompressed public key, prepend 0x04
    vk = sk.get_verifying_key().to_string()
    pubkey_bytes = b'\x04' + vk
    
    # First, SHA256 of the public key
    sha256_hash = hashlib.sha256(pubkey_bytes).digest()
    
    # Then, RIPEMD160 hash the SHA256 hash
    ripemd160 = hashlib.new('ripemd160')
    ripemd160.update(sha256_hash)
    hash160 = ripemd160.digest()
    
    # Add version byte (0x00 for mainnet addresses)
    versioned = b'\x00' + hash160
    
    # Double SHA256 for checksum
    checksum = hashlib.sha256(hashlib.sha256(versioned).digest()).digest()[:4]
    
    # Combine and encode to Base58Check
    binary_addr = versioned + checksum
    address = base58.b58encode(binary_addr).decode()
    
    logging.debug(f"Generated address {address} from private key 0x{private_key:x}")
    return address
