# Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
# Conversation: Game End Detection Logic
# Conversation ID: 6c2a97be-5ba3-4764-8d49-8e738d0302b8
# Created: 2024-05-25T02:20:22.637186+00:00  Concepts: BIP39/32/44 derivation
# Export path: scripts/1330--game-end-detection-logic--6c2a97be-5ba3-4764-8d49-8e738d0302b8/026.py  SHA256: b207789f40153342ed70ff68d02195d6386c8d0d43b4678e4afa036004a1f77f
import os
import sys
import json
import getpass
from binascii import unhexlify, hexlify
from cryptography.hazmat.primitives.kdf.scrypt import Scrypt
from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
from cryptography.hazmat.primitives import hashes, hmac
from cryptography.hazmat.backends import default_backend

def derive_key(password, salt, n=16384, r=8, p=4, dklen=32):
    kdf = Scrypt(salt=salt, length=dklen, n=n, r=r, p=p, backend=default_backend())
    return kdf.derive(password.encode())

def decrypt_key(encrypted_key, password, salt, iv, mac, n=16384, r=8, p=4, dklen=32):
    # Derive the key
    derived_key = derive_key(password, salt, n, r, p, dklen)
    
    # Verify the MAC
    hmac_key = derived_key[16:]
    h = hmac.HMAC(hmac_key, hashes.SHA256(), backend=default_backend())
    h.update(encrypted_key)
    h.verify(mac)
    
    # Decrypt the ciphertext
    cipher = Cipher(algorithms.AES(derived_key[:16]), modes.CTR(iv), backend=default_backend())
    decryptor = cipher.decryptor()
    return decryptor.update(encrypted_key) + decryptor.finalize()

def get_private_key(filename, password):
    # Load the JSON file
    with open(filename, 'r') as f:
        keystore = json.load(f)
    
    # Extract values from the keystore
    crypto = keystore['crypto']
    ciphertext = unhexlify(crypto['ciphertext'])
    iv = unhexlify(crypto['cipherparams']['iv'])
    salt = unhexlify(crypto['kdfparams']['salt'])
    mac = unhexlify(crypto['mac'])
    
    n = crypto['kdfparams']['n']
    r = crypto['kdfparams']['r']
    p = crypto['kdfparams']['p']
    dklen = crypto['kdfparams']['dklen']
    
    # Decrypt the private key
    private_key = decrypt_key(ciphertext, password, salt, iv, mac, n, r, p, dklen)
    return hexlify(private_key).decode()

if __name__ == "__main__":
    if len(sys.argv) < 3:
        print("Usage: keystorer.py getprivkey <filename> <password>")
        sys.exit(1)
    
    filename = sys.argv[1]
    password = getpass.getpass(prompt="Enter password: ")
    
    try:
        private_key = get_private_key(filename, password)
        print(f"Private Key: {private_key}")
    except Exception as e:
        print(f"Error: {e}")
