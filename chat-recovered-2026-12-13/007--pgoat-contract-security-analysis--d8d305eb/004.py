# Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
# Conversation: PGOAT Contract Security Analysis
# Conversation ID: d8d305eb-4058-4972-9c0f-993fa033700e
# Created: 2023-05-06T10:59:21.850830+00:00  Concepts: secp256k1 arithmetic
# Export path: scripts/0125--pgoat-contract-security-analysis--d8d305eb-4058-4972-9c0f-993fa033700e/017.py  SHA256: 35d48d536faeb4f23fe5792c01fe9b68a9bc2aa68d196ffaef73917c1216ef77
import os
import random
from Crypto.PublicKey import ECC
from Crypto.Random import get_random_bytes
import hashlib

# Set up the random number generator
random.seed(os.urandom(32))

private_key_file = open("private_keys.txt", "w")
public_key_file = open("public_keys.txt", "w")

# Generate the keys and write them to their respective files
for _ in range(10):
    # Generate a random private key using the random number generator
    rand_priv_key = random.randint(1, 2**256)
    private_key = ECC.construct(curve='secp256k1', d=rand_priv_key)
    public_key = private_key.public_key()
    
    # Write the private key and public key to their respective files
    private_key_file.write(str(private_key.d) + "\n")
    public_key_file.write(str(public_key.pointQ.x) + ", " + str(public_key.pointQ.y) + "\n")

private_key_file.close()
public_key_file.close()
