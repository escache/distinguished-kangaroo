from benchmarks.shor_backend_matrix import run_matrix


def test_backend_matrix_uses_consistent_inputs_and_orders():
    rows = run_matrix([8], repetitions=2, seed=3)
    assert rows
    assert {row.bits for row in rows} == {8}
    assert len({(row.n, row.base, row.order) for row in rows}) == 1
    assert all(row.median_s >= 0 for row in rows)
