# Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
# Conversation: Generate seed public keys.
# Conversation ID: 0f6283c7-88ce-491c-83da-569146eefaf2
# Created: 2023-03-26T07:08:18.260747+00:00  Concepts: secp256k1 arithmetic
# Export path: scripts/0037--generate-seed-public-keys--0f6283c7-88ce-491c-83da-569146eefaf2/007.py  SHA256: a15ccc3f3eb0c54ac384ef0d745e4b7b9a4193cb3d219f47834464bd6df71eba
import hashlib
import numpy as np
from ecdsa import SigningKey, VerifyingKey, SECP256k1

# Define the function f(x) = mt19937(x) * G
def f(rng, x):
    private_key = SigningKey.from_secret_exponent(rng.integers(0, 2**64, dtype=np.uint64), curve=SECP256k1)
    public_key = private_key.get_verifying_key()
    return public_key.pubkey.point * rng.integers(0, 2**64) + public_key.pubkey.point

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
