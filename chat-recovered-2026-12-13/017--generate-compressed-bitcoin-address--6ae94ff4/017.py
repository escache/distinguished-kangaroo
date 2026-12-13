# Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
# Conversation: Generate Compressed Bitcoin Address
# Conversation ID: 6ae94ff4-8249-4d9c-88ed-597a82918d55
# Created: 2023-08-28T00:40:08.325497+00:00  Concepts: BIP39/32/44 derivation; secp256k1 arithmetic
# Export path: scripts/0402--generate-compressed-bitcoin-address--6ae94ff4-8249-4d9c-88ed-597a82918d55/017.py  SHA256: ccacd7d8f095e2b5634a95fdf77b6deac041b1e2d74da62bb233b4d20e770938
import bitcoin
import random
import string

def private_key_to_compressed_address(private_key_hex):
    private_key_bytes = bytes.fromhex(private_key_hex)
    public_key = bitcoin.privkey_to_pubkey(private_key_bytes)
    compressed_public_key = bitcoin.compress(public_key)
    bitcoin_address = bitcoin.pubkey_to_address(compressed_public_key)
    return bitcoin_address

def generate_random_key_suffix(length):
    return ''.join(random.choices(string.hexdigits[:-6], k=length))

target_address = "13zb1hQbWVsc2S7ZTZnP2G4undNNpdh5so"
found = False

output_file = "output.txt"  # Name of the output file

with open(output_file, "w") as file:
    while not found:
        random_suffix = generate_random_key_suffix(17)
        private_key_hex = '00000000000000000000000000000000000000000000000' + random_suffix
        compressed_address = private_key_to_compressed_address(private_key_hex)
        
        output_line = f"Private Key: {private_key_hex}\nCompressed Bitcoin Address: {compressed_address}\n--------------------------\n"
        file.write(output_line)
        
        if compressed_address == target_address:
            found = True
            file.write(f"Match Found:\nPrivate Key: {private_key_hex}\nCompressed Bitcoin Address: {compressed_address}\n")
            break

print("Output written to", output_file)
