# Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
# Conversation: Hex to ASCII conversion
# Conversation ID: e287fe3b-37a3-460b-b353-7155b4d6dcca
# Created: 2024-04-21T09:45:56.891788+00:00  Concepts: BIP39/32/44 derivation; Kangaroo/BSGS/Pollard
# Export path: scripts/1227--hex-to-ascii-conversion--e287fe3b-37a3-460b-b353-7155b4d6dcca/012.py  SHA256: 4ce64cc9824cc2df8bf51df81266d6ff59f711de9ff2168bd5a5a72103a92f75
def decode_hex_string(hex_string):
    try:
        return bytes.fromhex(hex_string)
    except ValueError:
        print(f"Error decoding: Invalid hexadecimal string: {hex_string}")
        return None

def is_valid_private_key(private_key_bytes):
    if len(private_key_bytes) != 32:
        print("Invalid private key length. Should be 32 bytes.")
        return False
    # Add additional checks for private key validity if needed
    return True

# Example hexadecimal strings
hex_strings = [
    '0fd00de19f82f204bfe4681b162ee6427d261ba5996066',
    '0b3022790ba7939e0cbe61547af30702c7c9be29623edc3ff13904e83e9407'
]

for hex_string in hex_strings:
    private_key_bytes = decode_hex_string(hex_string)
    if private_key_bytes is not None:
        if is_valid_private_key(private_key_bytes):
            print(f"Decoded private key: {private_key_bytes.hex()}")
        else:
            print(f"Decoded invalid private key: {private_key_bytes.hex()}")
