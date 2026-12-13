# Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
# Conversation: ROT and Bitcoin Data
# Conversation ID: 67492652-9cb8-8004-b861-db19de4bee64
# Created: 2024-11-29T02:26:26.813294+00:00  Concepts: secp256k1 arithmetic
# Export path: scripts/1725--rot-and-bitcoin-data--67492652-9cb8-8004-b861-db19de4bee64/009.py  SHA256: 4658cdbf9b6b1dd68850ed4cbc125322f8b23363065eaeb88a20a1cf8b7b432b
import re
import pandas as pd

# STEP 1: Restore Original Data
# Input list of altered Bitcoin addresses (without the leading '1')
altered_addresses = [
    "BgGZ9tcN4rm9KBzDn7KprQz87SZ26SAMH",
    "CUNEBjYrCn2y1SdiUMohaKUi4wpP326Lb",
    "9ZewH8Kk1PDbSNdJ97FP4EiCjTRaZMZQA",
    "EhqbyUMvvs7BfL8goY6qcPbD6YKfPqb7e",
    "E6NuFjCi27W5zoXg8TRdcSRq84zJeBW3k",
    "PitScNLyp2HCygzadCh7FveTnfmpPbfp8",
    "McVt1vMtCC7yn5b9wgX1833yCcLXzueeC",
    "M92tSqNmQLYw33fuBvjmeadirh1ysMBxK",
    "CQFwcjw1dwhtkVWBttNLDtqL7ivBonGPV",
    "LeBZP5QCwwgXRtmVUvTVrraqPUokyLHqe",
    "PgQVLmst3Z314JrQn5TNiys8Hc38TcXJu",
    "DBaumZxUkM4qMQRt2LVWyFJq5kDtSZQot",
    "Pie8JkxBT6MGPz9Nvi3fsPkr2D8q3GBc1",
    "ErZWg5cFCe4Vw5BzgfzB74VNLaXEiEkhk",
    "QCbW9HWnwQWiQqVo5exhAnmfqKRrCRsvW",
    "BDyrQ6WoF8VN3g9SAS1iKZcPzFfnDVieY",
    "HduPEXZRdG26SUT5Yk83mLkPyjnZuJ7Bm",
    "GnNTmTVLZiqQfLbAdp9DVdicEnB5GoERE",
    "NWmZRpHH4XSPwsW6dsS3nrNWfL1yrJj4w",
    "HsMJxNiV7TLxmoF6uJNkydxPFDog4NQum"
    # Add remaining addresses here...
]

# Restore by prepending '1'
restored_addresses = ["1" + address for address in altered_addresses]

# Join restored addresses into a single string
restored_data = ''.join(restored_addresses)

# Apply Transformations
restored_hex = restored_data.encode('utf-8').hex()

# XOR Transformation
xor_key = "KONAMI".encode('utf-8')
xor_result = bytearray()
for i in range(len(restored_hex)):
    xor_result.append(ord(restored_hex[i]) ^ xor_key[i % len(xor_key)])

# Vigenère Cipher
def vigenere_encrypt(text, key):
    encrypted = []
    key_as_int = [ord(i) for i in key]
    for i, char in enumerate(text):
        value = (ord(char) + key_as_int[i % len(key)]) % 256
        encrypted.append(chr(value))
    return ''.join(encrypted)

vigenere_result = vigenere_encrypt(xor_result.decode('latin-1', errors='ignore'), "KONAMI")

# ROT47 Transformation
def rot47(s):
    result = []
    for char in s:
        ascii_val = ord(char)
        if 33 <= ascii_val <= 126:
            result.append(chr(33 + ((ascii_val + 14) % 94)))
        else:
            result.append(char)
    return ''.join(result)

rot47_result = rot47(vigenere_result)

# Identify Transaction Links
bitcoin_address_pattern = r"[13][a-km-zA-HJ-NP-Z1-9]{25,34}"
txid_pattern = r"\b[0-9a-fA-F]{64}\b"

bitcoin_addresses = re.findall(bitcoin_address_pattern, rot47_result)
txids = re.findall(txid_pattern, rot47_result)

# Print Full Output to Terminal
print("Bitcoin Addresses Found:")
print("\n".join(bitcoin_addresses) if bitcoin_addresses else "None found.")

print("\nTransaction IDs (TXIDs) Found:")
print("\n".join(txids) if txids else "None found.")

# Save Results to File
file_path = "transaction_analysis.txt"  # Save to the current directory
with open(file_path, "w") as f:
    f.write("Bitcoin Addresses:\n")
    f.writelines("\n".join(bitcoin_addresses))
    f.write("\n\nTransaction IDs (TXIDs):\n")
    f.writelines("\n".join(txids))

print(f"\nAnalysis results saved to: {file_path}")
