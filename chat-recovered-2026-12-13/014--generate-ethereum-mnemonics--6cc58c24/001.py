# Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
# Conversation: Generate Ethereum Mnemonics
# Conversation ID: 6cc58c24-8ba6-4662-8b09-ba7179ad9c04
# Created: 2023-08-09T23:25:45.827393+00:00  Concepts: BIP39/32/44 derivation; secp256k1 arithmetic
# Export path: scripts/0343--generate-ethereum-mnemonics--6cc58c24-8ba6-4662-8b09-ba7179ad9c04/001.py  SHA256: 7dcda7290b38d8249c687f1123e455beb0c7538798b85affe1f7d1d24d240241
import random
import secrets
from ecdsa import SigningKey, VerifyingKey, SECP256k1
import sha3
from eth_account import Account

# Set the number of key pairs you want to generate
num_key_pairs = 10000000

with open("mnemonics.txt", "w") as mnemonics_file:
    for i in range(1, num_key_pairs + 1):
        # Retrieve a secure random number as the seed
        secure_seed = secrets.randbits(256)

        # Seed the MT19937 PRNG with the secure random number
        random.seed(secure_seed)

        # Generate a random private key using the MT19937 PRNG
        private_key_seed = random.getrandbits(256)

        # Create a signing key (private key) using the ECDSA library
        private_key = SigningKey.from_secret_exponent(private_key_seed, curve=SECP256k1)

        # Generate an Ethereum account using the private key
        acct = Account.privateKeyToAccount(private_key.to_string())

        # Get the mnemonic phrase for the account
        mnemonic = acct.mnemonic

        # Write the mnemonic to the file with line numbers
        mnemonics_file.write(f"{i}: {mnemonic}\n")
