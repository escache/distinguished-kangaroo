# Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
# Conversation: CODY AI Smart Contract
# Conversation ID: 928ce38b-d506-4393-ae77-405612bc1967
# Created: 2023-05-07T05:26:37.511314+00:00  Concepts: BIP39/32/44 derivation; secp256k1 arithmetic
# Export path: scripts/0131--cody-ai-smart-contract--928ce38b-d506-4393-ae77-405612bc1967/008.py  SHA256: 539975340ad00bdb94714bf846ebfe699da3dce6f6f008a668ea3c1ba99d1e73
import random
import secrets
from ecdsa import SigningKey, VerifyingKey, SECP256k1

# Set the number of key pairs you want to generate
num_key_pairs = 10000000

with open("private_keys.txt", "w") as private_file, open("addresses.txt", "w") as address_file:
    # Create a new MT19937 PRNG instance
    prng = random.Random()

    for i in range(1, num_key_pairs + 1):
        # Retrieve a secure random number as the seed
        secure_seed = secrets.randbits(256)

        # Seed the MT19937 PRNG with the secure random number
        prng.seed(secure_seed)

        # Generate a random private key using the MT19937 PRNG
        private_key_seed = prng.getrandbits(256)

        # Create a signing key (private key) using the ECDSA library
        private_key = SigningKey.from_secret_exponent(private_key_seed, curve=SECP256k1)

        # Calculate the corresponding public key (verifying key)
        public_key = private_key.get_verifying_key()

        # Calculate the Ethereum address from the public key
        address = "0x" + public_key.to_string()[12:].hex()

        # Write the private key and address to their respective files with line numbers
        private_file.write(f"{i}: {private_key.to_string().hex()}\n")
        address_file.write(f"{i}: {address}\n")
