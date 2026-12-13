# Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
# Conversation: Word List Clarification
# Conversation ID: 67a23910-dbf4-8004-9756-38a0040759e3
# Created: 2025-02-04T15:58:09.335786+00:00  Concepts: BIP39/32/44 derivation; Bitcoin puzzles; secp256k1 arithmetic
# Export path: scripts/1886--word-list-clarification--67a23910-dbf4-8004-9756-38a0040759e3/010.py  SHA256: 5a2291f7a6de5d8c121045f1e5a1ff17e01a97583f804758487b30bd5b628052
import hashlib

# Base58 alphabet used in Bitcoin
ALPHABET = '123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz'

def pad_private_key(key_hex: str) -> str:
    """Pad the private key with leading zeros to 64 hex digits (32 bytes)."""
    return key_hex.zfill(64)

def base58_encode(b: bytes) -> str:
    """Encode bytes using Base58Check encoding."""
    num = int.from_bytes(b, 'big')
    encode = ''
    while num > 0:
        num, rem = divmod(num, 58)
        encode = ALPHABET[rem] + encode
    # Add '1' for each leading zero byte in b
    n_pad = 0
    for byte in b:
        if byte == 0:
            n_pad += 1
        else:
            break
    return '1' * n_pad + encode

def privkey_to_wif(private_key_hex: str, compressed: bool = True) -> str:
    """
    Convert a hex private key into WIF.
    For a compressed public key, append 0x01.
    """
    # Pad the key to 64 hex characters
    padded_key = pad_private_key(private_key_hex)
    key_bytes = bytes.fromhex(padded_key)
    
    # Prepend version byte 0x80
    wif_payload = b'\x80' + key_bytes
    
    # Append 0x01 if we want the WIF for a compressed key
    if compressed:
        wif_payload += b'\x01'
    
    # Compute the checksum (first 4 bytes of double SHA256)
    checksum = hashlib.sha256(hashlib.sha256(wif_payload).digest()).digest()[:4]
    
    # Final payload is payload + checksum
    full_payload = wif_payload + checksum
    
    # Base58 encode
    return base58_encode(full_payload)

if __name__ == '__main__':
    # Your original short private key
    private_key_hex = "5065dae9e56bc6bdd"
    padded_key = pad_private_key(private_key_hex)
    print("Padded Private Key:", padded_key)
    
    # Convert to WIF (for a compressed public key)
    wif = privkey_to_wif(private_key_hex, compressed=True)
    print("WIF:", wif)
