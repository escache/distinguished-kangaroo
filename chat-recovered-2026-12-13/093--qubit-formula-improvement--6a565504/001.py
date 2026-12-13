# Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
# Conversation: Qubit Formula Improvement
# Conversation ID: 6a565504-f83c-83e8-b5e8-b8f97628da79
# Created: 2026-07-14T15:26:36.983078+00:00  Concepts: Kangaroo/BSGS/Pollard
# Export path: scripts/2083--qubit-formula-improvement--6a565504-f83c-83e8-b5e8-b8f97628da79/001.py  SHA256: c230c5008193fbcef83a97d989d909c26a507e2bf50b3f930c9476e2d784aace
# ------------------------------------------------------------------
# Surface-code resource estimation
# Based loosely on Gidney & Ekerå (2021)
# ------------------------------------------------------------------

def estimate_code_distance(
        logical_error_target: float = 1e-15,
        physical_error_rate: float = 1e-3,
        threshold: float = 1e-2):
    """
    Estimate required surface-code distance.

    Uses

        p_L ≈ 0.1 (100 p / p_th)^((d+1)/2)

    solved approximately for d.
    """

    import math

    ratio = 100 * physical_error_rate / threshold

    if ratio >= 1:
        return None

    d = (
        2 * math.log(logical_error_target / 0.1)
        / math.log(ratio)
    ) - 1

    d = int(math.ceil(d))

    # surface code requires odd distance
    if d % 2 == 0:
        d += 1

    return max(d, 3)


def estimate_physical_qubits(
        logical_qubits,
        code_distance,
        overhead_factor=2.0):
    """
    Approximate physical qubits.

    One logical qubit roughly occupies

        2 d²

    data + measurement qubits.

    overhead_factor allows routing/factories.
    """

    return int(logical_qubits *
               2 *
               code_distance**2 *
               overhead_factor)


def print_quantum_resource_estimate(
        bit_length,
        physical_error_rate=1e-3):

    n = bit_length

    logical_standard = 2*n + 3
    logical_opt = int(1.5*n + 10)

    d = estimate_code_distance(
            logical_error_target=1e-15,
            physical_error_rate=physical_error_rate)

    if d is None:
        print("Physical error rate exceeds threshold.")
        return

    physical_standard = estimate_physical_qubits(
            logical_standard,
            d)

    physical_opt = estimate_physical_qubits(
            logical_opt,
            d)

    print("\n========== Quantum Resource Estimate ==========")
    print(f"Problem size              : {n} bits")
    print(f"Logical qubits            : {logical_standard}")
    print(f"Optimized logical qubits  : {logical_opt}")
    print(f"Surface-code distance     : d = {d}")
    print(f"Physical qubits (std)     : {physical_standard:,}")
    print(f"Physical qubits (opt)     : {physical_opt:,}")
    print(f"Physical error rate       : {physical_error_rate:.1e}")
