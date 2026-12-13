# Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
# Conversation: Convert WIF to Addresses
# Conversation ID: 55e0e11c-072d-484b-9dea-d77a22206b82
# Created: 2024-03-30T23:07:14.441091+00:00  Concepts: BIP39/32/44 derivation
# Export path: scripts/1181--convert-wif-to-addresses--55e0e11c-072d-484b-9dea-d77a22206b82/015.py  SHA256: 42ed5fa798f2b7702c39f41bea4567d3c34af288bacb393245764ced5be2c0d2
import sys
from bitcoinlib.keys import PrivateKey
from bitcoinlib.encoding import public_key_to_p2pkh

if len(sys.argv) != 2:
    print("Usage: python wif_to_address.py <file_path>")
    sys.exit(1)

file_path = sys.argv[1]

try:
    with open(file_path, 'r') as file:
        wif = file.readline().strip()
except FileNotFoundError:
    print(f"File '{file_path}' not found.")
    sys.exit(1)

private_key = PrivateKey(wif=wif)
address = public_key_to_p2pkh(private_key.public_key().to_hex())
print("Bitcoin Address:", address)
