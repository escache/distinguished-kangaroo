# Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
# Conversation: Bitcoin Puzzle HASH160s
# Conversation ID: 6a5375dd-d22c-83e8-ab18-0e099c9b4aa4
# Created: 2026-07-12T11:09:35.302822+00:00  Concepts: Bitcoin puzzles; Kangaroo/BSGS/Pollard
# Export path: scripts/2079--bitcoin-puzzle-hash160s--6a5375dd-d22c-83e8-ab18-0e099c9b4aa4/011.py  SHA256: a0398f3d701779fadec6cfb10885ba3f23080815de83251613eef8bd8317fb35
import hashlib

ALPHABET = "123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz"

def b58decode(s):
    n = 0
    for c in s:
        n = n * 58 + ALPHABET.index(c)
    h = n.to_bytes((n.bit_length() + 7) // 8, "big")
    return b"\x00" * (len(s) - len(s.lstrip("1"))) + h

def address_to_hash160(addr):
    raw = b58decode(addr)
    payload = raw[:-4]      # remove checksum
    return payload[1:].hex() # remove version byte

addresses = open("addresses.txt").read().split()

for i, addr in enumerate(addresses, 1):
    print(f"#{i:03d} {address_to_hash160(addr)}")
