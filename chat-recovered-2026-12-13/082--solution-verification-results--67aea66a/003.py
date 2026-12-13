# Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
# Conversation: Solution Verification Results
# Conversation ID: 67aea66a-c4f0-8004-9464-c9626b56b826
# Created: 2025-02-14T02:11:54.975423+00:00  Concepts: secp256k1 arithmetic
# Export path: scripts/1924--solution-verification-results--67aea66a-c4f0-8004-9464-c9626b56b826/003.py  SHA256: 2e6abb22799dbd33dd96c835f96810794526ba9fce7509295f067515173ddfa1
import hashlib
import base58

def private_key_to_wif(private_key_hex, compressed=True):
    # Remove a potential "0x" prefix and convert the hex string to bytes.
    if private_key_hex.startswith("0x"):
        private_key_hex = private_key_hex[2:]
    private_key_bytes = bytes.fromhex(private_key_hex)
    
    # For Bitcoin mainnet, prepend the version byte (0x80).
    extended_key = b'\x80' + private_key_bytes
    
    # Append the compressed flag (0x01) if we're using a compressed public key.
    if compressed:
        extended_key += b'\x01'
    
    # Calculate the checksum: perform double SHA-256 and take the first 4 bytes.
    checksum = hashlib.sha256(hashlib.sha256(extended_key).digest()).digest()[:4]
    
    # Append the checksum to the extended key.
    final_key = extended_key + checksum
    
    # Base58Check encode the result.
    return base58.b58encode(final_key).decode()

# Dictionary of the private keys from the log (indices 148 through 156)
private_keys = {
    148: "f341d75e39e4c07776587f41b4aaffdefcb239da3e3ed3e4a833053125d0ffff",
    149: "8f128cd01d1a018c1ac3216045d8fa6a11888d62c6bbf8c8e8d688c105142bff",
    150: "8988cc4ddac8ffed6b23b2cd4ba9ccc4cbe4b0e2f891536690161dd498bceb98",
    151: "c04931b723f616ec5427f177bafe5f828dc93c33b70afdf82f69e591dbb9dc78",
    152: "10f858eba9a5a1d9c27d9b4e88b79b37fe89ea47362c727c9877a291f8c421ff",
    153: "593addcb1cdbfc06a2d26e40a9b66875f5870cc3b7d30ba5dc5c33148b379cbf",
    154: "76b55c352e9d80c3e1d4283d12dbafd11a145e9b70024372ccbd59b2bdcd743f",
    155: "470c70098fee8b626c308732b90859dcce3477a74206341dfb1337928b7509e9",
    156: "51010c9d74d01640ad632781a4583660ba39d47be591df51ed8147518815f72f"
}

# Convert each private key to WIF and print the result.
for index, key in private_keys.items():
    wif = private_key_to_wif(key, compressed=True)
    print(f"Index {index}: WIF -> {wif}")
