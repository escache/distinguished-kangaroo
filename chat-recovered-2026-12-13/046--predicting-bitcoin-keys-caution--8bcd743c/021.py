# Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
# Conversation: Predicting Bitcoin Keys: Caution
# Conversation ID: 8bcd743c-977e-44ba-b066-901014b0c1c9
# Created: 2024-05-24T22:06:14.275764+00:00  Concepts: BIP39/32/44 derivation
# Export path: scripts/1328--predicting-bitcoin-keys-caution--8bcd743c-977e-44ba-b066-901014b0c1c9/032.py  SHA256: eebb4dbc8fb84836cae921e4f2ea93c09a69ac4875d430c04990a3ac1c8bd683
import tensorflow as tf
from tensorflow.keras.models import Model
from tensorflow.keras.layers import Input, Dense

def build_autoencoder(input_dim):
    input_layer = Input(shape=(input_dim,))
    encoder = Dense(64, activation="relu")(input_layer)
    encoder = Dense(32, activation="relu")(encoder)
    decoder = Dense(64, activation="relu")(encoder)
    decoder = Dense(input_dim, activation="sigmoid")(decoder)
    autoencoder = Model(inputs=input_layer, outputs=decoder)
    autoencoder.compile(optimizer='adam', loss='mse')
    return autoencoder

def train_autoencoder(data, epochs=50, batch_size=256):
    input_dim = data.shape[1]
    autoencoder = build_autoencoder(input_dim)
    autoencoder.fit(data, data, epochs=epochs, batch_size=batch_size, shuffle=True, validation_split=0.2)
    return autoencoder

def detect_anomalies(autoencoder, data):
    reconstructions = autoencoder.predict(data)
    reconstruction_errors = np.mean(np.square(data - reconstructions), axis=1)
    threshold = np.percentile(reconstruction_errors, 95)
    anomalies = data[reconstruction_errors > threshold]
    return anomalies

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

    # Train autoencoder and detect anomalies
    autoencoder = train_autoencoder(data)
    anomalies = detect_anomalies(autoencoder, data)
    
    print("\nAnomalies Detected by Autoencoder:")
    for anomaly in anomalies:
        print(anomaly)
