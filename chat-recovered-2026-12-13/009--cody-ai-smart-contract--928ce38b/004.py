# Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
# Conversation: CODY AI Smart Contract
# Conversation ID: 928ce38b-d506-4393-ae77-405612bc1967
# Created: 2023-05-07T05:26:37.511314+00:00  Concepts: BIP39/32/44 derivation; secp256k1 arithmetic
# Export path: scripts/0131--cody-ai-smart-contract--928ce38b-d506-4393-ae77-405612bc1967/006.py  SHA256: 728b2829fe9616d0ad9b9dd67ad9645fef87fa79b261c735367875adc93c7bc0
import random
import secrets
from ecdsa import SigningKey, VerifyingKey, SECP256k1
import binascii

# Set the number of key pairs you want to generate
num_key_pairs = 10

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

        # Derive the Ethereum address from the public key
        address = '0x' + binascii.hexlify(public_key.to_string()).decode('utf-8')[24:]

        if address.startswith('0000000'):
            # Write the private key to the private keys file with line numbers
            private_file.write(f"{i}: {private_key.to_string().hex()}\n")

            # Write the address to the addresses file with line numbers
            address_file.write(f"{i}: {address}\n")
