# Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
# Conversation: Convert WIF to Addresses
# Conversation ID: d31c75dc-150c-4efd-996b-8f3d071d29cb
# Created: 2023-10-14T10:43:58.180523+00:00  Concepts: secp256k1 arithmetic
# Export path: scripts/0538--convert-wif-to-addresses--d31c75dc-150c-4efd-996b-8f3d071d29cb/011.py  SHA256: 51432887b7607ee6075bc837cc5682408fc08fb55e5114318fc9592cd1aaabee
import ecdsa
import base58
from Cryptodome.Hash import RIPEMD
import hashlib

def wif_to_address(wif):
    try:
        # Decode the WIF key
        private_key = base58.b58decode(wif)
        
        # Extract the actual private key value (removing version and checksum)
        private_key = private_key[1:33]
        
        # Create a public key from the private key
        signing_key = ecdsa.SigningKey.from_string(private_key, curve=ecdsa.SECP256k1)
        verifying_key = signing_key.get_verifying_key()
        public_key = bytes.fromhex("04") + verifying_key.to_string()
        
        # Create the address by hashing the public key
        sha256 = hashlib.sha256(public_key)
        
        ripemd = RIPEMD.new()
        ripemd.update(sha256.digest())
        public_key_hash = ripemd.digest()
        
        # Add network version byte (0x00 for Mainnet)
        network_version_byte = b'\x00'  # 0x00 for Mainnet
        payload = network_version_byte + public_key_hash
        
        # Calculate the checksum
        first_sha256 = hashlib.sha256(payload)
        second_sha256 = hashlib.sha256(first_sha256.digest())
        checksum = second_sha256.digest()[:4]  # Convert to bytes
        
        # Concatenate the payload and checksum
        binary_address = payload + checksum
        
        # Base58 encode the binary address
        address = base58.b58encode(binary_address)
        return address.decode('utf-8')
    except Exception as e:
        return f"Error: {str(e)}"

def main(input_file, output_file):
    with open(input_file, 'r') as input_f:
        private_keys = input_f.read().splitlines()

    public_addresses = []

    for private_key in private_keys:
        public_address = wif_to_address(private_key)
        public_addresses.append(public_address)

    with open(output_file, 'w') as output_f:
        for public_address in public_addresses:
            output_f.write(f"{public_address}\n")

if __name__ == '__main__':
    input_file = 'wif_private_keys.txt'  # Replace with the path to your input file
    output_file = 'public_addresses.txt'  # Replace with the path for the output file

    main(input_file, output_file)
