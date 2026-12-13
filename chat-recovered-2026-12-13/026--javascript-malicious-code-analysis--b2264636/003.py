# Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
# Conversation: JavaScript Malicious Code Analysis
# Conversation ID: b2264636-05f4-414b-82b4-757a9cb272f8
# Created: 2024-01-02T19:02:49.703554+00:00  Concepts: secp256k1 arithmetic
# Export path: scripts/0899--javascript-malicious-code-analysis--b2264636-05f4-414b-82b4-757a9cb272f8/004.py  SHA256: a592850cb79deace1e85c080d4af3bf21b2b6c39b4a40887d6cbb9d4c0d60c26
from eth_keys import keys
from eth_utils import decode_hex
import argparse

def private_key_to_address(private_key_hex):
    private_key_bytes = decode_hex(private_key_hex)
    private_key = keys.PrivateKey(private_key_bytes)
    return private_key.public_key.to_checksum_address()

def main():
    parser = argparse.ArgumentParser(description='Convert Ethereum private keys to addresses.')
    parser.add_argument('file_path', type=str, help='Path to the file containing the private keys')
    parser.add_argument('output_file', type=str, help='Path to the output file to save Ethereum addresses')
    
    args = parser.parse_args()

    with open(args.file_path, 'r') as file:
        private_keys = file.readlines()

    with open(args.output_file, 'w') as file:
        for key in private_keys:
            key = key.strip()
            if len(key) == 64:  # Validate the length of the private key
                try:
                    address = private_key_to_address(key)
                    file.write(address + '\n')
                except Exception as e:
                    print(f"Error processing key {key}: {e}")

if __name__ == "__main__":
    main()
