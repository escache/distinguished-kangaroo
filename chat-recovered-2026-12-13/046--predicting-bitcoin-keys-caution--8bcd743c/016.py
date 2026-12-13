# Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
# Conversation: Predicting Bitcoin Keys: Caution
# Conversation ID: 8bcd743c-977e-44ba-b066-901014b0c1c9
# Created: 2024-05-24T22:06:14.275764+00:00  Concepts: BIP39/32/44 derivation
# Export path: scripts/1328--predicting-bitcoin-keys-caution--8bcd743c-977e-44ba-b066-901014b0c1c9/024.py  SHA256: 34ce9ecf58e432a0c7041b0ec04cd3833ab8efafd7d68e3f1945f4722b70ade0
from sklearn.ensemble import IsolationForest

def cluster_and_anomaly_detection(transactions):
    transaction_data = []
    for tx in transactions:
        tx_hash = tx[1]
        inputs = json.loads(tx[18])
        outputs = json.loads(tx[19])
        for inp in inputs:
            transaction_data.append([inp['Previous Transaction Hash'], inp['Output Index'], inp['Output Value'], inp['Addresses'][0]])
        for out in outputs:
            transaction_data.append([out['Value'], out['Addresses'][0]])

    data = np.array(transaction_data)
    
    isolation_forest = IsolationForest(contamination=0.1)
    isolation_forest.fit(data)
    labels = isolation_forest.predict(data)
    
    print("\nAnomalies Detected by Isolation Forest:")
    anomalies = data[labels == -1]
    for anomaly in anomalies:
        print(anomaly)
