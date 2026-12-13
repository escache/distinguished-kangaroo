# Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
# Conversation: Large File Output Analysis
# Conversation ID: 6a7cf44f-fcc8-83e8-88dc-190ecc5b631d
# Created: 2026-08-12T22:31:49.097390+00:00  Concepts: Bitcoin puzzles; C-Theory decomposition; Kangaroo/BSGS/Pollard; secp256k1 arithmetic
# Export path: scripts/2112--large-file-output-analysis--6a7cf44f-fcc8-83e8-88dc-190ecc5b631d/001.py  SHA256: b588414720d0cf5789ff077cb3a15c0f821b60a636c2ce815286135a48fb1955
#!/usr/bin/env python3
"""
Bitcoin Puzzle #140
INTEGER-POWER CANDIDATE VERIFIER

Reads:
    puzzle140_power_candidates.txt

Tests every candidate private scalar against the target
compressed secp256k1 public key.

No external Python packages required.
"""

import re
import time

# ============================================================
# SECP256K1
# ============================================================

P = 0xFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFEFFFFFC2F

N = 0xFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFEBAAEDCE6AF48A03BBFD25E8CD0364141

GX = 0x79BE667EF9DCBBAC55A06295CE870B07029BFCDB2DCE28D959F2815B16F81798
GY = 0x483ADA7726A3C4655DA4FBFC0E1108A8FD17B448A68554199C47D08FFB10D4B8

G = (GX, GY)

TARGET = (
    "031f6a332d3c5c4f2de2378c012f429cd109ba07d69690c6c701b6bb87860d6640"
)

INPUT_FILE = "puzzle140_power_candidates.txt"


# ============================================================
# FIELD / POINT OPERATIONS
# ============================================================

def inv_mod(x):
    return pow(x, P - 2, P)


def point_add(A, B):
    if A is None:
        return B

    if B is None:
        return A

    x1, y1 = A
    x2, y2 = B

    # P + (-P) = infinity
    if x1 == x2:
        if (y1 + y2) % P == 0:
            return None

        # Point doubling
        lam = (3 * x1 * x1) * inv_mod(2 * y1) % P
    else:
        lam = (y2 - y1) * inv_mod(x2 - x1) % P

    x3 = (lam * lam - x1 - x2) % P
    y3 = (lam * (x1 - x3) - y1) % P

    return (x3, y3)


def scalar_mult(k, point=G):
    """
    Double-and-add scalar multiplication.
    """
    result = None
    addend = point

    while k:
        if k & 1:
            result = point_add(result, addend)

        addend = point_add(addend, addend)
        k >>= 1

    return result


# ============================================================
# PUBLIC KEY ENCODING
# ============================================================

def compressed_pubkey(point):
    x, y = point

    prefix = "02" if (y & 1) == 0 else "03"

    return prefix + f"{x:064x}"


def uncompressed_pubkey(point):
    x, y = point

    return (
        "04"
        + f"{x:064x}"
        + f"{y:064x}"
    )


# ============================================================
# PARSE CANDIDATE FILE
# ============================================================

def parse_candidate_line(line):
    """
    Accepts common formats such as:

        123456789
        0x123456789
        e=9 R=45000 k=...
        e=9 R=45000 candidate=...
        123456789 | e=9 | R=45000

    The safest format is a line containing the candidate
    private scalar as decimal or hexadecimal.

    We attempt to extract the actual candidate scalar.
    """

    line = line.strip()

    if not line:
        return None

    if line.startswith("#"):
        return None

    # Look specifically for candidate/private-key fields.
    patterns = [
        r"(?:candidate|private[_ ]?key|privkey|k)\s*[:=]\s*(0x[0-9a-fA-F]+|\d+)",
        r"(?:scalar)\s*[:=]\s*(0x[0-9a-fA-F]+|\d+)",
    ]

    for pattern in patterns:
        m = re.search(pattern, line, re.IGNORECASE)

        if m:
            value = m.group(1)

            if value.lower().startswith("0x"):
                return int(value, 16)

            return int(value, 10)

    # Plain hexadecimal / decimal line
    if re.fullmatch(r"0x[0-9a-fA-F]+", line):
        return int(line, 16)

    if re.fullmatch(r"\d+", line):
        return int(line, 10)

    # Search for a long hex number in the line.
    m = re.search(r"0x([0-9a-fA-F]{20,})", line)

    if m:
        return int(m.group(1), 16)

    # Search for a 30+ digit decimal number.
    m = re.search(r"\b\d{30,}\b", line)

    if m:
        return int(m.group(0), 10)

    return None


# ============================================================
# VERIFY ONE CANDIDATE
# ============================================================

def verify_candidate(k):

    if not (1 <= k < N):
        return None

    point = scalar_mult(k)

    if point is None:
        return None

    compressed = compressed_pubkey(point)

    if compressed.lower() == TARGET.lower():
        return {
            "private_key": k,
            "private_hex": f"{k:064x}",
            "compressed": compressed,
            "uncompressed": uncompressed_pubkey(point),
        }

    return None


# ============================================================
# MAIN
# ============================================================

def main():

    print("=" * 70)
    print("BITCOIN PUZZLE #140")
    print("INTEGER-POWER CANDIDATE VERIFIER")
    print("=" * 70)

    print()
    print("Target:")
    print(TARGET)

    print()
    print("Input:")
    print(INPUT_FILE)

    print()
    print("Loading candidates...")

    try:
        f = open(INPUT_FILE, "r")
    except FileNotFoundError:
        print()
        print("ERROR:")
        print(f"Could not find {INPUT_FILE}")
        print()
        print("Make sure you are running this script from")
        print("the directory containing the candidate file.")
        return

    candidates = []

    with f:
        for line_number, line in enumerate(f, 1):

            k = parse_candidate_line(line)

            if k is not None:
                candidates.append((line_number, k))

    print()
    print(f"Candidates loaded: {len(candidates):,}")

    if not candidates:
        print()
        print("ERROR: No candidates could be parsed.")
        print()
        print("Show me the first 20 lines of the candidate file")
        print("so I can adapt the parser to its exact format.")
        return

    print()
    print("=" * 70)
    print("BEGINNING SECP256K1 VERIFICATION")
    print("=" * 70)

    start = time.time()

    checked = 0

    for line_number, k in candidates:

        checked += 1

        if checked % 1000 == 0:
            elapsed = time.time() - start

            rate = checked / elapsed if elapsed > 0 else 0

            print(
                f"\rChecked {checked:,}/{len(candidates):,} "
                f"({checked * 100 / len(candidates):6.2f}%) "
                f"{rate:,.1f} candidates/sec",
                end="",
                flush=True
            )

        result = verify_candidate(k)

        if result:

            print()
            print()
            print("=" * 70)
            print("!!! MATCH FOUND !!!")
            print("=" * 70)

            print()
            print(f"Candidate file line : {line_number}")
            print(f"Private key decimal : {result['private_key']}")
            print(f"Private key hex     : {result['private_hex']}")
            print()
            print("Compressed public key:")
            print(result["compressed"])
            print()
            print("Uncompressed public key:")
            print(result["uncompressed"])

            print()
            print("Target:")
            print(TARGET)

            print()
            print("=" * 70)
            print("VERIFIED SOLUTION")
            print("=" * 70)

            elapsed = time.time() - start

            print()
            print(f"Time: {elapsed:.2f} seconds")

            with open("puzzle140_MATCH.txt", "w") as out:
                out.write("BITCOIN PUZZLE #140 MATCH\n")
                out.write("=" * 60 + "\n")
                out.write(f"Private key decimal: {result['private_key']}\n")
                out.write(f"Private key hex:     {result['private_hex']}\n")
                out.write(f"Compressed pubkey:   {result['compressed']}\n")
                out.write(f"Uncompressed pubkey: {result['uncompressed']}\n")
                out.write(f"Candidate line:      {line_number}\n")

            print()
            print("Saved match to: puzzle140_MATCH.txt")

            return

    elapsed = time.time() - start

    print()
    print()
    print("=" * 70)
    print("NO MATCH")
    print("=" * 70)

    print()
    print(f"Candidates checked: {checked:,}")
    print(f"Elapsed time:       {elapsed:.2f} seconds")

    if elapsed > 0:
        print(f"Average rate:       {checked / elapsed:,.2f} candidates/sec")

    print()
    print("The integer-power hypothesis was NOT verified for")
    print("the candidates contained in the input file.")


if __name__ == "__main__":
    main()
