# Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
# Conversation: Collision Chance Calculation
# Conversation ID: b72c7dc3-3ba8-4155-82ca-78fc04a81e2d
# Created: 2023-07-05T06:43:20.317584+00:00  Concepts: secp256k1 arithmetic
# Export path: scripts/0248--collision-chance-calculation--b72c7dc3-3ba8-4155-82ca-78fc04a81e2d/007.py  SHA256: 9b4847910cd64f2a50c24f62dd038e33116abd3f8c81f288eededf493048f9fd
hex_strings = [
    "0000000000000000000000000000000000000000000000000000000000000001",
    "0000000000000000000000000000000000000000000000000000000000000003",
    # Add the rest of your strings here...
]

# Convert the hexadecimal strings to integers
integers = [int(hex_string, 16) for hex_string in hex_strings]

# Define n and k
n = 256
k = 1

# Shift the integers to the right by n - (nk+1) bits
shifted_integers = [integer >> (n - (k+1)) for integer in integers]

# Find pairs of integers that have the same value
indices_dict = {}
for i, shifted_integer in enumerate(shifted_integers):
    if shifted_integer not in indices_dict:
        indices_dict[shifted_integer] = [i]
    else:
        indices_dict[shifted_integer].append(i)

# Find the values that have more than one index
collisions = [(value, indices) for value, indices in indices_dict.items() if len(indices) > 1]

# Print the collisions
for value, indices in collisions:
    print(f"Value: {value}, Indices: {indices}")
