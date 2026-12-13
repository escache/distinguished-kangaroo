# Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
# Conversation: Predicting Bitcoin Keys: Caution
# Conversation ID: 8bcd743c-977e-44ba-b066-901014b0c1c9
# Created: 2024-05-24T22:06:14.275764+00:00  Concepts: BIP39/32/44 derivation
# Export path: scripts/1328--predicting-bitcoin-keys-caution--8bcd743c-977e-44ba-b066-901014b0c1c9/035.py  SHA256: 3028f2ab65e92a78748701e30064254d163c145c55c9af54b5a7d3a85c98e795
import networkx as nx

def shared_input_heuristic(transactions):
    shared_inputs = defaultdict(list)
    for tx in transactions:
        inputs = tx['inputs']
        for inp in inputs:
            address = inp['address']
            shared_inputs[address].append(tx['hash'])
    return shared_inputs

def change_address_detection(transactions):
    change_addresses = {}
    for tx in transactions:
        outputs = tx['outputs']
        inputs = [inp['address'] for inp in tx['inputs']]
        for out in outputs:
            if out['address'] in inputs:
                change_addresses[tx['hash']] = out['address']
    return change_addresses

def address_reuse_heuristic(transactions):
    reused_addresses = defaultdict(list)
    for tx in transactions:
        inputs = tx['inputs']
        outputs = tx['outputs']
        for inp in inputs:
            reused_addresses[inp['address']].append(tx['hash'])
        for out in outputs:
            reused_addresses[out['address']].append(tx['hash'])
    return reused_addresses

def same_nonce_heuristic(transactions):
    nonce_groups = defaultdict(list)
    for tx in transactions:
        nonce = tx['nonce']
        nonce_groups[nonce].append(tx['hash'])
    return nonce_groups

def chain_heuristics(transactions):
    G = nx.DiGraph()
    for tx in transactions:
        inputs = tx['inputs']
        outputs = tx['outputs']
        for inp in inputs:
            for out in outputs:
                G.add_edge(inp['address'], out['address'], tx_hash=tx['hash'])
    return G
