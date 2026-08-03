"""Tests for the linear-generator test over the early-2009 key set."""

from __future__ import annotations

import research.analysis.search_early_key_relations as ekr
from kangaroo_solver.secp256k1 import N, scalar_mul


def _table(bits: int = 8):
    return ekr.rel.build_gamma_table(bits)


def _labelled(key: int, label: str, kind: str = "coinbase_pubkey") -> ekr.LabeledPoint:
    return ekr.LabeledPoint(label, kind, scalar_mul(key))


def test_sequential_keys_are_detected():
    # k_2 = k_1 + 9: the shape a counter-based generator leaves behind.
    points = [_labelled(0xDEADBEEF, "first"), _labelled(0xDEADBEEF + 9, "second")]
    table, labels = _table()

    hits, pairs, _, skipped = ekr.pairwise_relations(points, ekr.coefficient_values(2), table, labels)

    assert (pairs, skipped) == (1, 0)
    assert any(h.alpha == 1 and h.beta == (-1) % N and h.gamma == 9 for h in hits)


def test_doubled_key_is_detected():
    key = 0x51A0
    points = [_labelled(key, "base"), _labelled(2 * key, "doubled")]
    table, labels = _table()

    hits, _, _, _ = ekr.pairwise_relations(points, ekr.coefficient_values(2), table, labels)

    assert any(h.alpha == 2 and h.beta == (-1) % N and h.gamma == 0 for h in hits)


def test_independent_keys_report_nothing():
    points = [_labelled(0x1234567890ABCDEF, "a"), _labelled(0xFEDCBA0987654321, "b")]
    table, labels = _table()

    hits, pairs, coefficient_pairs, _ = ekr.pairwise_relations(points, ekr.coefficient_values(3), table, labels)

    assert not hits
    assert (pairs, coefficient_pairs) == (1, 36)


def test_negation_pairs_are_skipped_not_reported():
    point = scalar_mul(0xABCDEF)
    negated = (point[0], (-point[1]) % ekr.rel.P if hasattr(ekr.rel, "P") else point[1])
    points = [
        ekr.LabeledPoint("r(02)", "nonce_point", point),
        ekr.LabeledPoint("r(03)", "nonce_point", ekr.rel.scalar_mul_signed((-1) % N, point)),
    ]
    assert points[1].point[0] == points[0].point[0] == negated[0]
    table, labels = _table()

    hits, pairs, _, skipped = ekr.pairwise_relations(points, ekr.coefficient_values(2), table, labels)

    assert not hits
    assert (pairs, skipped) == (0, 1)


def test_tiny_scalar_key_is_detected():
    points = [_labelled(200, "counter_key"), _labelled(0xC0FFEE_C0FFEE_C0FFEE, "real_key")]
    table, _ = _table()

    found = ekr.tiny_scalar_checks(points, table, 8, 0)

    assert found == [{"label": "counter_key", "scalar": "200", "via": "table"}]


def test_tiny_scalar_beyond_the_table_needs_giant_steps():
    key = 5 * (1 << 8) + 17
    points = [_labelled(key, "counter_key")]
    table, _ = _table(bits=8)

    assert ekr.tiny_scalar_checks(points, table, 8, 0) == []
    assert ekr.tiny_scalar_checks(points, table, 8, 12) == [
        {"label": "counter_key", "scalar": str(key), "via": "giant_steps"}
    ]


def test_point_set_covers_coinbase_keys_and_nonces():
    points = ekr.load_points()
    labels = {p.label for p in points}
    kinds = {p.kind for p in points}

    assert "block1_coinbase_R" in labels
    assert {"coinbase_pubkey", "nonce_point", "target"} <= kinds
    assert len({p.point for p in points}) == len(points)


def test_null_report_states_the_implication():
    payload = ekr.build_payload(ekr.Report(points=2, pairs_tested=1))
    text = ekr.render_markdown(payload, "output/x.json")

    assert "independent draws" in payload["conclusion"]
    assert "hands over the signer key" in text
