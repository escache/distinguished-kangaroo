# Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
# Conversation: Transaction Parsing Fix
# Conversation ID: 67a95970-cd34-8004-adf9-17549e5fa6c5
# Created: 2025-02-10T01:42:09.015417+00:00  Concepts: BIP39/32/44 derivation; Bitcoin puzzles; Kangaroo/BSGS/Pollard; secp256k1 arithmetic
# Export path: scripts/1908--transaction-parsing-fix--67a95970-cd34-8004-adf9-17549e5fa6c5/084.py  SHA256: b32e47f90468a684018f3b7c7d522fd0fef9d29475b46addb5f5db73411c7a15
import hashlib
import ecdsa
import base58

def private_key_to_uncompressed_address(priv_key_hex: str) -> str:
    # Convert the private key (hex) to bytes.
    priv_key_bytes = bytes.fromhex(priv_key_hex)
    
    # Create a SigningKey using the SECP256k1 curve.
    sk = ecdsa.SigningKey.from_string(priv_key_bytes, curve=ecdsa.SECP256k1)
    vk = sk.get_verifying_key()
    
    # Uncompressed public key: 0x04 + x (32 bytes) + y (32 bytes)
    uncompressed_pubkey = b'\x04' + vk.to_string()
    
    # SHA-256 hash of the public key.
    sha256_pubkey = hashlib.sha256(uncompressed_pubkey).digest()
    
    # RIPEMD-160 hash of the SHA-256 hash.
    ripemd160 = hashlib.new('ripemd160', sha256_pubkey).digest()
    
    # Prepend the version byte (0x00 for mainnet).
    versioned_payload = b'\x00' + ripemd160
    
    # Compute the checksum (first 4 bytes of double SHA-256).
    checksum = hashlib.sha256(hashlib.sha256(versioned_payload).digest()).digest()[:4]
    
    # Concatenate the versioned payload and checksum.
    full_payload = versioned_payload + checksum
    
    # Base58Check encode the result.
    address = base58.b58encode(full_payload)
    return address.decode()

# For Puzzle 67, the correct candidate private key should be:
candidate_priv_key = "0000000000000000000000000000000000000000000000000000000000000067"

address = private_key_to_uncompressed_address(candidate_priv_key)
print("Uncompressed Address:", address)
