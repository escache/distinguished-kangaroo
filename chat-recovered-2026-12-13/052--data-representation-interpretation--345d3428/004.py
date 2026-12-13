# Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
# Conversation: Data Representation Interpretation
# Conversation ID: 345d3428-d027-477d-be53-8dec0bf4a4e5
# Created: 2024-07-07T17:45:12.632811+00:00  Concepts: Bitcoin puzzles
# Export path: scripts/1498--data-representation-interpretation--345d3428-d027-477d-be53-8dec0bf4a4e5/009.py  SHA256: 9de9aafb73b9224fc2e623bafc62152d2db542770f26cbdb59dc2012ffeb3e8d
import requests
import re

def extract_addresses(filename):
    with open(filename, 'r') as file:
        data = file.read()
    
    # Regular expression to match Bitcoin addresses
    address_pattern = r'1[1-9A-HJ-NP-Za-km-z]{25,34}'
    addresses = re.findall(address_pattern, data)
    
    return addresses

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

def gather_info(solved_addresses):
    all_transactions = {}
    for address in solved_addresses:
        address_data = fetch_address_info(address)
        if address_data:
            transactions = extract_transactions(address_data)
            all_transactions[address] = transactions
    return all_transactions

# Extract addresses from the uploaded document
filename = 'puzzle.txt'
solved_addresses = extract_addresses(filename)

# Gather information for solved addresses
info = gather_info(solved_addresses)
print(info)
