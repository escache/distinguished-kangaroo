# Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
# Conversation: Shor Algorithm Simulation Review
# Conversation ID: 6a34a1be-d0c8-83ea-b03d-da3ca9d93390
# Created: 2026-06-19T01:56:17.889348+00:00  Concepts: Kangaroo/BSGS/Pollard
# Export path: scripts/2071--shor-algorithm-simulation-review--6a34a1be-d0c8-83ea-b03d-da3ca9d93390/007.py  SHA256: d5aa1ea44061f416a2a3a9bf00ef96458d5746e34032deae2ca4eb58f4a664b0
def exact_order_via_phi(a: int, N: int, p: int, q: int) -> Optional[int]:
    """
    Exact multiplicative order using factorization of φ(N).

    Since N = p*q is generated internally, φ(N) is known:
        φ(N) = (p-1)(q-1)

    Returns the minimal positive r such that:
        a^r ≡ 1 (mod N)
    """

    if math.gcd(a, N) != 1:
        return None

    phi = (p - 1) * (q - 1)

    r = phi
    factors = sympy.factorint(phi)

    for prime in factors:
        while r % prime == 0:
            candidate = r // prime

            if pow(a, candidate, N) == 1:
                r = candidate
            else:
                break

    return r
