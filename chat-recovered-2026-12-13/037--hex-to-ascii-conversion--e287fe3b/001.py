# Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
# Conversation: Hex to ASCII conversion
# Conversation ID: e287fe3b-37a3-460b-b353-7155b4d6dcca
# Created: 2024-04-21T09:45:56.891788+00:00  Concepts: BIP39/32/44 derivation; Kangaroo/BSGS/Pollard
# Export path: scripts/1227--hex-to-ascii-conversion--e287fe3b-37a3-460b-b353-7155b4d6dcca/010.py  SHA256: bd815bc79a372aa165a5bbf5eee725a995bf8a57f7f53e94843ec5ce8da3527e
import base58

def check_bitcoin_encoded_string(encoded_string):
    try:
        decoded_bytes = base58.b58decode(encoded_string)
        decoded_hex = decoded_bytes.hex()

        # Check if the decoded data is a valid Bitcoin address
        if len(decoded_hex) == 50 and decoded_hex.startswith("00"):
            print("Valid Bitcoin Address:", encoded_string)
        # Check if the decoded data is a valid Bitcoin private key
        elif len(decoded_hex) == 64 and decoded_hex != "0000000000000000000000000000000000000000000000000000000000000000":
            print("Valid Bitcoin Private Key:", encoded_string)
        else:
            print("Invalid Bitcoin data:", encoded_string)
    except Exception as e:
        print("Error decoding:", e)

# Encoded string to check
encoded_string = 'KwgpK6VwravTrH6yCAuaRRLhs4P36CdlAttvryUZVMJZuGqjdFZSt3roegDP7mRct25cKypgSA'
check_bitcoin_encoded_string(encoded_string)
