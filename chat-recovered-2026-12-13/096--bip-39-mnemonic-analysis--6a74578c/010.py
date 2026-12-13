# Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
# Conversation: BIP-39 Mnemonic Analysis
# Conversation ID: 6a74578c-27a8-83e8-badf-e5b78ea43ebd
# Created: 2026-08-06T09:44:47.057592+00:00  Concepts: BIP39/32/44 derivation; Bitcoin puzzles
# Export path: scripts/2093--bip-39-mnemonic-analysis--6a74578c-27a8-83e8-badf-e5b78ea43ebd/127.py  SHA256: 954c4c8053b1f99d2f20cd06a279774d1a6c7b16a6197cbd6093deadc1bd0d69
def expand(node):

    width = effective_bits(node.low,node.high)

    reference = solved_puzzles[width]

    next_words = recommend_words(
        reference,
        node.low,
        node.high
    )

    for word in next_words:

        child = reduce_range(
            node,
            word
        )

        expand(child)
