# Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
# Conversation: Solving Bitcoin Puzzle 67
# Conversation ID: 6757fc36-4e40-8004-a954-0de0dc390e83
# Created: 2024-12-10T08:30:46.465666+00:00  Concepts: Bitcoin puzzles; secp256k1 arithmetic
# Export path: scripts/1757--solving-bitcoin-puzzle-67--6757fc36-4e40-8004-a954-0de0dc390e83/004.py  SHA256: 5fa03ad89f2be9529c634451911d7351051ddfe00e664fad63c00fedfb6a3602
from bit import Key
import sys

# Puzzle #67 Address
puzzle_address = "1BY8GQbnueYofwSuFAT3USAhGjPrkxDdW9"

# Define the range of private keys to test
start_key = int("4000000000000000", 16)  # Starting point of 67-bit range
end_key = int("7FFFFFFFFFFFFFFF", 16)   # Ending point of 67-bit range

def test_key_range(start, end):
    print(f"Testing private keys in range: {hex(start)} to {hex(end)}")
    for key_int in range(start, end + 1):
        try:
            private_key_hex = hex(key_int)[2:].zfill(64)  # Convert to hex and pad to 64 characters
            key = Key.from_hex(private_key_hex)
            address = key.address
            if address == puzzle_address:
                print(f"Found matching key!")
                print(f"Private Key: {private_key_hex}")
                print(f"Bitcoin Address: {address}")
                sys.exit(0)
        except Exception as e:
            print(f"Error processing key {hex(key_int)}: {e}")
    print("No matching key found in the range.")

# Run the test
test_key_range(start_key, end_key)
