# Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
# Conversation: Solution Verification Results
# Conversation ID: 67aea66a-c4f0-8004-9464-c9626b56b826
# Created: 2025-02-14T02:11:54.975423+00:00  Concepts: secp256k1 arithmetic
# Export path: scripts/1924--solution-verification-results--67aea66a-c4f0-8004-9464-c9626b56b826/002.py  SHA256: 60500f6e587b9a9cba3825b0755934bbb3a986aad4b67e475d31aedb9a2597ae
import hashlib
import base58

def private_key_to_wif(private_key_hex, compressed=True):
    # Remove a potential "0x" prefix and convert the hex string to bytes.
    if private_key_hex.startswith("0x"):
        private_key_hex = private_key_hex[2:]
    private_key_bytes = bytes.fromhex(private_key_hex)
    
    # For Bitcoin mainnet, prepend the version byte (0x80).
    extended_key = b'\x80' + private_key_bytes
    
    # If you are using a compressed public key, append 0x01.
    if compressed:
        extended_key += b'\x01'
    
    # Calculate the checksum: double SHA-256 and take the first 4 bytes.
    checksum = hashlib.sha256(hashlib.sha256(extended_key).digest()).digest()[:4]
    
    # Append the checksum to the extended key.
    final_key = extended_key + checksum
    
    # Base58Check encode the result.
    return base58.b58encode(final_key).decode()

# Example for index 148:
private_key_148 = "f341d75e39e4c07776587f41b4aaffdefcb239da3e3ed3e4a833053125d0ffff"
wif_148 = private_key_to_wif(private_key_148, compressed=True)
print("WIF for index 148:", wif_148)
