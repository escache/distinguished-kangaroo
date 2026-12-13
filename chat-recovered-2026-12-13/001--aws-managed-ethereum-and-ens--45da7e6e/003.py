# Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
# Conversation: AWS managed Ethereum and ENS
# Conversation ID: 45da7e6e-488c-47a0-b40f-20713fa6bc5b
# Created: 2023-03-21T04:51:49.137723+00:00  Concepts: secp256k1 arithmetic
# Export path: scripts/0025--aws-managed-ethereum-and-ens--45da7e6e-488c-47a0-b40f-20713fa6bc5b/006.py  SHA256: 291fc3ab0779e0791355d4b03472066d210e44a4ac29f7723fea7034d9339c9d
import hashlib
import base58

def private_key_to_address(private_key):
    # Step 1: Create a hex representation of the private key
    private_key_hex = bytes.fromhex(private_key)

    # Step 2: Perform SHA-256 hash on the private key
    sha256_hash = hashlib.sha256(private_key_hex).digest()

    # Step 3: Perform RIPEMD-160 hash on the SHA-256 hash
    ripemd_hash = hashlib.new('ripemd160', sha256_hash).digest()

    # Step 4: Add version byte to the RIPEMD-160 hash (0x00 for mainnet)
    version_ripemd_hash = b'\x00' + ripemd_hash

    # Step 5: Perform double SHA-256 hash on the version + RIPEMD-160 hash
    checksum = hashlib.sha256(hashlib.sha256(version_ripemd_hash).digest()).digest()[:4]

    # Step 6: Append the 4-byte checksum to the version + RIPEMD-160 hash
    address_hex = version_ripemd_hash + checksum

    # Step 7: Base58 encode the address hex
    return base58.b58encode(address_hex).decode('utf-8')
