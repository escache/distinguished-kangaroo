# Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
# Conversation: Sophisticated Encryption Design
# Conversation ID: 6779406e-542c-8004-9498-aa79970410a2
# Created: 2025-01-04T14:06:38.668774+00:00  Concepts: Kangaroo/BSGS/Pollard; secp256k1 arithmetic
# Export path: scripts/1823--sophisticated-encryption-design--6779406e-542c-8004-9498-aa79970410a2/001.py  SHA256: 51437e06f193a8fed88be7876c0c70e579724bcf61a267c7825125eebac8e17d
from cryptography.hazmat.primitives.asymmetric import rsa, padding
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC
from cryptography.hazmat.backends import default_backend
from Crypto.Cipher import AES
from Crypto.Random import get_random_bytes
from Crypto.Protocol.KDF import scrypt
from Crypto.Hash import HMAC, SHA256
import base64

# Key generation and serialization
def generate_rsa_keys():
    private_key = rsa.generate_private_key(
        public_exponent=65537, key_size=2048, backend=default_backend()
    )
    public_key = private_key.public_key()
    
    # Serialize private key
    private_pem = private_key.private_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PrivateFormat.PKCS8,
        encryption_algorithm=serialization.NoEncryption()
    )
    
    # Serialize public key
    public_pem = public_key.public_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PublicFormat.SubjectPublicKeyInfo
    )
    
    return private_key, public_key, private_pem, public_pem

def encrypt_data_with_aes(data, aes_key):
    # Symmetric encryption with AES-256 GCM mode
    cipher = AES.new(aes_key, AES.MODE_GCM)
    ciphertext, auth_tag = cipher.encrypt_and_digest(data)
    return base64.b64encode(cipher.nonce + ciphertext + auth_tag).decode('utf-8')

def decrypt_data_with_aes(enc_data, aes_key):
    enc_data = base64.b64decode(enc_data.encode('utf-8'))
    nonce, ciphertext, auth_tag = enc_data[:16], enc_data[16:-16], enc_data[-16:]
    cipher = AES.new(aes_key, AES.MODE_GCM, nonce=nonce)
    return cipher.decrypt_and_verify(ciphertext, auth_tag)

def encrypt_key_with_rsa(aes_key, public_key):
    # Asymmetric encryption of AES key using RSA
    encrypted_key = public_key.encrypt(
        aes_key,
        padding.OAEP(
            mgf=padding.MGF1(algorithm=hashes.SHA256()),
            algorithm=hashes.SHA256(),
            label=None
        )
    )
    return base64.b64encode(encrypted_key).decode('utf-8')

def decrypt_key_with_rsa(enc_key, private_key):
    # Asymmetric decryption of AES key
    encrypted_key = base64.b64decode(enc_key.encode('utf-8'))
    aes_key = private_key.decrypt(
        encrypted_key,
        padding.OAEP(
            mgf=padding.MGF1(algorithm=hashes.SHA256()),
            algorithm=hashes.SHA256(),
            label=None
        )
    )
    return aes_key

def create_hmac(data, key):
    h = HMAC.new(key, digestmod=SHA256)
    h.update(data)
    return h.hexdigest()

def verify_hmac(data, key, hmac_to_verify):
    h = HMAC.new(key, digestmod=SHA256)
    h.update(data)
    try:
        h.hexverify(hmac_to_verify)
        return True
    except ValueError:
        return False

# Main encryption function (Hybrid Encryption)
def hybrid_encrypt(data, rsa_public_key):
    # 1. Generate AES-256 key
    aes_key = get_random_bytes(32)
    
    # 2. Encrypt data using AES-256
    encrypted_data = encrypt_data_with_aes(data.encode('utf-8'), aes_key)
    
    # 3. Encrypt AES key with RSA public key
    encrypted_aes_key = encrypt_key_with_rsa(aes_key, rsa_public_key)
    
    # 4. Generate HMAC of the ciphertext using AES key for integrity
    hmac = create_hmac(encrypted_data.encode('utf-8'), aes_key)
    
    return encrypted_data, encrypted_aes_key, hmac

# Main decryption function
def hybrid_decrypt(enc_data, enc_aes_key, hmac, rsa_private_key):
    # 1. Decrypt AES key using RSA private key
    aes_key = decrypt_key_with_rsa(enc_aes_key, rsa_private_key)
    
    # 2. Verify HMAC of the encrypted data
    if not verify_hmac(enc_data.encode('utf-8'), aes_key, hmac):
        raise ValueError("HMAC verification failed. Data integrity compromised.")
    
    # 3. Decrypt the data using AES-256
    decrypted_data = decrypt_data_with_aes(enc_data, aes_key)
    
    return decrypted_data.decode('utf-8')

# Example Usage
if __name__ == "__main__":
    # Step 1: Generate RSA keys
    private_key, public_key, private_pem, public_pem = generate_rsa_keys()
    
    print("Generated RSA Keys:")
    print("Public Key (PEM):\n", public_pem.decode('utf-8'))
    print("Private Key (PEM):\n", private_pem.decode('utf-8'))

    # Step 2: Encrypt the data
    data = "This is a highly confidential message."
    encrypted_data, encrypted_aes_key, hmac = hybrid_encrypt(data, public_key)
    
    print("\nEncrypted Data:", encrypted_data)
    print("Encrypted AES Key:", encrypted_aes_key)
    print("Generated HMAC:", hmac)
    
    # Step 3: Decrypt the data
    decrypted_data = hybrid_decrypt(encrypted_data, encrypted_aes_key, hmac, private_key)
    print("\nDecrypted Data:", decrypted_data)
