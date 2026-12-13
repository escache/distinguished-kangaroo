# Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
# Conversation: Mathematical Bug and Search
# Conversation ID: 6a7c8434-a018-83e8-9d1f-38a681762737
# Created: 2026-08-12T14:33:25.679818+00:00  Concepts: Bitcoin puzzles; C-Theory decomposition; secp256k1 arithmetic
# Export path: scripts/2104--mathematical-bug-and-search--6a7c8434-a018-83e8-9d1f-38a681762737/063.py  SHA256: 96491c9dc7b8dd7c833e64db1c9d95cdd2b0f4a7bcd9e9832f152dd0cc6dae87
def pubkey_from_private_uncompressed(k: int) -> bytes:
    if not 1 <= k < N:
        raise ValueError("invalid private scalar")

    point = scalar_mult(k)

    if point is None:
        raise ValueError("point at infinity")

    x, y = point

    return (
        b"\x04"
        + x.to_bytes(32, "big")
        + y.to_bytes(32, "big")
    )


def p2pkh_from_private_uncompressed(k: int) -> str:

    pubkey = pubkey_from_private_uncompressed(k)

    sha = hashlib.sha256(pubkey).digest()

    ripe = hashlib.new(
        "ripemd160",
        sha
    ).digest()

    payload = b"\x00" + ripe

    checksum = hashlib.sha256(
        hashlib.sha256(payload).digest()
    ).digest()[:4]

    return base58_encode(payload + checksum)
