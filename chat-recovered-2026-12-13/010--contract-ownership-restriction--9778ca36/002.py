# Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
# Conversation: Contract Ownership Restriction.
# Conversation ID: 9778ca36-8adb-48e8-89a0-2bdbb31c2d29
# Created: 2023-05-12T16:54:00.962793+00:00  Concepts: secp256k1 arithmetic
# Export path: scripts/0145--contract-ownership-restriction--9778ca36-8adb-48e8-89a0-2bdbb31c2d29/008.py  SHA256: ae91cc67d905215c9b9f18e02d55890b9fcfd6d2462632d420f3903b54e203aa
from ecdsa import SigningKey, SECP256k1
import random
import sha3

def entropy(length):
    # Return `length` random bytes
    return random.getrandbits(length * 8).to_bytes(length, 'big')

while True:
    # Generate a new private key
    # Remember, this is NOT cryptographically secure!
    private_key = SigningKey.generate(curve=SECP256k1, entropy=entropy)

    # Get the corresponding public key
    public_key = private_key.get_verifying_key()

    # Perform Keccak-256 hashing and then take the last 20 bytes
    keccak = sha3.keccak_256()
    keccak.update(public_key.to_string())
    public_address = keccak.hexdigest()[24:]

    print(f"Private key: {private_key.to_string().hex()}")
    print(f"Public address: 0x{public_address}\n")
