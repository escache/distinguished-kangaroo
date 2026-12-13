# Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
# Conversation: RIPEMD-160 Hash Error Fix
# Conversation ID: 67af94f7-9a98-8004-a74c-71fc909b1155
# Created: 2025-02-14T19:09:43.827500+00:00  Concepts: Bitcoin puzzles; secp256k1 arithmetic
# Export path: scripts/1926--ripemd-160-hash-error-fix--67af94f7-9a98-8004-a74c-71fc909b1155/011.py  SHA256: 4b6cf22362ce9ee749a7448a25b63c4578475291d0a4152e7b63983b1be20979
   def private_key_to_address(private_key: int) -> str:
       """Generate UNCOMPRESSED Bitcoin address with proper validation"""
       debug_print("=" * 80)
       debug_print("STARTING PRIVATE KEY TO ADDRESS CONVERSION")
       debug_print("=" * 80)
       debug_print(f"Input private key (decimal): {private_key}")
       debug_print(f"Input private key (hex): {hex(private_key)}")
       debug_print(f"Input private key bit length: {private_key.bit_length()}")
       
       # Convert to zero-padded 32-byte hex string
       privkey_hex = format(private_key, '064x')  # This already ensures 64-character length
       debug_print("\n" + "=" * 60)
       debug_print("HEX CONVERSION AND VALIDATION:")
       debug_print(f"Formatted private key hex: {privkey_hex}")
       debug_print(f"Hex length: {len(privkey_hex)} characters")
       debug_print(f"Hex validity: {'valid' if all(c in '0123456789abcdef' for c in privkey_hex) else 'INVALID'}")
       
       # Validate length before conversion
       if len(privkey_hex) != 64:
           raise ValueError(f"Invalid private key length: {len(privkey_hex)} chars")
       
       # Convert to bytes with proper padding
       debug_print("\n" + "=" * 60)
       debug_print("BYTES CONVERSION PROCESS:")
       try:
           privkey_bytes = bytes.fromhex(privkey_hex)
           debug_print("Bytes conversion successful")
           debug_print(f"Byte length: {len(privkey_bytes)} bytes")
           debug_print(f"Byte representation (hex): {privkey_bytes.hex()}")
           debug_print(f"Byte representation (decimal): {list(privkey_bytes)}")
       except ValueError as e:
           raise ValueError(f"Invalid hex string: {privkey_hex}") from e
   
       # Generate public key with full 32-byte coordinates
       debug_print("\n" + "=" * 60)
       debug_print("PUBLIC KEY GENERATION:")
       try:
           sk = SigningKey.from_string(privkey_bytes, curve=SECP256k1)
           vk = sk.get_verifying_key()
           x_coord = vk.pubkey.point.x()
           y_coord = vk.pubkey.point.y()
           debug_print("Public key coordinates calculated successfully")
           debug_print(f"X coordinate (hex): {hex(x_coord)}")
           debug_print(f"X coordinate (decimal): {x_coord}")
           debug_print(f"Y coordinate (hex): {hex(y_coord)}")
           debug_print(f"Y coordinate (decimal): {y_coord}")
           debug_print(f"X coordinate bit length: {x_coord.bit_length()}")
           debug_print(f"Y coordinate bit length: {y_coord.bit_length()}")
       except Exception as e:
           raise Exception(f"Public key generation failure: {e}") from e
   
       # Ensure proper 32-byte padding for coordinates
       debug_print("\n" + "=" * 60)
       debug_print("PUBLIC KEY PADDING AND FORMATTING:")
       pubkey_bytes = b'\x04' + \
           x_coord.to_bytes(32, 'big').ljust(32, b'\x00') + \
           y_coord.to_bytes(32, 'big').ljust(32, b'\x00')
       debug_print(f"Full public key length: {len(pubkey_bytes)} bytes")
       debug_print(f"Public key prefix: 0x04{' (uncompressed)' if pubkey_bytes[0] == 0x04 else ''}")
       debug_print(f"Full public key (hex): {pubkey_bytes.hex()}")
       debug_print(f"Public key structure verification: {'valid' if len(pubkey_bytes) == 65 else 'INVALID'}")
   
       # Create address using cryptos' hash160
       debug_print("\n" + "=" * 60)
       debug_print("HASHING PROCESS:")
       from cryptos import hash160  # Use Karpathy's pure-Python hash160
       debug_print("Performing hash160 (SHA-256 followed by RIPEMD-160) using cryptos...")
       hash160_value = hash160(pubkey_bytes)
       debug_print(f"Hash160 result (hex): {hash160_value.hex()}")
       debug_print(f"Hash160 length: {len(hash160_value)} bytes")
   
       # Base58Check encoding with explicit version byte
       debug_print("\n" + "=" * 60)
       debug_print("BASE58CHECK ENCODING:")
       version_and_hash = b'\x00' + hash160_value
       debug_print(f"Version byte + Hash160 (hex): {version_and_hash.hex()}")
       debug_print(f"Checksum calculation input: {version_and_hash.hex()}")
       
       address = base58.b58encode_check(version_and_hash).decode()
       debug_print("\n" + "=" * 60)
       debug_print("FINAL ADDRESS VERIFICATION:")
       debug_print(f"Final address: {address}")
       debug_print(f"Address length: {len(address)} characters")
       debug_print(f"Address validity: {'valid' if address[0] == '1' else 'POTENTIALLY INVALID'}")
       debug_print("=" * 60 + "\n")
       
       return address
   
