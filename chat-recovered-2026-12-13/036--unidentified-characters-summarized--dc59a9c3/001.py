# Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
# Conversation: Unidentified Characters Summarized
# Conversation ID: dc59a9c3-eec6-471d-a134-0255e2d5d720
# Created: 2024-04-21T00:49:53.207307+00:00  Concepts: BIP39/32/44 derivation; secp256k1 arithmetic
# Export path: scripts/1226--unidentified-characters-summarized--dc59a9c3-eec6-471d-a134-0255e2d5d720/002.py  SHA256: a57c8e39a10894658619c6d43b50c730ae8f86ad92a0f905479f9c11a4ae1a89
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import padding
from cryptography.hazmat.primitives import serialization

def verify_signature(public_key_path, signature_path, data):
    with open(public_key_path, "rb") as key_file:
        public_key = serialization.load_pem_public_key(
            key_file.read(),
        )

    with open(signature_path, "rb") as sig_file:
        signature = sig_file.read()

    try:
        public_key.verify(
            signature,
            data.encode(),
            padding.PSS(
                mgf=padding.MGF1(hashes.SHA256()),
                salt_length=padding.PSS.MAX_LENGTH,
            ),
            hashes.SHA256(),
        )
        return True
    except Exception as e:
        print(f"Verification failed: {e}")
        return False

# Example usage
public_key_path = "public_key.pem"
signature_path = "signature.sig"
data = "Data to be verified"
if verify_signature(public_key_path, signature_path, data):
    print("Signature verified successfully.")
else:
    print("Signature verification failed.")
