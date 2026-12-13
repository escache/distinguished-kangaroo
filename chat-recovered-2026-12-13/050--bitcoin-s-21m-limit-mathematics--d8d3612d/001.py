# Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
# Conversation: Bitcoin's 21M Limit Mathematics
# Conversation ID: d8d3612d-1e6a-4015-94d2-93e3568c98ba
# Created: 2024-06-02T00:11:09.436965+00:00  Concepts: Bitcoin puzzles
# Export path: scripts/1382--bitcoin-s-21m-limit-mathematics--d8d3612d-1e6a-4015-94d2-93e3568c98ba/001.py  SHA256: 5e1b3447ecaa0cc0ca8e8d2e9c777890b9e041e5af51ad6e7ce48a0a5d4d6848
import matplotlib.pyplot as plt

# Price levels
start_price = 10000
end_price = 20000

# Fibonacci retracement levels
fib_levels = [0.236, 0.382, 0.5, 0.618, 0.786]
prices = [end_price - level * (end_price - start_price) for level in fib_levels]
levels = ['23.6%', '38.2%', '50%', '61.8%', '78.6%']

# Plotting
plt.figure(figsize=(10, 6))
plt.plot([0, 1], [start_price, start_price], label='Start Price', linestyle='--', color='grey')
plt.plot([0, 1], [end_price, end_price], label='End Price', linestyle='--', color='grey')
for price, level in zip(prices, levels):
    plt.plot([0, 1], [price, price], label=f'{level} Level - {price:.2f} USD')

plt.title('Fibonacci Retracement Levels')
plt.xlabel('Time')
plt.ylabel('Price (USD)')
plt.legend()
plt.grid(True)
plt.show()
