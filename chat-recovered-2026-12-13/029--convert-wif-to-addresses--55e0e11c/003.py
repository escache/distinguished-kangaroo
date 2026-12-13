# Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
# Conversation: Convert WIF to Addresses
# Conversation ID: 55e0e11c-072d-484b-9dea-d77a22206b82
# Created: 2024-03-30T23:07:14.441091+00:00  Concepts: BIP39/32/44 derivation
# Export path: scripts/1181--convert-wif-to-addresses--55e0e11c-072d-484b-9dea-d77a22206b82/031.py  SHA256: 299afd0f733e4edbe24babff136fa38bf158d6baf197a092672157e0c498fa11
from btclib import bip32, wif

# Path to the file containing the WIFs
input_file_path = 'wif2address.txt'
output_file_path = 'addresses.txt'

try:
    with open(input_file_path, 'r') as input_file, open(output_file_path, 'w') as output_file:
        for line in input_file:
            wif_key = line.strip()
            if wif_key:
                private_key = wif.decode(wif_key)
                public_key = bip32.private_key_to_public_key(private_key)
                address = bip32.public_key_to_address(public_key)
                result = f"WIF: {wif_key} => Bitcoin Address: {address}\n"
                output_file.write(result)
except FileNotFoundError:
    print(f"File '{input_file_path}' not found.")
except Exception as e:
    print("An error occurred:", e)
