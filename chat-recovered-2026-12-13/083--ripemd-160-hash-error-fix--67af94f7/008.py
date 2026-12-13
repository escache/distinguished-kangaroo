# Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
# Conversation: RIPEMD-160 Hash Error Fix
# Conversation ID: 67af94f7-9a98-8004-a74c-71fc909b1155
# Created: 2025-02-14T19:09:43.827500+00:00  Concepts: Bitcoin puzzles; secp256k1 arithmetic
# Export path: scripts/1926--ripemd-160-hash-error-fix--67af94f7-9a98-8004-a74c-71fc909b1155/071.py  SHA256: b0093678080460431211663a9c4741b4bebf18bb48eb1a88f1dc098e6658a4c1
def private_key_to_address(private_key: int) -> str:
    """
    Generate an uncompressed Bitcoin address from a private key.
    This implementation uses the ecdsa library directly.
    """
    from ecdsa import SigningKey, SECP256k1
    import base58

    # Convert the private key to 32-byte representation (padded)
    privkey_bytes = private_key.to_bytes(32, 'big')
    
    # Generate the ECDSA signing key and corresponding verifying (public) key
    sk = SigningKey.from_string(privkey_bytes, curve=SECP256k1)
    vk = sk.get_verifying_key()
    
    # Create the uncompressed public key (0x04 + X + Y)
    pubkey_bytes = b'\x04' + vk.to_string()
    
    # Compute hash160 (SHA256 then RIPEMD160)
    h_sha = hashlib.sha256(pubkey_bytes).digest()
    h_ripemd = hashlib.new('ripemd160', h_sha).digest()
    
    # Prepend version byte 0x00 (for Bitcoin mainnet)
    vh160 = b'\x00' + h_ripemd
    
    # Base58Check encode
    address = base58.b58encode_check(vh160).decode()
    return address
