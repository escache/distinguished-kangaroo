# Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
# Conversation: Generate seed public keys.
# Conversation ID: 0f6283c7-88ce-491c-83da-569146eefaf2
# Created: 2023-03-26T07:08:18.260747+00:00  Concepts: secp256k1 arithmetic
# Export path: scripts/0037--generate-seed-public-keys--0f6283c7-88ce-491c-83da-569146eefaf2/001.py  SHA256: 9de6b263f714c89a69d8d08795d8c57af750f9797594d7576dfff4318bc6b044
import random
import hashlib
import ecdsa

# Step 1: Compute Seed Public Key

# Retrieve a 32-bit secure random number
random.seed(random.SystemRandom().randint(0, 2**32-1))

# Use the pseudo-random generator mt19937 to generate seed private keys
mt = random.Random(random.getrandbits(32))

# Calculate the seed public key
sk = mt.getrandbits(256) % ecdsa.SECP256k1.order
pk = ecdsa.SigningKey.from_secret_exponent(sk, curve=ecdsa.SECP256k1).get_verifying_key().to_string()

# Record the seed public key as SetSeedPub
SetSeedPub = [pk.hex()]

# Generate all possible seed public keys
for i in range(1, 2**32):
    sk = mt.getrandbits(256) % ecdsa.SECP256k1.order
    pk = ecdsa.SigningKey.from_secret_exponent(sk, curve=ecdsa.SECP256k1).get_verifying_key().to_string()
    SetSeedPub.append(pk.hex())
