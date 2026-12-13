# Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
# Conversation: Bitcoin TX 120 Significance
# Conversation ID: 974d7b7e-beef-4e86-9d60-debacf3f7386
# Created: 2024-07-15T09:06:04.225596+00:00  Concepts: Bitcoin puzzles
# Export path: scripts/1532--bitcoin-tx-120-significance--974d7b7e-beef-4e86-9d60-debacf3f7386/009.py  SHA256: ad6a285843fc7969c86ba80dfd3a8da06676a67bc3b38259152be9d90f9b21c4
sequences = [
    "120;120;1;0x",
    "120;120;1;0x",
    "120;120;1;0x",
    "120;120;1;0x",
    "120;120;1;0x",
    "120;120;1;0x",
    "120;120;1;0x",
    "120;120;1;0x",
    "120;120;1;0x",
    "120;120;1;0x",
    "120;120;1;0x",
    "120;120;1;0x",
    "120;120;1;0x",
    "120;120;1;0x",
    "120;120;1;0x",
    "120;120;1;0x",
    "120;120;1;0x",
    "120;120;1;0x",
    "120;120;1;0x",
    "120;120;1;0x",
    "120;120;1;0x",
    "120;120;1;0x",
    "120;120;1;0x",
    "120;120;1;0x",
    "120;120;1;0x",
    "120;120;1;0x",
    "120;120;1;0x",
    "120;120;1;0x",
    "120;120;1;0x",
    "120;120;1;0x",
    "120;120;1;0x",
    "120;120;1;0x",
    "120;120;1;0x",
    "120;120;1;0x",
    "120;120;1;0x",
    "120;120;1;0x",
    "120;120;1;0x",
    "120;120;1;0x",
    "120;120;1;0x",
    "120;120;1;0x",
    "120;120;1;0x",
    "120;120;1;0x",
    "120;120;1;0x",
    "120;120;1;0x",
    "120;120;1;0x",
    "120;120;1;0x",
    "120;120;1;0x",
    "120;120;1;0x",
    "120;120;1;0x",
    "120;120;1;0x",
    "120;120;1;0x",
    "120;120;1;0x",
    "120;120;1;0x",
    "120;120;1;0x",
    "120;120;1;0x",
    "120;120;1;0x",
    "120;120;1;0x",
    "120;120;1;0x",
    "120;120;1;0x",
    "120;120",
    "120;120;1;0x",
    "120;120;1;0x",
    "120;120;1;0x",
    "120;120;1;0x",
    "120;120;1;0x"
]

# Process sequences
processed_sequences = []

for seq in sequences:
    parts = seq.split(';')
    
    if len(parts) == 4:
        value1, value2, value3, hex_value = parts
        processed_sequences.append({
            "value1": int(value1),
            "value2": int(value2),
            "value3": int(value3),
            "hex_value": hex_value
        })
    else:
        print(f"Incomplete or invalid sequence found: {seq}")

# Output the processed sequences
for item in processed_sequences:
    print(item)

# Optional: Convert to DataFrame for further analysis
import pandas as pd

df = pd.DataFrame(processed_sequences)
print(df)
