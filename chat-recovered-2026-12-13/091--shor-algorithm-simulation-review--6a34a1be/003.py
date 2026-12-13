# Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
# Conversation: Shor Algorithm Simulation Review
# Conversation ID: 6a34a1be-d0c8-83ea-b03d-da3ca9d93390
# Created: 2026-06-19T01:56:17.889348+00:00  Concepts: Kangaroo/BSGS/Pollard
# Export path: scripts/2071--shor-algorithm-simulation-review--6a34a1be-d0c8-83ea-b03d-da3ca9d93390/026.py  SHA256: 3c1f9ca3aa0926829e7feae40682f57368c6596ca1fb71a8e1baa862909fdfbb
def wilson_interval(successes: int,
                    n: int,
                    z: float = 1.96):

    if n == 0:
        return (0.0, 0.0)

    p = successes / n

    denom = 1 + z*z/n

    centre = (
        p + z*z/(2*n)
    ) / denom

    margin = (
        z * math.sqrt(
            p*(1-p)/n +
            z*z/(4*n*n)
        )
    ) / denom

    return (
        max(0.0, centre-margin),
        min(1.0, centre+margin)
    )
