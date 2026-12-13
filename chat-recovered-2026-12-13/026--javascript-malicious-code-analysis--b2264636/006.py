# Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
# Conversation: JavaScript Malicious Code Analysis
# Conversation ID: b2264636-05f4-414b-82b4-757a9cb272f8
# Created: 2024-01-02T19:02:49.703554+00:00  Concepts: secp256k1 arithmetic
# Export path: scripts/0899--javascript-malicious-code-analysis--b2264636-05f4-414b-82b4-757a9cb272f8/009.py  SHA256: 436a9be3d30cf07b181b7c99d415495c5e5bd95ec11a4b09b438543cd53b5c9f
from eth_keys import keys
from eth_utils import decode_hex
import argparse

def private_key_to_address(private_key_hex):
    private_key_bytes = decode_hex(private_key_hex)
    private_key = keys.PrivateKey(private_key_bytes)
    public_key = private_key.public_key
    eth_address = public_key.to_checksum_address()
    return eth_address

def main():
    input_file = 'text.txt'  # Name of the file containing the private keys

    with open(input_file, 'r') as file:
        for line in file:
            private_key_hex = line.strip()
            if len(private_key_hex) == 64:  # Validate the length of the private key
                try:
                    address = private_key_to_address(private_key_hex)
                    print(f"key: {private_key_hex} addr: {address}")
                except Exception as e:
                    print(f"Error processing key {private_key_hex}: {e}")

if __name__ == "__main__":
    main()
