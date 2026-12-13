# Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
# Conversation: BIP-39 Mnemonic Analysis
# Conversation ID: 6a74578c-27a8-83e8-badf-e5b78ea43ebd
# Created: 2026-08-06T09:44:47.057592+00:00  Concepts: BIP39/32/44 derivation; Bitcoin puzzles
# Export path: scripts/2093--bip-39-mnemonic-analysis--6a74578c-27a8-83e8-badf-e5b78ea43ebd/086.py  SHA256: c83221910acadff40c0eea740a7ad010c5fe930dc29572dae16ac78e1af1ec61
def solve_range(low, high):

    size = high-low+1

    bits = ceil(log2(size))

    words = find_words_for_range(
        low,
        high,
        bits
    )

    for word in words:

        child_range = range_of_word(
            word,
            low,
            high,
            bits
        )

        solve_range(
            child_range.low,
            child_range.high
        )
