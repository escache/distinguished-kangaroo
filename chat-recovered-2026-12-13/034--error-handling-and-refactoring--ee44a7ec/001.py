# Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
# Conversation: Error Handling and Refactoring
# Conversation ID: ee44a7ec-e723-4110-8cd3-79bfebf3e2a8
# Created: 2024-04-10T10:20:05.069109+00:00  Concepts: secp256k1 arithmetic
# Export path: scripts/1209--error-handling-and-refactoring--ee44a7ec-e723-4110-8cd3-79bfebf3e2a8/001.py  SHA256: 3543bb304ee2be12a5801578438f31387138222fc655339d91033affeed29795
import re
from eth_keys import keys
from eth_utils import to_checksum_address

def extract_hex_strings(filename):
    hex_pattern = re.compile(r'\b[0-9a-fA-F]{64}\b')
    hex_strings = set()

    try:
        with open(filename, 'r') as f:
            for line in f:
                matches = hex_pattern.findall(line)
                hex_strings.update(matches)
    except FileNotFoundError:
        print(f"Error: File '{filename}' not found.")
    except Exception as e:
        print(f"An error occurred: {e}")

    return hex_strings

def derive_eth_address(private_key_hex):
    try:
        private_key = keys.PrivateKey(bytes.fromhex(private_key_hex))
        address = private_key.public_key.to_address()
        checksum_address = to_checksum_address(address)
        return checksum_address
    except Exception as e:
        print(f"Error deriving Ethereum address for private key {private_key_hex}: {e}")
        return None

def main():
    input_file = '/home/dot/search/ens2.txt'
    output_file = '/home/dot/search/ens3.txt'

    hex_strings = extract_hex_strings(input_file)

    with open(output_file, 'w') as f:
        for hex_string in hex_strings:
            eth_address = derive_eth_address(hex_string)
            if eth_address:
                f.write(eth_address + '\n')

if __name__ == '__main__':
    main()
