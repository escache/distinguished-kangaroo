# Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
# Conversation: Vanity Ethereum Adress Generator
# Conversation ID: c0302676-7222-4b37-b481-00070261e1b8
# Created: 2024-04-07T21:02:40.263900+00:00  Concepts: BIP39/32/44 derivation
# Export path: scripts/1205--vanity-ethereum-adress-generator--c0302676-7222-4b37-b481-00070261e1b8/003.py  SHA256: ce6e873b8b0692b5830fab62ff59dcaa694932cd29c85e3190f5e983666b059e
import argparse
from eth_keys import keys
from eth_utils import keccak

def generate_vanity_address(prefix, continuous=False):
    while True:
        private_key = keys.PrivateKey(keccak(bytes.fromhex(keys.PrivateKey().from_nonce().hex()))).to_hex()
        address = keys.PrivateKey(private_key).public_key.to_checksum_address()
        if address.startswith(prefix):
            print(f"Address: {address} | Private Key: {private_key}")
            if not continuous:
                break

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Generate vanity Ethereum addresses.")
    parser.add_argument("--prefix", type=str, required=True, help="Prefix to match at the start of the address.")
    parser.add_argument("--cont", action="store_true", help="Continuous search for matching addresses.")
    args = parser.parse_args()

    prefix = args.prefix.lower()
    if not prefix.startswith("0x"):
        prefix = "0x" + prefix

    generate_vanity_address(prefix, args.cont)
