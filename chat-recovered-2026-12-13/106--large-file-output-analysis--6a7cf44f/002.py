# Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
# Conversation: Large File Output Analysis
# Conversation ID: 6a7cf44f-fcc8-83e8-88dc-190ecc5b631d
# Created: 2026-08-12T22:31:49.097390+00:00  Concepts: Bitcoin puzzles; C-Theory decomposition; Kangaroo/BSGS/Pollard; secp256k1 arithmetic
# Export path: scripts/2112--large-file-output-analysis--6a7cf44f-fcc8-83e8-88dc-190ecc5b631d/002.py  SHA256: 73813dceddac4ef5ad3c751007d15644720c97c08e10c99267cf95ef614c936c
#!/usr/bin/env python3

import time
import re

# ============================================================
# BITCOIN PUZZLE #140
# INTEGER-POWER HYPOTHESIS VERIFIER
#
# k = R^e
#
# Input:
#   puzzle140_power_candidates.txt
#
# Uses Jacobian coordinates to avoid expensive field inversions
# during scalar multiplication.
# ============================================================

P = 0xFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFEFFFFFC2F

N = 0xFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFEBAAEDCE6AF48A03BBFD25E8CD0364141

GX = 0x79BE667EF9DCBBAC55A06295CE870B07029BFCDB2DCE28D959F2815B16F81798
GY = 0x483ADA7726A3C4655DA4FBFC0E1108A8FD17B448A68554199C47D08FFB10D4B8

TARGET = "031f6a332d3c5c4f2de2378c012f429cd109ba07d69690c6c701b6bb87860d6640"

INPUT_FILE = "puzzle140_power_candidates.txt"


# ============================================================
# JACOBIAN POINT OPERATIONS
# ============================================================

def jacobian_double(Pt):
    if Pt is None:
        return None

    X1, Y1, Z1 = Pt

    if Y1 == 0:
        return None

    # secp256k1: a = 0

    S = (4 * X1 * Y1 * Y1) % P
    M = (3 * X1 * X1) % P

    X3 = (M * M - 2 * S) % P

    Y1sq = (Y1 * Y1) % P

    Y3 = (
        M * (S - X3)
        - 8 * Y1sq * Y1sq
    ) % P

    Z3 = (2 * Y1 * Z1) % P

    return (X3, Y3, Z3)


def jacobian_add(P1, P2):

    if P1 is None:
        return P2

    if P2 is None:
        return P1

    X1, Y1, Z1 = P1
    X2, Y2, Z2 = P2

    Z1Z1 = (Z1 * Z1) % P
    Z2Z2 = (Z2 * Z2) % P

    U1 = (X1 * Z2Z2) % P
    U2 = (X2 * Z1Z1) % P

    Z1_cubed = (Z1Z1 * Z1) % P
    Z2_cubed = (Z2Z2 * Z2) % P

    S1 = (Y1 * Z2_cubed) % P
    S2 = (Y2 * Z1_cubed) % P

    H = (U2 - U1) % P
    R = (S2 - S1) % P

    if H == 0:

        if R == 0:
            return jacobian_double(P1)

        return None

    HH = (H * H) % P
    HHH = (HH * H) % P

    V = (U1 * HH) % P

    X3 = (
        R * R
        - HHH
        - 2 * V
    ) % P

    Y3 = (
        R * (V - X3)
        - S1 * HHH
    ) % P

    Z3 = (
        H * Z1 * Z2
    ) % P

    return (X3, Y3, Z3)


def scalar_mult(k):

    # Start from infinity
    result = None

    # Jacobian representation of G
    addend = (GX, GY, 1)

    while k:

        if k & 1:
            result = jacobian_add(result, addend)

        addend = jacobian_double(addend)

        k >>= 1

    return result


# ============================================================
# JACOBIAN -> AFFINE
# ============================================================

def jacobian_to_affine(Pt):

    if Pt is None:
        return None

    X, Y, Z = Pt

    z_inv = pow(Z, P - 2, P)
    z_inv2 = (z_inv * z_inv) % P

    x = (X * z_inv2) % P

    z_inv3 = (z_inv2 * z_inv) % P

    y = (Y * z_inv3) % P

    return x, y


# ============================================================
# COMPRESSED PUBLIC KEY
# ============================================================

def compressed_pubkey(Pt):

    x, y = jacobian_to_affine(Pt)

    prefix = "02" if (y & 1) == 0 else "03"

    return prefix + f"{x:064x}"


# ============================================================
# PARSE CANDIDATE
# ============================================================

candidate_re = re.compile(
    r"e=(\d+)\s+"
    r"R=(\d+)\s+"
    r"R_hex=(0x[0-9a-fA-F]+)\s+"
    r"k=(0x[0-9a-fA-F]+)"
)


def parse_line(line):

    m = candidate_re.search(line)

    if not m:
        return None

    e = int(m.group(1))
    R = int(m.group(2))
    R_hex = m.group(3)
    k = int(m.group(4), 16)

    return e, R, R_hex, k


# ============================================================
# MAIN
# ============================================================

def main():

    print("=" * 72)
    print("BITCOIN PUZZLE #140")
    print("INTEGER-POWER HYPOTHESIS VERIFIER")
    print("=" * 72)

    print()
    print("Target:")
    print(TARGET)

    print()
    print("Input:")
    print(INPUT_FILE)

    print()
    print("Loading candidates...")

    candidates = []

    with open(INPUT_FILE, "r") as f:

        for line_number, line in enumerate(f, 1):

            parsed = parse_line(line)

            if parsed is None:
                continue

            e, R, R_hex, k = parsed

            candidates.append(
                (
                    line_number,
                    e,
                    R,
                    R_hex,
                    k
                )
            )

    print()
    print(f"Candidates loaded: {len(candidates):,}")

    if len(candidates) != 119502:

        print()
        print("WARNING:")
        print("Expected approximately 119,502 candidates.")
        print(f"Loaded {len(candidates):,}.")

    print()
    print("=" * 72)
    print("VERIFYING")
    print("=" * 72)

    start = time.time()

    for index, (
        line_number,
        e,
        R,
        R_hex,
        k
    ) in enumerate(candidates, 1):

        point = scalar_mult(k)

        if point is not None:

            pubkey = compressed_pubkey(point)

            if pubkey == TARGET:

                elapsed = time.time() - start

                print()
                print()
                print("=" * 72)
                print("!!! MATCH FOUND !!!")
                print("=" * 72)

                print()
                print(f"Candidate number : {index:,}")
                print(f"File line        : {line_number}")

                print()
                print(f"e                : {e}")
                print(f"R                : {R}")
                print(f"R_hex            : {R_hex}")

                print()
                print(f"k decimal       : {k}")
                print(f"k hex            : 0x{k:064x}")

                print()
                print("Compressed public key:")
                print(pubkey)

                print()
                print("Target:")
                print(TARGET)

                print()
                print(f"Elapsed          : {elapsed:.2f} seconds")

                with open("puzzle140_MATCH.txt", "w") as out:

                    out.write("BITCOIN PUZZLE #140 MATCH\n")
                    out.write("=" * 60 + "\n")
                    out.write(f"e = {e}\n")
                    out.write(f"R = {R}\n")
                    out.write(f"R_hex = {R_hex}\n")
                    out.write(f"k_decimal = {k}\n")
                    out.write(f"k_hex = 0x{k:064x}\n")
                    out.write(f"compressed_pubkey = {pubkey}\n")
                    out.write(f"target = {TARGET}\n")
                    out.write(f"candidate_number = {index}\n")
                    out.write(f"file_line = {line_number}\n")

                print()
                print("Saved:")
                print("puzzle140_MATCH.txt")

                return

        # Progress every 1,000
        if index % 1000 == 0:

            elapsed = time.time() - start

            rate = index / elapsed if elapsed else 0

            remaining = len(candidates) - index

            eta = remaining / rate if rate else 0

            print(
                f"\r"
                f"{index:7,}/{len(candidates):,}  "
                f"{index * 100 / len(candidates):6.2f}%  "
                f"{rate:8.1f} keys/sec  "
                f"ETA {eta / 60:6.1f} min",
                end="",
                flush=True
            )

    elapsed = time.time() - start

    print()
    print()
    print("=" * 72)
    print("NO MATCH")
    print("=" * 72)

    print()
    print(f"Candidates checked : {len(candidates):,}")
    print(f"Elapsed            : {elapsed:.2f} sec")

    if elapsed:
        print(
            f"Average rate       : "
            f"{len(candidates) / elapsed:.2f} candidates/sec"
        )

    print()
    print("RESULT:")
    print("No candidate in the integer-power search space")
    print("produced the Puzzle #140 target public key.")


if __name__ == "__main__":
    main()
