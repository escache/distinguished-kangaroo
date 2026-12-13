# Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
# Conversation: Transaction Parsing Fix
# Conversation ID: 67a95970-cd34-8004-adf9-17549e5fa6c5
# Created: 2025-02-10T01:42:09.015417+00:00  Concepts: BIP39/32/44 derivation; Bitcoin puzzles; Kangaroo/BSGS/Pollard; secp256k1 arithmetic
# Export path: scripts/1908--transaction-parsing-fix--67a95970-cd34-8004-adf9-17549e5fa6c5/083.py  SHA256: adc69725b34ca604ca1b6d47f0c2cdbbef06e56fd8d3522b73cac7ddd0ec5181
import hashlib
import ecdsa
import base58

def private_key_to_uncompressed_address(priv_key_hex: str) -> str:
    # Convert the private key (hex) to bytes.
    priv_key_bytes = bytes.fromhex(priv_key_hex)
    
    # Create an ECDSA SigningKey using the SECP256k1 curve.
    sk = ecdsa.SigningKey.from_string(priv_key_bytes, curve=ecdsa.SECP256k1)
    vk = sk.get_verifying_key()
    
    # Get the uncompressed public key: prefix 0x04 followed by the x and y coordinates.
    uncompressed_pubkey = b'\x04' + vk.to_string()
    
    # Compute the SHA256 hash of the public key.
    sha256_pubkey = hashlib.sha256(uncompressed_pubkey).digest()
    
    # Compute the RIPEMD160 hash of the SHA256 result.
    ripemd160 = hashlib.new('ripemd160', sha256_pubkey).digest()
    
    # Prepend the version byte (0x00 for Bitcoin mainnet).
    versioned_payload = b'\x00' + ripemd160
    
    # Compute the double SHA256 of the versioned payload.
    checksum = hashlib.sha256(hashlib.sha256(versioned_payload).digest()).digest()[:4]
    
    # Concatenate the versioned payload and checksum.
    full_payload = versioned_payload + checksum
    
    # Encode the result in Base58Check.
    address = base58.b58encode(full_payload)
    return address.decode()

# Our candidate private key for Puzzle 67 (256-bit padded representation of 103)
candidate_priv_key = "0000000000000000000000000000000000000000000000000000000000000067"

address = private_key_to_uncompressed_address(candidate_priv_key)
print("Uncompressed Address:", address)
