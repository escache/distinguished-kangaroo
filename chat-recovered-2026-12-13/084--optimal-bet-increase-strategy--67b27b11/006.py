# Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
# Conversation: Optimal Bet Increase Strategy
# Conversation ID: 67b27b11-3c28-8004-94ba-5fef2a02e79f
# Created: 2025-02-16T23:56:01.445158+00:00  Concepts: secp256k1 arithmetic
# Export path: scripts/1935--optimal-bet-increase-strategy--67b27b11-3c28-8004-94ba-5fef2a02e79f/029.py  SHA256: 7a13e8c5c1ceaf86d6f1bbe8a92a8e19096a33d0fc0ce58faab86c7ae625238c
from decimal import Decimal, getcontext

# Increase precision sufficiently to handle large exponents
getcontext().prec = 500

def hex_padded(n, length=64):
    """Return the hexadecimal representation of integer n padded with zeros to 'length' characters."""
    s = format(n, 'X')  # Uppercase hex without 0x
    return s.zfill(length)

# Given endpoints as hexadecimal strings
a65_hex = "1A838B13505B26867"
a70_hex = "349B84B6431A6C4EF1"

# Convert endpoints to Decimal for high-precision arithmetic
A = Decimal(int(a65_hex, 16))
B = Decimal(int(a70_hex, 16))

# The progression is defined by a(n) = A * m^(n-65)
# and a(70) = A * m^5, so m^5 = B / A, hence:
m = (B / A) ** (Decimal(1) / Decimal(5))

print("Sequence values (indices 65 to 160) as 64-character padded hex strings:")
for n in range(65, 161):
    # Compute a(n) = A * m^(n-65)
    exponent = Decimal(n - 65)
    an = A * (m ** exponent)
    # Round to nearest integer (since the progression is assumed exact)
    an_int = int(an.to_integral_value(rounding="ROUND_HALF_UP"))
    # Convert to a padded hex string (64 characters)
    an_hex = hex_padded(an_int, 64)
    print(f"a({n}) = {an_hex}")
