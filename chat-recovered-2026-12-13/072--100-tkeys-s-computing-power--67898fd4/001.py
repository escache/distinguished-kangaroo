# Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
# Conversation: 100 TKeys/s Computing Power
# Conversation ID: 67898fd4-7ef8-8004-8656-2f454e7df076
# Created: 2025-01-16T23:01:40.645936+00:00  Concepts: BIP39/32/44 derivation; Bitcoin puzzles; Kangaroo/BSGS/Pollard; secp256k1 arithmetic
# Export path: scripts/1846--100-tkeys-s-computing-power--67898fd4-7ef8-8004-8656-2f454e7df076/001.py  SHA256: 14c5251a1f34fefaa2dd2f72996787dd1f817b76bbb00c302c6ff6b3a67cc6b5
import hashlib
import base58

def public_key_to_address(public_key):
    # Step 1: Apply SHA-256 and then RIPEMD-160 to the public key
    sha256_hash = hashlib.sha256(public_key.encode()).digest()
    ripemd160_hash = hashlib.new('ripemd160', sha256_hash).digest()

    # Step 2: Add version byte (0x00 for P2PKH mainnet addresses)
    versioned_payload = b'\x00' + ripemd160_hash

    # Step 3: Calculate the checksum (first 4 bytes of the double SHA-256 of the versioned payload)
    checksum = hashlib.sha256(hashlib.sha256(versioned_payload).digest()).digest()[:4]

    # Step 4: Add checksum to the end of the versioned payload
    address_payload = versioned_payload + checksum

    # Step 5: Encode in Base58Check format
    address = base58.b58encode(address_payload)
    return address.decode()

# Example usage (replace with actual public key)
public_key = 'your_public_key_here'
address = public_key_to_address(public_key)
print(address)
