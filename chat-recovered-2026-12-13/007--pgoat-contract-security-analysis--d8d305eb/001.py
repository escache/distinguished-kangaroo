# Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
# Conversation: PGOAT Contract Security Analysis
# Conversation ID: d8d305eb-4058-4972-9c0f-993fa033700e
# Created: 2023-05-06T10:59:21.850830+00:00  Concepts: secp256k1 arithmetic
# Export path: scripts/0125--pgoat-contract-security-analysis--d8d305eb-4058-4972-9c0f-993fa033700e/013.py  SHA256: c821ab1502a7507f793c2d71307d229e9d0358828e94a68913ceca1903d9117f
import random
import secrets
from ecdsa import SigningKey, VerifyingKey, SECP256k1

# Retrieve a secure random number as the seed
secure_seed = secrets.randbits(256)

# Seed the MT19937 PRNG with the secure random number
random.seed(secure_seed)

# Generate a random private key using the MT19937 PRNG
private_key_seed = random.getrandbits(256)

# Create a signing key (private key) using the ECDSA library
private_key = SigningKey.from_secret_exponent(private_key_seed, curve=SECP256k1)

# Calculate the corresponding public key (verifying key)
public_key = private_key.get_verifying_key()

print(f"Private key: {private_key.to_string().hex()}")
print(f"Public key: {public_key.to_string().hex()}")
