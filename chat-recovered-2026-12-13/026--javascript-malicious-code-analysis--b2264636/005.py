# Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
# Conversation: JavaScript Malicious Code Analysis
# Conversation ID: b2264636-05f4-414b-82b4-757a9cb272f8
# Created: 2024-01-02T19:02:49.703554+00:00  Concepts: secp256k1 arithmetic
# Export path: scripts/0899--javascript-malicious-code-analysis--b2264636-05f4-414b-82b4-757a9cb272f8/008.py  SHA256: 4997322d2642164428e1112265bcce5c63436cd0674b97dcb869bdb718600f1c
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
    parser = argparse.ArgumentParser(description='Convert Ethereum private keys to addresses.')
    parser.add_argument('input_file', type=str, help='Path to the file containing the private keys')
    parser.add_argument('output_file', type=str, help='Path to the output file for Ethereum addresses')

    args = parser.parse_args()

    with open(args.input_file, 'r') as in_file, open(args.output_file, 'w') as out_file:
        for line in in_file:
            private_key_hex = line.strip()
            if len(private_key_hex) == 64:  # Validate the length of the private key
                try:
                    address = private_key_to_address(private_key_hex)
                    out_file.write(address + '\n')
                except Exception as e:
                    print(f"Error processing key {private_key_hex}: {e}")

if __name__ == "__main__":
    main()
