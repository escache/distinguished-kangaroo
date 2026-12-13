# Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
# Conversation: Generate seed public keys.
# Conversation ID: 0f6283c7-88ce-491c-83da-569146eefaf2
# Created: 2023-03-26T07:08:18.260747+00:00  Concepts: secp256k1 arithmetic
# Export path: scripts/0037--generate-seed-public-keys--0f6283c7-88ce-491c-83da-569146eefaf2/005.py  SHA256: 2fd6ebc0897a01eb3f1c0d0f062c272fc3891eef65c2a26885793d718bf2547e
import random
import hashlib
import numpy as np
from ecdsa import SigningKey, SECP256k1

def compute_seed_public_key():
    # Step 1: Compute Seed Public Key
    # Generate a 32-bit secure random number as the seed
    seed = random.SystemRandom().getrandbits(32)
    # Use mt19937 to generate seed private keys
    rng = np.random.default_rng(seed)
    private_key = SigningKey.from_secret_exponent(rng.integers(0, 2**256), curve=SECP256k1)
    # Calculate the seed public key
    public_key = private_key.get_verifying_key()
    # Return the seed public key
    return public_key.to_string()

# Example usage
seed_public_key = compute_seed_public_key()
print(seed_public_key.hex())
