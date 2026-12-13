# Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
# Conversation: Derive Ethereum Addresses from Private Keys
# Conversation ID: d59a3708-166f-445b-8cfa-0b19187d8d87
# Created: 2024-03-15T06:52:33.363627+00:00  Concepts: secp256k1 arithmetic
# Export path: scripts/1122--derive-ethereum-addresses-from-private-k--d59a3708-166f-445b-8cfa-0b19187d8d87/002.py  SHA256: 3c156f2ae8928ca3b1c030e7100aae6f1ef084d3da39cf176db2366a5d1a22c5
import re
from eth_keys import keys
from eth_utils import to_checksum_address

def is_valid_private_key(key_hex):
    try:
        int_key = int(key_hex, 16)
        return 0 < int_key < 0xfffffffffffffffffffffffffffffffebaaedce6af48a03bbfd25e8cd0364141
    except ValueError:
        return False

def extract_hex_strings(filename):
    hex_pattern = re.compile(r'\b[0-9a-fA-F]{64}\b')
    hex_strings = set()

    with open(filename, 'r') as f:
        for line in f:
            matches = hex_pattern.findall(line)
            for match in matches:
                if is_valid_private_key(match):
                    hex_strings.add(match.lower())

    return hex_strings

def derive_eth_address(private_key_hex):
    # Convert hex string to private key object
    private_key = keys.PrivateKey(bytes.fromhex(private_key_hex))
    
    # Get the Ethereum address associated with this private key
    address = private_key.public_key.to_address()

    # Convert to checksum address format
    checksum_address = to_checksum_address(address)

    return checksum_address

def main():
    input_file = '/home/dot/eth/wallet/pkeys2.txt'
    output_file = '/home/dot/eth/wallet/addr.txt'

    hex_strings = extract_hex_strings(input_file)

    with open(output_file, 'w') as f:
        for hex_string in hex_strings:
            eth_address = derive_eth_address(hex_string)
            f.write(eth_address + '\n')

if __name__ == '__main__':
    main()
