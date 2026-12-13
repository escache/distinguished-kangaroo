# Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
# Conversation: Predicting Bitcoin Keys: Caution
# Conversation ID: 8bcd743c-977e-44ba-b066-901014b0c1c9
# Created: 2024-05-24T22:06:14.275764+00:00  Concepts: BIP39/32/44 derivation
# Export path: scripts/1328--predicting-bitcoin-keys-caution--8bcd743c-977e-44ba-b066-901014b0c1c9/023.py  SHA256: 767b229c97ea1e38899f63bc1d9b7a4f1a14b181e5e90dacdeafe2c161ea3aa9
import networkx as nx
import matplotlib.pyplot as plt

def build_transaction_graph(transactions):
    G = nx.DiGraph()
    for tx in transactions:
        tx_hash = tx[1]
        inputs = json.loads(tx[18])
        outputs = json.loads(tx[19])
        for inp in inputs:
            if inp['Addresses']:
                G.add_edge(inp['Addresses'][0], tx_hash, value=inp['Output Value'])
        for out in outputs:
            if out['Addresses']:
                G.add_edge(tx_hash, out['Addresses'][0], value=out['Value'])
    return G

def visualize_transaction_graph(G):
    pos = nx.spring_layout(G)
    plt.figure(figsize=(12, 12))
    nx.draw(G, pos, with_labels=True, node_size=50, node_color="skyblue", font_size=8, font_color="black")
    plt.title("Bitcoin Transaction Graph")
    plt.show()

def main():
    setup_database()
    transactions = []
    for address in addresses:
        tx = get_first_received_transaction(address)
        if tx:
            details = get_comprehensive_details(tx)
            store_transaction_details(address, details)
            transactions.append(details)
            print(f"First transaction details for address {address}:")
            print(json.dumps(details, indent=4))
        else:
            print(f"No transactions found for address {address}")
    
    analyze_commonalities()
    
    # Build and visualize transaction graph
    G = build_transaction_graph(transactions)
    visualize_transaction_graph(G)
