# Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
# Conversation: Compare Hash Outputs
# Conversation ID: 6a92ac27-2f0c-83e8-9746-8912678a743b
# Created: 2026-08-29T09:53:43.960333+00:00  Concepts: Bitcoin puzzles
# Export path: scripts/2125--compare-hash-outputs--6a92ac27-2f0c-83e8-9746-8912678a743b/001.py  SHA256: a2838fb2736d97cd711dac7295e0d8c959713fd24600e30aa2f554dc5dc716d9
import hashlib

TARGET = "6bd3b27c591"

inputs = {
    "ascii_53": b"0" * 53,
    "binary_53": b"\x00" * 53,
    "ascii_52": b"0" * 52,
    "ascii_54": b"0" * 54,
}

hashes = {
    "sha256": lambda x: hashlib.sha256(x).digest(),
    "sha512": lambda x: hashlib.sha512(x).digest(),
    "sha1":   lambda x: hashlib.sha1(x).digest(),
    "sha3_256": lambda x: hashlib.sha3_256(x).digest(),
    "sha3_512": lambda x: hashlib.sha3_512(x).digest(),
}

for iname, data in inputs.items():
    for hname, fn in hashes.items():
        digest = fn(data)

        candidates = {
            "first11": digest[:11].hex(),
            "last11": digest[-11:].hex(),
            "first44": format(
                int.from_bytes(digest, "big") >> (len(digest)*8 - 44),
                "011x"
            ),
            "last44": format(
                int.from_bytes(digest, "big") & ((1 << 44) - 1),
                "011x"
            ),
        }

        for mode, value in candidates.items():
            if value.lower() == TARGET:
                print("MATCH:", iname, hname, mode)
            else:
                print(iname, hname, mode, value)
