# Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
# Conversation: Bitcoin Puzzle Solution
# Conversation ID: 0361c3a1-42f4-485b-9f3a-c908e2040589
# Created: 2024-05-25T05:39:34.440770+00:00  Concepts: Bitcoin puzzles; secp256k1 arithmetic
# Export path: scripts/1332--bitcoin-puzzle-solution--0361c3a1-42f4-485b-9f3a-c908e2040589/006.py  SHA256: f302c43bb7c8cc78012ff763fad00bee04a940a8424f5ac8e07cb83623e187c6
# Calculate differences and cumulative sum for the entire data range
data_df['Diff'] = data_df['Key_Int'].diff()
data_df['Cumsum'] = data_df['Diff'].cumsum()

# Plot key differences and cumulative sum
import matplotlib.pyplot as plt

plt.figure(figsize=(12, 6))
plt.plot(data_df['Index'], data_df['Diff'], marker='o', linestyle='-', color='b', label='Key Differences')
plt.title('Key Differences Over Indices')
plt.xlabel('Index')
plt.ylabel('Difference (Hex Key)')
plt.grid(True)
plt.legend()
plt.show()

plt.figure(figsize=(12, 6))
plt.plot(data_df['Index'], data_df['Cumsum'], marker='o', linestyle='-', color='g', label='Cumulative Sum')
plt.title('Cumulative Sum of Key Differences Over Indices')
plt.xlabel('Index')
plt.ylabel('Cumulative Sum')
plt.grid(True)
plt.legend()
plt.show()
