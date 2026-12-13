# Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
# Conversation: Predicting Bitcoin Keys: Caution
# Conversation ID: 8bcd743c-977e-44ba-b066-901014b0c1c9
# Created: 2024-05-24T22:06:14.275764+00:00  Concepts: BIP39/32/44 derivation
# Export path: scripts/1328--predicting-bitcoin-keys-caution--8bcd743c-977e-44ba-b066-901014b0c1c9/011.py  SHA256: e460a84ea99b3d35b21fdff1566f071a687e53de16ebd93d2a8631c7f6dd7a39
import requests

# BlockCypher API URL
API_URL = "https://api.blockcypher.com/v1/btc/main/addrs/{}/full"

# List of Bitcoin addresses
addresses = [
    "your_bitcoin_address1",
    "your_bitcoin_address2",
    "your_bitcoin_address3"
]

def get_first_received_transaction(address):
    response = requests.get(API_URL.format(address))
    if response.status_code == 200:
        data = response.json()
        txs = data.get("txs", [])
        for tx in txs:
            for output in tx.get("outputs", []):
                if address in output.get("addresses", []):
                    return tx  # Return the first transaction where the address appears as a recipient
    return None

def main():
    for address in addresses:
        tx = get_first_received_transaction(address)
        if tx:
            print(f"First transaction for address {address}:")
            print(f"Transaction Hash: {tx['hash']}")
            print(f"Transaction Details: {tx}")
        else:
            print(f"No transactions found for address {address}")

if __name__ == "__main__":
    main()
