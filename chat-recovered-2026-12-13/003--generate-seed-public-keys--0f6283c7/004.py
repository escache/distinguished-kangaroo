# Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
# Conversation: Generate seed public keys.
# Conversation ID: 0f6283c7-88ce-491c-83da-569146eefaf2
# Created: 2023-03-26T07:08:18.260747+00:00  Concepts: secp256k1 arithmetic
# Export path: scripts/0037--generate-seed-public-keys--0f6283c7-88ce-491c-83da-569146eefaf2/010.py  SHA256: 659f9b19cfc229f8fb4f7660a81590c2677b53605a194c293ee5970a992b955b
import hashlib
import numpy as np
from ecdsa import SigningKey, VerifyingKey, SECP256k1

# Define the function f(x) = mt19937(x) * G
def f(rng, x):
    private_key_int = rng.integers(1, SECP256k1.order)
    private_key = SigningKey.from_secret_exponent(private_key_int, curve=SECP256k1)
    public_key = private_key.get_verifying_key()
    return public_key.pubkey.point * private_key_int + public_key.pubkey.point

def compute_seed_public_key():
    # Generate a 32-bit secure random number as the seed
    seed = np.frombuffer(hashlib.sha256(np.random.bytes(32)).digest(), dtype=np.uint32)[0]
    # Use mt19937 to generate seed public keys
    rng = np.random.default_rng(seed)
    num_keys = 2**32
    seed_public_keys = [f(rng, i) for i in range(num_keys)]
    return seed_public_keys

# Example usage
seed_public_keys = compute_seed_public_key()
print(seed_public_keys[0].to_string().hex())
