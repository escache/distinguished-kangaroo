# Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
# Conversation: RIPEMD-160 Hash Error Fix
# Conversation ID: 67af94f7-9a98-8004-a74c-71fc909b1155
# Created: 2025-02-14T19:09:43.827500+00:00  Concepts: Bitcoin puzzles; secp256k1 arithmetic
# Export path: scripts/1926--ripemd-160-hash-error-fix--67af94f7-9a98-8004-a74c-71fc909b1155/076.py  SHA256: 826a0afabbb0329ba49a5d4fbe5951b6aec67a5037320617cf829f7a339af2cd
def private_key_to_address(private_key: int) -> str:
    """
    Generate an uncompressed Bitcoin address from a private key.
    The private key is first converted to a 32-byte (64 hex characters) string.
    This implementation uses the ecdsa library directly for public key derivation.
    """
    try:
        # Convert the integer to a 64-character hex string (zero-padded to 32 bytes)
        key_hex = format(private_key, 'x').zfill(64)
        key_bytes = bytes.fromhex(key_hex)
        
        # Use the ecdsa library to generate the signing key and the corresponding verifying (public) key.
        from ecdsa import SigningKey, SECP256k1
        import base58
        sk = SigningKey.from_string(key_bytes, curve=SECP256k1)
        vk = sk.get_verifying_key()
        
        # Construct the uncompressed public key (0x04 || X || Y)
        pubkey_bytes = b'\x04' + vk.to_string()
        
        # Compute SHA-256 hash of the public key
        sha256_hash = hashlib.sha256(pubkey_bytes).digest()
        
        # Compute RIPEMD-160 hash of the SHA-256 hash
        ripemd160_hash = hashlib.new('ripemd160', sha256_hash).digest()
        
        # Prepend version byte 0x00 (for Bitcoin mainnet)
        version_and_hash = b'\x00' + ripemd160_hash
        
        # Base58Check encode the result to obtain the address
        address = base58.b58encode_check(version_and_hash).decode()
        return address
    except Exception as e:
        l.error(f"Address generation failed: {str(e)}")
        raise
