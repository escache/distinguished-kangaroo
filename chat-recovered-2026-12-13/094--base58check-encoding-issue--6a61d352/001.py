# Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
# Conversation: Base58Check Encoding Issue
# Conversation ID: 6a61d352-d5d8-83e8-b779-90b6679c54dd
# Created: 2026-07-23T08:39:48.066526+00:00  Concepts: Bitcoin puzzles; secp256k1 arithmetic
# Export path: scripts/2087--base58check-encoding-issue--6a61d352-d5d8-83e8-b779-90b6679c54dd/002.py  SHA256: 5960f9af89af5160af10849e2dfa6cb660ee7a57826c8a277a6a12ff5ff2423e
ALPHABET = "123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz"

def base58_encode(data: bytes) -> str:
    n = int.from_bytes(data, "big")

    chars = []

    while n:
        n, r = divmod(n, 58)
        chars.append(ALPHABET[r])

    chars.reverse()

    leading = 0
    for b in data:
        if b == 0:
            leading += 1
        else:
            break

    return "1" * leading + "".join(chars)
