# Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
# Conversation: Bit Position 70 Analysis
# Conversation ID: 683aacec-e4c4-8004-84d1-cba3c65ac6cd
# Created: 2025-05-31T07:17:01.241727+00:00  Concepts: Bitcoin puzzles; secp256k1 arithmetic
# Export path: scripts/2035--bit-position-70-analysis--683aacec-e4c4-8004-84d1-cba3c65ac6cd/018.py  SHA256: 684ccb4200d565429f6e5eb6f1bab969cf0aa0c26e496e64d1661c32f698d8f7
import hashlib
import base58
from ecdsa import SigningKey, SECP256k1

def base58check_encode(payload: bytes) -> str:
    checksum = hashlib.sha256(hashlib.sha256(payload).digest()).digest()[:4]
    return base58.b58encode(payload + checksum).decode()

# Private key hex padded to 32 bytes
privkey_hex = "349b84b6431a6c4ef1".rjust(64, '0')
privkey_bytes = bytes.fromhex(privkey_hex)

# Step B: WIF with compression flag
wif_payload = b'\x80' + privkey_bytes + b'\x01'  # 0x80 + privkey + 0x01 (compressed)
wif = base58check_encode(wif_payload)
print("WIF (compressed):", wif)

# Step C: Generate Bitcoin address from private key (compressed)
sk = SigningKey.from_string(privkey_bytes, curve=SECP256k1)
vk = sk.get_verifying_key()
x = vk.pubkey.point.x()
y = vk.pubkey.point.y()
prefix = b'\x02' if y % 2 == 0 else b'\x03'
compressed_pubkey = prefix + x.to_bytes(32, 'big')
sha256_pubkey = hashlib.sha256(compressed_pubkey).digest()
ripemd160 = hashlib.new('ripemd160', sha256_pubkey).digest()
payload = b'\x00' + ripemd160
btc_address = base58check_encode(payload)
print("Bitcoin Address (compressed):", btc_address)
