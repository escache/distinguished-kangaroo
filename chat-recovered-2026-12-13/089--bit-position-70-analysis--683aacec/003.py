# Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
# Conversation: Bit Position 70 Analysis
# Conversation ID: 683aacec-e4c4-8004-84d1-cba3c65ac6cd
# Created: 2025-05-31T07:17:01.241727+00:00  Concepts: Bitcoin puzzles; secp256k1 arithmetic
# Export path: scripts/2035--bit-position-70-analysis--683aacec-e4c4-8004-84d1-cba3c65ac6cd/017.py  SHA256: f47a62f081c37ce4fb8fe8cf70c5fc37318f7ddfbb0e651a9092481caa82c29b
import hashlib
from ecdsa import SigningKey, SECP256k1
import base58

def base58check_encode(payload: bytes) -> str:
    checksum = hashlib.sha256(hashlib.sha256(payload).digest()).digest()[:4]
    return base58.b58encode(payload + checksum).decode()

# Step 1 & 2: pad the hex string
privkey_hex = "349b84b6431a6c4ef1"
privkey_hex_padded = privkey_hex.rjust(64, '0')  # left-pad to 64 chars

privkey_bytes = bytes.fromhex(privkey_hex_padded)

# Step 3: create SigningKey and pubkey
sk = SigningKey.from_string(privkey_bytes, curve=SECP256k1)
vk = sk.get_verifying_key()
x = vk.pubkey.point.x()
y = vk.pubkey.point.y()

# Step 4: compressed pubkey
prefix = b'\x02' if y % 2 == 0 else b'\x03'
compressed_pubkey = prefix + x.to_bytes(32, 'big')

# Step 5: HASH160
sha256_pubkey = hashlib.sha256(compressed_pubkey).digest()
ripemd160 = hashlib.new('ripemd160', sha256_pubkey).digest()

# Step 6: prepend version byte 0x00 (mainnet)
payload = b'\x00' + ripemd160

# Step 7: Base58Check encode
btc_address = base58check_encode(payload)

print(f"Index 70 Bitcoin Address: {btc_address}")
