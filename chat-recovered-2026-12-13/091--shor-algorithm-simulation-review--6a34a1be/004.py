# Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
# Conversation: Shor Algorithm Simulation Review
# Conversation ID: 6a34a1be-d0c8-83ea-b03d-da3ca9d93390
# Created: 2026-06-19T01:56:17.889348+00:00  Concepts: Kangaroo/BSGS/Pollard
# Export path: scripts/2071--shor-algorithm-simulation-review--6a34a1be-d0c8-83ea-b03d-da3ca9d93390/032.py  SHA256: eca7fdd82b64d99dd20befae273a5e0efdc5a4bb7b60326979e915a847e4e50a
def estimate_scaling(bits, runtimes):

    if len(bits) < 3:
        return None

    xs = bits
    ys = [math.log2(t) for t in runtimes]

    n = len(xs)

    sx = sum(xs)
    sy = sum(ys)

    sxx = sum(x*x for x in xs)
    sxy = sum(x*y for x, y in zip(xs, ys))

    slope = (
        n*sxy - sx*sy
    ) / (
        n*sxx - sx*sx
    )

    intercept = (
        sy - slope*sx
    ) / n

    return slope, intercept
