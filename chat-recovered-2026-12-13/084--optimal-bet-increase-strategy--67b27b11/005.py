# Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
# Conversation: Optimal Bet Increase Strategy
# Conversation ID: 67b27b11-3c28-8004-94ba-5fef2a02e79f
# Created: 2025-02-16T23:56:01.445158+00:00  Concepts: secp256k1 arithmetic
# Export path: scripts/1935--optimal-bet-increase-strategy--67b27b11-3c28-8004-94ba-5fef2a02e79f/027.py  SHA256: 246a6f3c7a615bed4a2de45187273e02bd7e8e62d696622a22181c2cc129adef
import math

# Known endpoints (in hexadecimal)
A_hex = "1A838B13505B26867"   # a(65)
B_hex = "349B84B6431A6C4EF1"   # a(70)

# Convert hex strings to integers
A = int(A_hex, 16)
B = int(B_hex, 16)

# Compute the constant multiplier m = (B/A)^(1/5)
m = math.pow(B / A, 1/5)

print("Computed values for indices 65 to 160:")

# Loop from index 65 to 160
for n in range(65, 161):
    # Compute a(n) = A * m^(n-65)
    # We round to the nearest integer (the progression is assumed to be exact)
    an = round(A * (m ** (n - 65)))
    # Print the result as a hexadecimal string
    print(f"a({n}) = {hex(an)}")
