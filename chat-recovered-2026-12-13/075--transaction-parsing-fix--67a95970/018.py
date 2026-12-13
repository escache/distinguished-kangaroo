# Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
# Conversation: Transaction Parsing Fix
# Conversation ID: 67a95970-cd34-8004-adf9-17549e5fa6c5
# Created: 2025-02-10T01:42:09.015417+00:00  Concepts: BIP39/32/44 derivation; Bitcoin puzzles; Kangaroo/BSGS/Pollard; secp256k1 arithmetic
# Export path: scripts/1908--transaction-parsing-fix--67a95970-cd34-8004-adf9-17549e5fa6c5/085.py  SHA256: 2548f8e74716a736f50d795130089de9cff10e6a321e4f562cf33b813f38cc5e
import hashlib
import ecdsa
import base58

def private_key_to_uncompressed_address(priv_key_hex: str) -> str:
    # Convert the private key (hex) to bytes (must be 32 bytes).
    priv_key_bytes = bytes.fromhex(priv_key_hex)
    
    # Create a SigningKey using the SECP256k1 curve.
    sk = ecdsa.SigningKey.from_string(priv_key_bytes, curve=ecdsa.SECP256k1)
    vk = sk.get_verifying_key()
    
    # Create the uncompressed public key (prefix 0x04 followed by x and y coordinates).
    uncompressed_pubkey = b'\x04' + vk.to_string()
    
    # Compute the SHA-256 hash of the public key.
    sha256_pubkey = hashlib.sha256(uncompressed_pubkey).digest()
    
    # Compute the RIPEMD-160 hash of the SHA-256 result.
    ripemd160 = hashlib.new('ripemd160', sha256_pubkey).digest()
    
    # Prepend the version byte (0x00 for Bitcoin mainnet).
    versioned_payload = b'\x00' + ripemd160
    
    # Compute the checksum: the first 4 bytes of double SHA-256 of the versioned payload.
    checksum = hashlib.sha256(hashlib.sha256(versioned_payload).digest()).digest()[:4]
    
    # Concatenate the versioned payload and checksum.
    full_payload = versioned_payload + checksum
    
    # Encode in Base58Check.
    address = base58.b58encode(full_payload)
    return address.decode()

# Candidate Puzzle 67 private key (padded to 32 bytes)
candidate_priv_key = "0000000000000000000000000000000000000000000000000000000000000067"

address = private_key_to_uncompressed_address(candidate_priv_key)
print("Derived Uncompressed Address:", address)
