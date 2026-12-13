# Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
# Conversation: Filter Dupes in File
# Conversation ID: 7197e11e-b3a5-4421-9d0c-58353bc0e130
# Created: 2024-04-05T07:16:52.620090+00:00  Concepts: secp256k1 arithmetic
# Export path: scripts/1198--filter-dupes-in-file--7197e11e-b3a5-4421-9d0c-58353bc0e130/004.py  SHA256: 5e6369bd790a9c98ea93a32ca5f791a611c58024cfb9a783165505eac450febd
from bitcoin.wallet import CBitcoinSecret, P2PKHBitcoinAddress

# Path to the file containing the WIF private key
file_path = 'wif_key.txt'

try:
    with open(file_path, 'r') as file:
        wif_key = file.read().strip()

        # Create a CBitcoinSecret object from the WIF private key
        bitcoin_secret = CBitcoinSecret(wif_key)

        # Get the P2PKH Bitcoin address
        bitcoin_address = P2PKHBitcoinAddress.from_pubkey(bitcoin_secret.pub)

        print("Bitcoin Address:", bitcoin_address)
except FileNotFoundError:
    print(f"File '{file_path}' not found.")
except IOError:
    print(f"Error reading from file '{file_path}'.")
