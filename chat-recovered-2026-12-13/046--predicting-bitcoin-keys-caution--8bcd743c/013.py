# Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
# Conversation: Predicting Bitcoin Keys: Caution
# Conversation ID: 8bcd743c-977e-44ba-b066-901014b0c1c9
# Created: 2024-05-24T22:06:14.275764+00:00  Concepts: BIP39/32/44 derivation
# Export path: scripts/1328--predicting-bitcoin-keys-caution--8bcd743c-977e-44ba-b066-901014b0c1c9/017.py  SHA256: 19b98efa88d90d456aea6bd21f31414e68deef28e11e268bffc0e86337990929
import requests
import json
from datetime import datetime
from collections import defaultdict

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

def extract_public_key(script):
    # Placeholder function to extract public key from script
    # In real-world scenarios, this might require parsing the scriptPubKey and other data
    # Example: P2PKH script: "76a914{pubkey_hash}88ac"
    if script.startswith("76a914") and script.endswith("88ac"):
        return script[6:-4]  # Extract the public key hash
    return None

def identify_address_type(script):
    if script.startswith("76a914") and script.endswith("88ac"):
        return "P2PKH"
    elif script.startswith("a914") and script.endswith("87"):
        return "P2SH"
    elif script.startswith("0014"):
        return "P2WPKH"
    elif script.startswith("0020"):
        return "P2WSH"
    return "Unknown"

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
        "Confidence": tx.get("confidence"),
        "Ver": tx.get("ver"),
        "Vin Size": tx.get("vin_sz"),
        "Vout Size": tx.get("vout_sz"),
        "Transaction Time": tx.get("received"),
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
            "Age": inp.get("age"),
            "Witness": inp.get("witness"),
            "Public Key": extract_public_key(inp.get("script")),
            "Address Type": identify_address_type(inp.get("script")),
            "Nonce": inp.get("nonce")  # Adding nonce for same-nonce heuristic
        }
        details["Inputs"].append(input_details)
    
    for out in tx.get("outputs", []):
        output_details = {
            "Value": out.get("value"),
            "Script": out.get("script"),
            "Addresses": out.get("addresses"),
            "Spent By": out.get("spent_by"),
            "Data Hex": out.get("data_hex"),
            "Data String": out.get("data_string"),
            "Output Index": out.get("n"),
            "Public Key": extract_public_key(out.get("script")),
            "Address Type": identify_address_type(out.get("script"))
        }
        details["Outputs"].append(output_details)
    
    # Derive additional data
    received_time = datetime.strptime(tx.get("received"), '%Y-%m-%dT%H:%M:%S.%fZ')
    confirmed_time = datetime.strptime(tx.get("confirmed"), '%Y-%m-%dT%H:%M:%S.%fZ') if tx.get("confirmed") else None
    details["Time to Confirm"] = (confirmed_time - received_time).total_seconds() if confirmed_time else None
    
    return details

def main():
    all_transactions = []
    for address in addresses:
        tx = get_first_received_transaction(address)
        if tx:
            details = get_comprehensive_details(tx)
            all_transactions.append(details)
            print(f"First transaction details for address {address}:")
            print(json.dumps(details, indent=4))
        else:
            print(f"No transactions found for address {address}")
    
    # Analyze for commonalities
    analyze_commonalities(all_transactions)

def analyze_commonalities(transactions):
    address_types = defaultdict(int)
    public_keys = defaultdict(list)
    times_to_confirm = []
    shared_inputs = defaultdict(list)
    nonce_groups = defaultdict(list)
    address_reuse = defaultdict(list)
    chain_heuristics = defaultdict(list)

    for tx in transactions:
        tx_hash = tx['Transaction Hash']
        for inp in tx['Inputs']:
            address_types[inp['Address Type']] += 1
            public_keys[inp['Public Key']].append(tx_hash)
            shared_inputs[inp['Addresses'][0]].append(tx_hash)
            if inp['Nonce'] is not None:
                nonce_groups[inp['Nonce']].append(inp['Addresses'][0])
        for out in tx['Outputs']:
            address_types[out['Address Type']] += 1
            public_keys[out['Public Key']].append(tx_hash)
            address_reuse[out['Addresses'][0]].append(tx_hash)
            chain_heuristics[out['Addresses'][0]].append(tx_hash)
        if tx['Time to Confirm']:
            times_to_confirm.append(tx['Time to Confirm'])

    print("\nCommonalities Analysis:")
    print("Address Types Distribution:")
    for addr_type, count in address_types.items():
        print(f"{addr_type}: {count}")
    
    print("\nPublic Key Usage:")
    for pub_key, txs in public_keys.items():
        if pub_key:
            print(f"Public Key {pub_key} used in transactions: {txs}")
    
    print("\nShared Inputs (addresses used as inputs in multiple transactions):")
    for addr, txs in shared_inputs.items():
        print(f"Address {addr} used in transactions: {txs}")

    print("\nSame-Nonce Groups:")
    for nonce, addrs in nonce_groups.items():
        print(f"Nonce {nonce} used by addresses: {addrs}")

    print("\nAddress Reuse:")
    for addr, txs in address_reuse.items():
        print(f"Address {addr} reused in transactions: {txs}")

    print("\nChain Heuristics (addresses appearing in chains of transactions):")
    for addr, txs in chain_heuristics.items():
        print(f"Address {addr} involved in chained transactions: {txs}")

    if times_to_confirm:
        avg_time_to_confirm = sum(times_to_confirm) / len(times_to_confirm)
        print(f"\nAverage Time to Confirm: {avg_time_to_confirm} seconds")

if __name__ == "__main__":
    main()
