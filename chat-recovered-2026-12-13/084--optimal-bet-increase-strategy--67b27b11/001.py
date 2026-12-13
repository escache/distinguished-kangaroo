# Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
# Conversation: Optimal Bet Increase Strategy
# Conversation ID: 67b27b11-3c28-8004-94ba-5fef2a02e79f
# Created: 2025-02-16T23:56:01.445158+00:00  Concepts: secp256k1 arithmetic
# Export path: scripts/1935--optimal-bet-increase-strategy--67b27b11-3c28-8004-94ba-5fef2a02e79f/012.py  SHA256: 7a19ad53729ae02c76db4a5740d13f89ab1e582447b8a4b04888dab9df85a50e
import hashlib
import base58

def double_sha256(data):
    """Perform double SHA256 hashing on the provided data."""
    return hashlib.sha256(hashlib.sha256(data).digest()).digest()

def private_key_to_wif(private_key_hex, compressed=False):
    """
    Convert a private key (given as a hex string) to WIF (Wallet Import Format).
    
    If compressed=True, the private key is appended with 0x01.
    """
    # Convert the private key from hex to bytes
    private_key_bytes = bytes.fromhex(private_key_hex)
    
    # Prepend 0x80 (Bitcoin mainnet) to the private key bytes.
    if compressed:
        # Append 0x01 for compressed WIF.
        extended_key = b'\x80' + private_key_bytes + b'\x01'
    else:
        extended_key = b'\x80' + private_key_bytes
    
    # Compute the checksum (first 4 bytes of double SHA256)
    checksum = double_sha256(extended_key)[:4]
    
    # Append the checksum to the extended key.
    final_key = extended_key + checksum
    
    # Base58 encode the final key.
    wif = base58.b58encode(final_key)
    return wif.decode('utf-8')

if __name__ == "__main__":
    # Example private key in hex format (replace with your actual private key)
    private_key_hex = 'f341d75e39e4c07776587f41b4aaffdefcb239da3e3ed3e4a833053125d0ffff'
    
    # Generate WIF for both uncompressed and compressed keys.
    uncompressed_wif = private_key_to_wif(private_key_hex, compressed=False)
    compressed_wif   = private_key_to_wif(private_key_hex, compressed=True)
    
    # Print the results.
    print(f"Uncompressed WIF: {uncompressed_wif}")
    print(f"Compressed WIF:   {compressed_wif}")
