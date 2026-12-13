# Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
# Conversation: Word List Clarification
# Conversation ID: 67a23910-dbf4-8004-9756-38a0040759e3
# Created: 2025-02-04T15:58:09.335786+00:00  Concepts: BIP39/32/44 derivation; Bitcoin puzzles; secp256k1 arithmetic
# Export path: scripts/1886--word-list-clarification--67a23910-dbf4-8004-9756-38a0040759e3/019.py  SHA256: 34debbf80860be0aa1c30f9c5540ac0a693f9e6dfbf18d4cf846c5a4efe6e00d
import hashlib
import ecdsa

ALPHABET = '123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz'

def pad_private_key(key_hex: str) -> str:
    return key_hex.zfill(64)

def private_key_to_compressed_public_key(private_key_hex: str) -> bytes:
    private_key_bytes = bytes.fromhex(private_key_hex)
    sk = ecdsa.SigningKey.from_string(private_key_bytes, curve=ecdsa.SECP256k1)
    vk = sk.get_verifying_key()
    public_key_bytes = vk.to_string()
    x = public_key_bytes[:32]
    y = public_key_bytes[32:]
    prefix = b'\x02' if int.from_bytes(y, 'big') % 2 == 0 else b'\x03'
    return prefix + x

def hash160(data: bytes) -> bytes:
    sha256 = hashlib.sha256(data).digest()
    ripemd160 = hashlib.new('ripemd160', sha256).digest()
    return ripemd160

def build_binary_address(pubkey_hash: bytes) -> bytes:
    extended = b'\x00' + pubkey_hash
    checksum = hashlib.sha256(hashlib.sha256(extended).digest()).digest()[:4]
    return extended + checksum

def base58_encode(b: bytes) -> str:
    num = int.from_bytes(b, 'big')
    encode = ''
    while num > 0:
        num, rem = divmod(num, 58)
        encode = ALPHABET[rem] + encode
    n_pad = 0
    for byte in b:
        if byte == 0:
            n_pad += 1
        else:
            break
    return '1' * n_pad + encode

def privkey_to_address(private_key_hex: str) -> str:
    padded_key = pad_private_key(private_key_hex)
    pubkey = private_key_to_compressed_public_key(padded_key)
    pubkey_hash = hash160(pubkey)
    binary_address = build_binary_address(pubkey_hash)
    return base58_encode(binary_address)

if __name__ == '__main__':
    short_key = "5065dae9e56bc6bdd"
    print("Short key:", short_key)
    padded_key = pad_private_key(short_key)
    print("Padded key:", padded_key)
    address = privkey_to_address(short_key)
    print("Derived Bitcoin Address:", address)
