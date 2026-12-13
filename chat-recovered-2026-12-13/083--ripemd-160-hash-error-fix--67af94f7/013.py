# Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
# Conversation: RIPEMD-160 Hash Error Fix
# Conversation ID: 67af94f7-9a98-8004-a74c-71fc909b1155
# Created: 2025-02-14T19:09:43.827500+00:00  Concepts: Bitcoin puzzles; secp256k1 arithmetic
# Export path: scripts/1926--ripemd-160-hash-error-fix--67af94f7-9a98-8004-a74c-71fc909b1155/077.py  SHA256: 5173005902c2efac9e387457af4d11c206124a532e09035ce5b76b4a0b89685a
def private_key_to_address(private_key: int) -> str:
    """
    Generate an uncompressed Bitcoin address from a private key.
    This function uses the cryptos library's Bitcoin() and EC.bytes_to_int,
    but ensures the private key is represented as a 32-byte (64 hex character) value.
    """
    try:
        # Convert the integer to a hex string and zero-pad to 64 characters (32 bytes)
        key_hex = format(private_key, '064x')
        l.debug(f"Private key hex: {key_hex}")
        privkey_bytes = bytes.fromhex(key_hex)
        l.debug(f"Private key bytes: {privkey_bytes.hex()}")
        
        # Use the Bitcoin() object from your cryptos library
        c = Bitcoin()
        
        # Convert the 32-byte key into an integer using EC.bytes_to_int
        secret = EC.bytes_to_int(privkey_bytes)
        l.debug(f"Secret integer: {secret}")
        
        # Generate the Bitcoin address (uncompressed)
        addr = c.privkey_to_address(secret, compressed=False)
        if addr is None:
            raise ValueError("Address generation returned None")
        l.debug(f"Generated address: {addr}")
        return addr
    except Exception as e:
        l.error(f"Address generation failed: {str(e)}")
        raise
