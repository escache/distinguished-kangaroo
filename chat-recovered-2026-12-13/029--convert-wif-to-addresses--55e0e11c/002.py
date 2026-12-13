# Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
# Conversation: Convert WIF to Addresses
# Conversation ID: 55e0e11c-072d-484b-9dea-d77a22206b82
# Created: 2024-03-30T23:07:14.441091+00:00  Concepts: BIP39/32/44 derivation
# Export path: scripts/1181--convert-wif-to-addresses--55e0e11c-072d-484b-9dea-d77a22206b82/017.py  SHA256: 8da6b6e3f67a61f5f97184711e8f74cc30ca80a02e788c55fb9c9c2cfcd83796
import json
from bitcoinlib.keys import PrivateKey
from bitcoinlib.encoding import public_key_to_p2pkh

# Path to the JSON file containing the WIF
file_path = 'your_file_path_here'

try:
    with open(file_path, 'r') as file:
        data = json.load(file)
        wif = data.get('wif')
        if not wif:
            raise ValueError('WIF not found in JSON file')
except FileNotFoundError:
    print(f"File '{file_path}' not found.")
    exit(1)
except ValueError as e:
    print(e)
    exit(1)

private_key = PrivateKey(wif=wif)
address = public_key_to_p2pkh(private_key.public_key().to_hex())
print("Bitcoin Address:", address)
