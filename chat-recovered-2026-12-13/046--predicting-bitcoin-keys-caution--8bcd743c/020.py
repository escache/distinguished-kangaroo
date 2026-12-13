# Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
# Conversation: Predicting Bitcoin Keys: Caution
# Conversation ID: 8bcd743c-977e-44ba-b066-901014b0c1c9
# Created: 2024-05-24T22:06:14.275764+00:00  Concepts: BIP39/32/44 derivation
# Export path: scripts/1328--predicting-bitcoin-keys-caution--8bcd743c-977e-44ba-b066-901014b0c1c9/031.py  SHA256: 3c56087681cdc06f1d03d56f82dadc5b58a5c66182faac0c8224d47de011e3c1
from sklearn.cluster import KMeans

def kmeans_clustering(data, n_clusters=3):
    kmeans = KMeans(n_clusters=n_clusters)
    kmeans.fit(data)
    labels = kmeans.labels_
    return labels

def cluster_and_anomaly_detection(transactions):
    transaction_data = []
    for tx in transactions:
        tx_hash = tx[1]
        inputs = json.loads(tx[18])
        outputs = json.loads(tx[19])
        for inp in inputs:
            transaction_data.append([inp['Output Value'], inp['Addresses'][0]])
        for out in outputs:
            transaction_data.append([out['Value'], out['Addresses'][0]])

    data = np.array(transaction_data)
    
    # Apply K-Means clustering
    kmeans_labels = kmeans_clustering(data)
    print("\nK-Means Clustering Results:")
    for label in set(kmeans_labels):
        print(f"Cluster {label}:")
        cluster_points = data[kmeans_labels == label]
        for point in cluster_points:
            print(point)

    # Anomaly detection: transactions that are classified as noise (label -1) can be considered anomalies
    isolation_forest = IsolationForest(contamination=0.1)
    isolation_forest.fit(data)
    isolation_labels = isolation_forest.predict(data)
    
    print("\nAnomalies Detected by Isolation Forest:")
    anomalies = data[isolation_labels == -1]
    for anomaly in anomalies:
        print(anomaly)
