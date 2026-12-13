# Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
# Conversation: ROT and Bitcoin Data
# Conversation ID: 67492652-9cb8-8004-b861-db19de4bee64
# Created: 2024-11-29T02:26:26.813294+00:00  Concepts: secp256k1 arithmetic
# Export path: scripts/1725--rot-and-bitcoin-data--67492652-9cb8-8004-b861-db19de4bee64/001.py  SHA256: cbdf5a5bf9a41ae013ed2234bcff1c23d466dc4fefbf16347075030f79789570
import re
import pandas as pd

# Define patterns for Bitcoin addresses and transaction IDs
bitcoin_address_pattern = r"[13][a-km-zA-HJ-NP-Z1-9]{25,34}"  # Base58Check for Bitcoin addresses
txid_pattern = r"\b[0-9a-fA-F]{64}\b"  # 64-character hexadecimal transaction IDs

# Scan the ROT47 output for matches
bitcoin_addresses = re.findall(bitcoin_address_pattern, rot47_result)
txids = re.findall(txid_pattern, rot47_result)

# Organize findings into a DataFrame for display or export
transaction_links = {
    "Bitcoin Addresses": bitcoin_addresses,
    "Transaction IDs (TXIDs)": txids,
    "Count of Addresses": len(bitcoin_addresses),
    "Count of TXIDs": len(txids),
}

# Display results in DataFrame format
transaction_links_df = pd.DataFrame({
    "Type": ["Bitcoin Address", "TXID"],
    "Count": [len(bitcoin_addresses), len(txids)],
    "Examples": [bitcoin_addresses[:10], txids[:10]],  # Show the first 10 of each
})

# Save results to a file for export if needed
transaction_links_path = "/mnt/data/transaction_links_analysis.txt"
with open(transaction_links_path, "w") as f:
    f.write("Bitcoin Addresses:\n")
    f.writelines("\n".join(bitcoin_addresses))
    f.write("\n\nTransaction IDs (TXIDs):\n")
    f.writelines("\n".join(txids))

transaction_links_path  # Provide this path for download or additional analysis
