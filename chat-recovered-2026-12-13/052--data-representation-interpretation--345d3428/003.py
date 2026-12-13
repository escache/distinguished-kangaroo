# Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
# Conversation: Data Representation Interpretation
# Conversation ID: 345d3428-d027-477d-be53-8dec0bf4a4e5
# Created: 2024-07-07T17:45:12.632811+00:00  Concepts: Bitcoin puzzles
# Export path: scripts/1498--data-representation-interpretation--345d3428-d027-477d-be53-8dec0bf4a4e5/007.py  SHA256: 28503af10e7a6a1df01e3da35488d0a85ee248157dcbd50c94c6f63a05d0fa52
import requests

def fetch_address_info(address):
    # Use a blockchain explorer API to get transaction details
    url = f"https://blockchain.info/rawaddr/{address}"
    response = requests.get(url)
    if response.status_code == 200:
        return response.json()
    else:
        print(f"Error fetching data for address {address}")
        return None

def extract_transactions(address_data):
    transactions = []
    for tx in address_data['txs']:
        tx_info = {
            'hash': tx['hash'],
            'inputs': [{'prev_out': inp['prev_out']['addr'], 'value': inp['prev_out']['value']} for inp in tx['inputs']],
            'outputs': [{'addr': out['addr'], 'value': out['value']} for out in tx['out'] if 'addr' in out]
        }
        transactions.append(tx_info)
    return transactions

# List of solved Bitcoin addresses from the puzzle
solved_addresses = [
    "1A1zP1eP5QGefi2DMPTfTL5SLmv7DivfNa",
    # Add more addresses as needed
]

def gather_info(solved_addresses):
    all_transactions = {}
    for address in solved_addresses:
        address_data = fetch_address_info(address)
        if address_data:
            transactions = extract_transactions(address_data)
            all_transactions[address] = transactions
    return all_transactions

# Gather information for solved addresses
info = gather_info(solved_addresses)
print(info)
