# Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
# Conversation: RIPEMD-160 Hash Error Fix
# Conversation ID: 67af94f7-9a98-8004-a74c-71fc909b1155
# Created: 2025-02-14T19:09:43.827500+00:00  Concepts: Bitcoin puzzles; secp256k1 arithmetic
# Export path: scripts/1926--ripemd-160-hash-error-fix--67af94f7-9a98-8004-a74c-71fc909b1155/009.py  SHA256: ff4c1caeb75e3981ead7602fee260197292b93bbaf64135249fdd71542eef934
def private_key_to_address(private_key: int) -> str:
    """Generate UNCOMPRESSED Bitcoin address with proper validation"""
    logging.debug("=" * 80)
    logging.debug("STARTING PRIVATE KEY TO ADDRESS CONVERSION")
    logging.debug("=" * 80)
    logging.debug(f"Input private key (decimal): {private_key}")
    logging.debug(f"Input private key (hex): {hex(private_key)}")
    logging.debug(f"Input private key bit length: {private_key.bit_length()}")
    
    # Convert to zero-padded 32-byte hex string
    privkey_hex = format(private_key, '064x')  # This already ensures 64-character length
    logging.debug("\n" + "=" * 60)
    logging.debug("HEX CONVERSION AND VALIDATION:")
    logging.debug(f"Formatted private key hex: {privkey_hex}")
    logging.debug(f"Hex length: {len(privkey_hex)} characters")
    logging.debug(f"Hex validity: {'valid' if all(c in '0123456789abcdef' for c in privkey_hex) else 'INVALID'}")
    
    # Validate length before conversion
    if len(privkey_hex) != 64:
        logging.error("\n" + "!" * 60)
        logging.error("CRITICAL VALIDATION FAILURE: PRIVATE KEY LENGTH")
        logging.error(f"Expected 64 characters, got {len(privkey_hex)}")
        logging.error(f"Invalid hex string: {privkey_hex}")
        logging.error("!" * 60)
        raise ValueError(f"Invalid private key length: {len(privkey_hex)} chars")
    
    # Convert to bytes with proper padding
    logging.debug("\n" + "=" * 60)
    logging.debug("BYTES CONVERSION PROCESS:")
    try:
        privkey_bytes = bytes.fromhex(privkey_hex)
        logging.debug("Bytes conversion successful")
        logging.debug(f"Byte length: {len(privkey_bytes)} bytes")
        logging.debug(f"Byte representation (hex): {privkey_bytes.hex()}")
        logging.debug(f"Byte representation (decimal): {list(privkey_bytes)}")
    except ValueError as e:
        logging.error("\n" + "!" * 60)
        logging.error("BYTE CONVERSION ERROR DETAILS:")
        logging.error(f"Failed hex string: {privkey_hex}")
        logging.error(f"Error type: {type(e).__name__}")
        logging.error(f"Error message: {str(e)}")
        logging.error("!" * 60)
        raise ValueError(f"Invalid hex string: {privkey_hex}") from e

    # Generate public key with full 32-byte coordinates
    logging.debug("\n" + "=" * 60)
    logging.debug("PUBLIC KEY GENERATION:")
    try:
        sk = SigningKey.from_string(privkey_bytes, curve=SECP256k1)
        vk = sk.get_verifying_key()
        x_coord = vk.pubkey.point.x()
        y_coord = vk.pubkey.point.y()
        logging.debug("Public key coordinates calculated successfully")
        logging.debug(f"X coordinate (hex): {hex(x_coord)}")
        logging.debug(f"X coordinate (decimal): {x_coord}")
        logging.debug(f"Y coordinate (hex): {hex(y_coord)}")
        logging.debug(f"Y coordinate (decimal): {y_coord}")
        logging.debug(f"X coordinate bit length: {x_coord.bit_length()}")
        logging.debug(f"Y coordinate bit length: {y_coord.bit_length()}")
    except Exception as e:
        logging.error("\n" + "!" * 60)
        logging.error("PUBLIC KEY GENERATION FAILURE:")
        logging.error(f"Error type: {type(e).__name__}")
        logging.error(f"Error message: {str(e)}")
        logging.error("!" * 60)
        raise
    
    # Ensure proper 32-byte padding for coordinates
    logging.debug("\n" + "=" * 60)
    logging.debug("PUBLIC KEY PADDING AND FORMATTING:")
    pubkey_bytes = b'\x04' + \
        x_coord.to_bytes(32, 'big').ljust(32, b'\x00') + \
        y_coord.to_bytes(32, 'big').ljust(32, b'\x00')
    logging.debug(f"Full public key length: {len(pubkey_bytes)} bytes")
    logging.debug(f"Public key prefix: 0x04{' (uncompressed)' if pubkey_bytes[0] == 0x04 else ''}")
    logging.debug(f"Full public key (hex): {pubkey_bytes.hex()}")
    logging.debug(f"Public key structure verification: {'valid' if len(pubkey_bytes) == 65 else 'INVALID'}")

    # Create address using cryptos' hash160
    logging.debug("\n" + "=" * 60)
    logging.debug("HASHING PROCESS:")
    from cryptos import hash160  # Use Karpathy's pure-Python hash160
    logging.debug("Performing hash160 (SHA-256 followed by RIPEMD-160) using cryptos...")
    hash160_value = hash160(pubkey_bytes)
    logging.debug(f"Hash160 result (hex): {hash160_value.hex()}")
    logging.debug(f"Hash160 length: {len(hash160_value)} bytes")

    # Base58Check encoding with explicit version byte
    logging.debug("\n" + "=" * 60)
    logging.debug("BASE58CHECK ENCODING:")
    version_and_hash = b'\x00' + hash160_value
    logging.debug(f"Version byte + Hash160 (hex): {version_and_hash.hex()}")
    logging.debug(f"Checksum calculation input: {version_and_hash.hex()}")
    
    address = base58.b58encode_check(version_and_hash).decode()
    logging.debug("\n" + "=" * 60)
    logging.debug("FINAL ADDRESS VERIFICATION:")
    logging.debug(f"Final address: {address}")
    logging.debug(f"Address length: {len(address)} characters")
    logging.debug(f"Address validity: {'valid' if address[0] == '1' else 'POTENTIALLY INVALID'}")
    logging.debug("=" * 60 + "\n")
    
    return address
