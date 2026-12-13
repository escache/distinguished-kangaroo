# Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
# Conversation: Bitcoin Puzzle Solution
# Conversation ID: 0361c3a1-42f4-485b-9f3a-c908e2040589
# Created: 2024-05-25T05:39:34.440770+00:00  Concepts: Bitcoin puzzles; secp256k1 arithmetic
# Export path: scripts/1332--bitcoin-puzzle-solution--0361c3a1-42f4-485b-9f3a-c908e2040589/007.py  SHA256: 616e45a190ff65e61713aee798143eda5d3d68412c1330b5d981af7b9eccf251
import numpy as np
from numpy.polynomial.polynomial import Polynomial

# Fit a polynomial to the key differences
x = data_df['Index'].dropna().values
y = data_df['Diff'].dropna().values

# Fit a polynomial of degree 2 (quadratic)
p = Polynomial.fit(x, y, 2)

# Predict the next difference (for index 66)
next_index = 66
predicted_diff = p(next_index)

# Calculate the predicted 66th key
last_key = data_df['Key_Int'].iloc[-1]
predicted_66th_key = last_key + predicted_diff

predicted_66th_key_hex = hex(int(predicted_66th_key))
predicted_66th_key_hex
