# Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
# Conversation: AWS managed Ethereum and ENS
# Conversation ID: 45da7e6e-488c-47a0-b40f-20713fa6bc5b
# Created: 2023-03-21T04:51:49.137723+00:00  Concepts: secp256k1 arithmetic
# Export path: scripts/0025--aws-managed-ethereum-and-ens--45da7e6e-488c-47a0-b40f-20713fa6bc5b/004.py  SHA256: abea2b5fe8ff7be34336f8fd82957961af7ae075d319fb399ffe4f897700520d
import hashlib
import base58

address = '1Pq6ZX74n7KvWpHtLX19rLnE37iMA4FTWC'
given_wif = '5HpHagT65TZzG1PH3CSu63k8DbpvD8s5ip'

# Convert the address to a public key hash
decoded_address = base58.b58decode(address)[1:-4]

# Generate the private key from the public key hash
private_key = bytes.fromhex('80') + decoded_address

# Calculate the checksum of the private key
checksum = hashlib.sha256(hashlib.sha256(private_key).digest()).digest()[:4]

# Append the checksum to the private key
extended_key = private_key + checksum

# Convert the extended private key to Base58
generated_wif = base58.b58encode(extended_key).decode()

# Find the missing characters in the given WIF
for i, (c1, c2) in enumerate(zip(given_wif, generated_wif)):
    if c1 != c2:
        print(f'Missing character at position {i}: {c2}')
        break
