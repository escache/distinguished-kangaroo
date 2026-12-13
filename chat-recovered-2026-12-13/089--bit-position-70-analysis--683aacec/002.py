# Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
# Conversation: Bit Position 70 Analysis
# Conversation ID: 683aacec-e4c4-8004-84d1-cba3c65ac6cd
# Created: 2025-05-31T07:17:01.241727+00:00  Concepts: Bitcoin puzzles; secp256k1 arithmetic
# Export path: scripts/2035--bit-position-70-analysis--683aacec-e4c4-8004-84d1-cba3c65ac6cd/016.py  SHA256: 09d2d4eb86bc60ba7f467b8a4859ec30104e89287780007ba9d2d42e852ffb38
import hashlib
from ecdsa import SigningKey, SECP256k1
import base58

def base58check_encode(payload: bytes) -> str:
    checksum = hashlib.sha256(hashlib.sha256(payload).digest()).digest()[:4]
    return base58.b58encode(payload + checksum).decode()

privkey_hex = "00000000000000000000000000000000000000000000349b84b6431a6c4ef1"
privkey_bytes = bytes.fromhex(privkey_hex)

sk = SigningKey.from_string(privkey_bytes, curve=SECP256k1)
vk = sk.get_verifying_key()
x = vk.pubkey.point.x()
y = vk.pubkey.point.y()
prefix = b'\x02' if y % 2 == 0 else b'\x03'
compressed_pubkey = prefix + x.to_bytes(32, 'big')

sha256_pubkey = hashlib.sha256(compressed_pubkey).digest()
ripemd160 = hashlib.new('ripemd160')
ripemd160.update(sha256_pubkey)
pubkey_hash = ripemd160.digest()

payload = b'\x00' + pubkey_hash
btc_address = base58check_encode(payload)
print(btc_address)
