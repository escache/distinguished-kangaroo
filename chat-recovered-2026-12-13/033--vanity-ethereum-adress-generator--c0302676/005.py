# Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
# Conversation: Vanity Ethereum Adress Generator
# Conversation ID: c0302676-7222-4b37-b481-00070261e1b8
# Created: 2024-04-07T21:02:40.263900+00:00  Concepts: BIP39/32/44 derivation
# Export path: scripts/1205--vanity-ethereum-adress-generator--c0302676-7222-4b37-b481-00070261e1b8/005.py  SHA256: 13d4bd369a07f1da7fe53d2b16ff03e0b707ecf575df99a0ff1fbce305fc8e26
import argparse
from eth_keys import keys
from eth_utils import keccak
import os

def generate_vanity_address(prefix, continuous=False):
    while True:
        private_key = os.urandom(32).hex()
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
