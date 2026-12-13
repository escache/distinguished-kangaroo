# Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
# Conversation: BIP-39 Mnemonic Analysis
# Conversation ID: 6a74578c-27a8-83e8-badf-e5b78ea43ebd
# Created: 2026-08-06T09:44:47.057592+00:00  Concepts: BIP39/32/44 derivation; Bitcoin puzzles
# Export path: scripts/2093--bip-39-mnemonic-analysis--6a74578c-27a8-83e8-badf-e5b78ea43ebd/077.py  SHA256: bf7dbdd7dfa4ff51ece37c404fed49e32211e1907c448fadba540852d07b215a
def split_range(low, high, bit_offset):

    children = []

    for word_index in range(2048):

        word_bits = format(word_index,'011b')

        child_low, child_high = \
            range_for_bits(
                low,
                high,
                bit_offset,
                word_bits
            )

        if child_low <= child_high:
            children.append(
                (
                word_index,
                child_low,
                child_high
                )
            )

    return children
