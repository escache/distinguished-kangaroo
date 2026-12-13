# Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
# Conversation: Unidentified Characters Summarized
# Conversation ID: dc59a9c3-eec6-471d-a134-0255e2d5d720
# Created: 2024-04-21T00:49:53.207307+00:00  Concepts: BIP39/32/44 derivation; secp256k1 arithmetic
# Export path: scripts/1226--unidentified-characters-summarized--dc59a9c3-eec6-471d-a134-0255e2d5d720/006.py  SHA256: cea44ea4155a5d97459057b6400abfa73b1814141048e997bacb8b13d6f278d6
def validate_wif(wif_key):
    base58_alphabet = '123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz'
    
    # Check if the key is a valid length
    if len(wif_key) != 52:
        return False

    # Check if the key starts with '5' (mainnet) or '9' (testnet)
    if wif_key[0] not in ['5', '9']:
        return False

    # Check if the key is a valid Base58 string
    for char in wif_key:
        if char not in base58_alphabet:
            return False

    return True

# Example usage
wif_key = "EmFS5rd3r5Qxhh9iqwKmM8KDXQttTy6SeR9NkU57YbuMpUxrf8aYyiMX9NKFgX8QcJcuDrVPhoCHmvYuA8EyhkEuBwa8d3crLCepsa2gdY3sCgVxx5UX1WStMQiZpfMMF78iFxSZ6QNLUsWHZF6FdbN4rNM1dNWcWnmLY3tsNpafkmpayTYrHDQL337sMvxU7pfZgZNBR4Sm56nkzL9agoiKirLh73ftghu6JhhymViHsabNrdVj3WKCvppb8nr6zCWttdkG1V7ZN5WishVQNrehMp9AL6emWE4JAWjUGdGsHGaPtnncwDu7yLHui7oCPXNn3fcn2Mx6ZCSm3LiyVirfqtRw99TpMpna5wwvzZEnYwSCaKFA4W6ykU14RSw3xFg5h1wqSDkpYQcMeW3eKYfYUtrckAY7BGJ7v5yGKJgpBnq5zGYvaUqEijotTYrfoXmB3b9XqhCMsfxBDB3fLxEac2NXw1MkXNgKxRUUhuTr72s6m5VGGANwNhyG7UwDAV9ZCguC3hBQiK3phqwQ7EQFYLKrdPpucVda1CoHshNU2Y1U8Kt755pesiPtAgYN4FEx3di1y5hhbr3q9MmcPei19QhrvPpRe7qJ"

if validate_wif(wif_key):
    print("Valid WIF key")
else:
    print("Invalid WIF key")
