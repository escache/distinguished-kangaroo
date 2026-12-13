# Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
# Conversation: Sophisticated Encryption Design
# Conversation ID: 6779406e-542c-8004-9498-aa79970410a2
# Created: 2025-01-04T14:06:38.668774+00:00  Concepts: Kangaroo/BSGS/Pollard; secp256k1 arithmetic
# Export path: scripts/1823--sophisticated-encryption-design--6779406e-542c-8004-9498-aa79970410a2/003.py  SHA256: d03b054b2c80b1d5c45426b06c9e4dd914f2ceab8d539ae18ad97e8dd4c00499
from cryptography.hazmat.primitives.asymmetric import ec, rsa
from cryptography.hazmat.primitives.asymmetric.utils import Prehashed
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.backends import default_backend
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC
import hashlib
import os

# Hash chain challenge
def hash_chain(input_data, iterations=1000):
    """ Generate a hash chain from input data """
    hash_value = input_data
    for _ in range(iterations):
        hash_value = hashlib.sha256(hash_value).digest()
    return hash_value

# Elliptic Curve Cryptography challenge
def generate_ecc_key_pair():
    """ Generate an ECC key pair (SECP256R1) """
    private_key = ec.generate_private_key(ec.SECP256R1(), default_backend())
    public_key = private_key.public_key()
    return private_key, public_key

def ecc_sign(private_key, data):
    """ Sign data using the private ECC key """
    signature = private_key.sign(data, ec.ECDSA(hashes.SHA256()))
    return signature

def ecc_verify(public_key, signature, data):
    """ Verify an ECC signature """
    try:
        public_key.verify(signature, data, ec.ECDSA(hashes.SHA256()))
        return True
    except Exception as e:
        return False

# RSA prime factorization challenge
def generate_rsa_key_pair():
    """ Generate an RSA key pair """
    private_key = rsa.generate_private_key(
        public_exponent=65537,
        key_size=2048,
        backend=default_backend()
    )
    public_key = private_key.public_key()
    return private_key, public_key

def rsa_encrypt(public_key, data):
    """ Encrypt data with RSA public key """
    ciphertext = public_key.encrypt(
        data,
        rsa.padding.OAEP(
            mgf=rsa.padding.MGF1(algorithm=hashes.SHA256()),
            algorithm=hashes.SHA256(),
            label=None
        )
    )
    return ciphertext

def rsa_decrypt(private_key, ciphertext):
    """ Decrypt RSA ciphertext with private key """
    plaintext = private_key.decrypt(
        ciphertext,
        rsa.padding.OAEP(
            mgf=rsa.padding.MGF1(algorithm=hashes.SHA256()),
            algorithm=hashes.SHA256(),
            label=None
        )
    )
    return plaintext

# Puzzle part: generate a cryptographic challenge using a combination of ECC and hash chain
def puzzle_challenge(data):
    # Generate ECC key pair
    ecc_private_key, ecc_public_key = generate_ecc_key_pair()

    # Generate a hash chain from the input data
    hash_result = hash_chain(data)

    # Sign the final hash with ECC
    signature = ecc_sign(ecc_private_key, hash_result)

    # Return the public key (used for verifying the signature) and the signature
    return ecc_public_key, signature, hash_result

# Puzzle part: decrypt RSA-encrypted data with private key
def puzzle_rsa_decrypt(ciphertext):
    # Generate RSA key pair
    rsa_private_key, rsa_public_key = generate_rsa_key_pair()

    # Encrypt the input ciphertext
    plaintext = rsa_decrypt(rsa_private_key, ciphertext)

    return plaintext

# Test the puzzle
if __name__ == "__main__":
    # Sample data to start the puzzle challenge
    puzzle_input = b"cryptographic_puzzle_challenge"

    # Step 1: ECC + Hash Chain Challenge
    ecc_public_key, ecc_signature, final_hash = puzzle_challenge(puzzle_input)
    print("Puzzle Hash Chain Final Hash:", final_hash.hex())

    # Step 2: Verify the ECC signature
    is_valid_signature = ecc_verify(ecc_public_key, ecc_signature, final_hash)
    print("Is ECC Signature Valid?", is_valid_signature)

    # Step 3: RSA Decryption
    rsa_private_key, rsa_public_key = generate_rsa_key_pair()
    encrypted_message = rsa_encrypt(rsa_public_key, b"secret_message")
    print("Encrypted message (RSA):", encrypted_message.hex())

    decrypted_message = rsa_decrypt(rsa_private_key, encrypted_message)
    print("Decrypted RSA message:", decrypted_message.decode())
