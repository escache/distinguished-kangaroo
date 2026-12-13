# Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
# Conversation: Predicting Bitcoin Keys: Caution
# Conversation ID: 8bcd743c-977e-44ba-b066-901014b0c1c9
# Created: 2024-05-24T22:06:14.275764+00:00  Concepts: BIP39/32/44 derivation
# Export path: scripts/1328--predicting-bitcoin-keys-caution--8bcd743c-977e-44ba-b066-901014b0c1c9/013.py  SHA256: e707ad4b3c4658f16367b99c9dbc1f30e00715dcb448a1b44daa41fa163bc997
import requests
import json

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

def get_comprehensive_details(tx):
    details = {
        "Transaction Hash": tx.get("hash"),
        "Block Height": tx.get("block_height"),
        "Block Index": tx.get("block_index"),
        "Received Time": tx.get("received"),
        "Confirmed Time": tx.get("confirmed"),
        "Total": tx.get("total"),
        "Fees": tx.get("fees"),
        "Size": tx.get("size"),
        "Preference": tx.get("preference"),
        "Double Spend": tx.get("double_spend"),
        "Confirmations": tx.get("confirmations"),
        "Relayed By": tx.get("relayed_by"),
        "Inputs": [],
        "Outputs": []
    }
    for inp in tx.get("inputs", []):
        input_details = {
            "Previous Transaction Hash": inp.get("prev_hash"),
            "Output Index": inp.get("output_index"),
            "Script": inp.get("script"),
            "Addresses": inp.get("addresses"),
            "Output Value": inp.get("output_value"),
            "Sequence": inp.get("sequence"),
            "Age": inp.get("age")
        }
        details["Inputs"].append(input_details)
    
    for out in tx.get("outputs", []):
        output_details = {
            "Value": out.get("value"),
            "Script": out.get("script"),
            "Addresses": out.get("addresses"),
            "Spent By": out.get("spent_by"),
            "Data Hex": out.get("data_hex"),
            "Data String": out.get("data_string")
        }
        details["Outputs"].append(output_details)
    
    return details

def main():
    for address in addresses:
        tx = get_first_received_transaction(address)
        if tx:
            print(f"First transaction details for address {address}:")
            details = get_comprehensive_details(tx)
            print(json.dumps(details, indent=4))
        else:
            print(f"No transactions found for address {address}")

if __name__ == "__main__":
    main()
