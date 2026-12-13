# Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
# Conversation: Bit Position 70 Analysis
# Conversation ID: 683aacec-e4c4-8004-84d1-cba3c65ac6cd
# Created: 2025-05-31T07:17:01.241727+00:00  Concepts: Bitcoin puzzles; secp256k1 arithmetic
# Export path: scripts/2035--bit-position-70-analysis--683aacec-e4c4-8004-84d1-cba3c65ac6cd/015.py  SHA256: a199c5fb545959d3b9757a0ac3eb91e03cf1dbbde840d0e6d15f936e5e9a6946
import hashlib
from ecdsa import SigningKey, SECP256k1
import base58

def base58check_encode(payload: bytes) -> str:
    checksum = hashlib.sha256(hashlib.sha256(payload).digest()).digest()[:4]
    return base58.b58encode(payload + checksum).decode()

# Step 1: padded private key hex (64 hex digits)
privkey_hex = "00000000000000000000000000000000000000000000349B84B6431A6C4EF1".lower()

# Step 2: private key bytes
privkey_bytes = bytes.fromhex(privkey_hex)

# Step 3: generate compressed public key
sk = SigningKey.from_string(privkey_bytes, curve=SECP256k1)
vk = sk.get_verifying_key()

# Get x coordinate
x = vk.pubkey.point.x()
y = vk.pubkey.point.y()

# Compressed pubkey prefix
prefix = b'\x02' if y % 2 == 0 else b'\x03'

# Compressed public key bytes
compressed_pubkey = prefix + x.to_bytes(32, 'big')

# Step 4: hash160 = ripemd160(sha256(pubkey))
sha256_pubkey = hashlib.sha256(compressed_pubkey).digest()
ripemd160 = hashlib.new('ripemd160')
ripemd160.update(sha256_pubkey)
pubkey_hash = ripemd160.digest()

# Step 5: prepend version byte 0x00
payload = b'\x00' + pubkey_hash

# Step 6: base58check encode
btc_address = base58check_encode(payload)

btc_address
