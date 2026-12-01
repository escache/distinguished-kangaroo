"""Check a necessary low-bit condition for direct consecutive affine PRNG outputs.

Run from repository root: python3 -m research.analysis.affine_lowbits_check_20261019
"""

from kangaroo_solver.puzzle_db import load_puzzles


def main():
    keys = {p.number: int(p.private_key, 16) for p in load_puzzles() if p.private_key}
    modulus = 256
    values = [keys[n] % modulus for n in (9, 10, 11, 12)]
    fits = []
    for a in range(modulus):
        c = (values[1] - a * values[0]) % modulus
        if (a * values[1] + c) % modulus == values[2]:
            fits.append((a, c, (a * values[2] + c) % modulus))
    assert values == [211, 2, 131, 123]
    assert fits == [(79, 229, 82)]
    assert fits[0][2] != values[3]
    print("N=9..12 low bytes:", values)
    print("Only affine fit to first three: a=79, c=229; predicts N=12 byte 82, observed 123")
    print("Direct consecutive affine recurrence modulo 256: refuted")


if __name__ == "__main__":
    main()
