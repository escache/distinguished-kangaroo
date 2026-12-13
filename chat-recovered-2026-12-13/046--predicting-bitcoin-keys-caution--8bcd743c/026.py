# Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
# Conversation: Predicting Bitcoin Keys: Caution
# Conversation ID: 8bcd743c-977e-44ba-b066-901014b0c1c9
# Created: 2024-05-24T22:06:14.275764+00:00  Concepts: BIP39/32/44 derivation
# Export path: scripts/1328--predicting-bitcoin-keys-caution--8bcd743c-977e-44ba-b066-901014b0c1c9/038.py  SHA256: 1179351d531eefa9eb7914d0da924b784853667fb2c9ad3516a1d5a361bef7ab
from sklearn.ensemble import IsolationForest
from tensorflow.keras.models import Model
from tensorflow.keras.layers import Input, Dense

def isolation_forest_anomaly_detection(data):
    isolation_forest = IsolationForest(contamination=0.1)
    isolation_forest.fit(data)
    return isolation_forest.predict(data)

def build_autoencoder(input_dim):
    input_layer = Input(shape=(input_dim,))
    encoder = Dense(64, activation="relu")(input_layer)
    encoder = Dense(32, activation="relu")(encoder)
    decoder = Dense(64, activation="relu")(encoder)
    decoder = Dense(input_dim, activation="sigmoid")(decoder)
    autoencoder = Model(inputs=input_layer, outputs=decoder)
    autoencoder.compile(optimizer='adam', loss='mse')
    return autoencoder

def autoencoder_anomaly_detection(data, epochs=50, batch_size=256):
    input_dim = data.shape[1]
    autoencoder = build_autoencoder(input_dim)
    autoencoder.fit(data, data, epochs=epochs, batch_size=batch_size, shuffle=True, validation_split=0.2)
    reconstructions = autoencoder.predict(data)
    reconstruction_errors = np.mean(np.square(data - reconstructions), axis=1)
    threshold = np.percentile(reconstruction_errors, 95)
    return data[reconstruction_errors > threshold]

anomalies_if = isolation_forest_anomaly_detection(transaction_data)
anomalies_ae = autoencoder_anomaly_detection(transaction_data)

print("Anomalies detected by Isolation Forest:", anomalies_if)
print("Anomalies detected by Autoencoder:", anomalies_ae)
