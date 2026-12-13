# Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
# Conversation: Transaction Parsing Fix
# Conversation ID: 67a95970-cd34-8004-adf9-17549e5fa6c5
# Created: 2025-02-10T01:42:09.015417+00:00  Concepts: BIP39/32/44 derivation; Bitcoin puzzles; Kangaroo/BSGS/Pollard; secp256k1 arithmetic
# Export path: scripts/1908--transaction-parsing-fix--67a95970-cd34-8004-adf9-17549e5fa6c5/019.py  SHA256: d58a56c9774c3c0f3673d5871d8c581b3184169c26ddf240ce029f3509693211
import hashlib, ecdsa, base58

# Your private key as a 256-bit integer in hex (padded to 64 hex digits)
private_key_hex = "00000000000000000000000000000000000000000000000000000000068222c1ac004e609c"
private_key_bytes = bytes.fromhex(private_key_hex)

# Create a SigningKey using the SECP256k1 curve.
sk = ecdsa.SigningKey.from_string(private_key_bytes, curve=ecdsa.SECP256k1)
vk = sk.get_verifying_key()

# Get the compressed public key.
public_key_bytes = vk.to_string()
# Determine prefix: if the last byte of y is even, prefix = 0x02, else 0x03.
y = public_key_bytes[32:]
prefix = b'\x02' if (int.from_bytes(y, 'big') % 2 == 0) else b'\x03'
compressed_pubkey = prefix + public_key_bytes[:32]

# Compute the public key hash.
sha256_pubkey = hashlib.sha256(compressed_pubkey).digest()
ripemd160 = hashlib.new('ripemd160', sha256_pubkey).digest()

# Prepend version byte (0x00 for Bitcoin mainnet).
payload = b'\x00' + ripemd160

# Compute the checksum.
checksum = hashlib.sha256(hashlib.sha256(payload).digest()).digest()[:4]

# Compute the final Base58Check encoded address.
address = base58.b58encode(payload + checksum)
print(address.decode())
