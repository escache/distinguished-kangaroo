# Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
# Conversation: CODY AI Smart Contract
# Conversation ID: 928ce38b-d506-4393-ae77-405612bc1967
# Created: 2023-05-07T05:26:37.511314+00:00  Concepts: BIP39/32/44 derivation; secp256k1 arithmetic
# Export path: scripts/0131--cody-ai-smart-contract--928ce38b-d506-4393-ae77-405612bc1967/005.py  SHA256: 4b13a61717c812284b95097829bcdb38a8023ec11fa52d1318090816d0fdd9b9
import random
import secrets
from ecdsa import SigningKey, VerifyingKey, SECP256k1
import hashlib

# Set the number of key pairs you want to generate
num_key_pairs = 10000000

with open("private_keys.txt", "w") as private_file, open("addresses.txt", "w") as address_file:
    for i in range(1, num_key_pairs + 1):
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

        # Calculate the address from the public key
        public_key_bytes = public_key.to_string()
        public_key_hash = hashlib.sha3_256(public_key_bytes).hexdigest()
        address = public_key_hash[-40:]

        # Write the private key and address to their respective files with line numbers
        private_file.write(f"{i}: {private_key.to_string().hex()}\n")
        if address.startswith("0000000"):
            address_file.write(f"{i}: {address}\n")
