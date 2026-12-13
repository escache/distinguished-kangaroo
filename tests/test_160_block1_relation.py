"""Tests for the Puzzle #160 ↔ Block 1 linear relation search."""

from __future__ import annotations

import research.analysis.search_160_block1_relation as rel
from kangaroo_solver import block1, user_signature
from kangaroo_solver.secp256k1 import N, scalar_mul


def _table(bits: int = 8):
    return rel.build_gamma_table(bits)


def test_planted_relation_is_recovered():
    w = 1234567
    k = (3 * w + 77) % N  # 3·w - k + 77 ≡ 0 (mod n)
    point_w = scalar_mul(w)
    point_k = scalar_mul(k)
    table, labels = _table()

    hits, pairs = rel.search_linear_relations(
        point_w, point_k, rel.multiplier_set(4, structured=False), table, labels
    )

    assert pairs > 0
    assert any(h.alpha == 3 and h.beta == (-1) % N and h.gamma == 77 for h in hits)


def test_planted_relation_needs_giant_steps_for_large_gamma():
    w = 987654321
    gamma_offset = 3 * (1 << 8) + 5
    k = (w + gamma_offset) % N  # w - k + gamma_offset ≡ 0 (mod n)
    point_w = scalar_mul(w)
    point_k = scalar_mul(k)
    table, labels = _table(bits=8)
    multipliers = rel.multiplier_set(2, structured=False)

    shallow, _ = rel.search_linear_relations(point_w, point_k, multipliers, table, labels)
    assert not shallow

    deep, _ = rel.search_linear_relations(
        point_w, point_k, multipliers, table, labels, gamma_bits=8, deep_gamma_bits=12
    )
    assert any(h.alpha == 1 and h.beta == (-1) % N and h.gamma == gamma_offset for h in deep)


def test_verify_relation_rejects_false_relation():
    point_w = scalar_mul(11)
    point_k = scalar_mul(29)
    good = rel.Relation(1, (-1) % N, 18, "1", "-1", "18")
    bad = rel.Relation(1, (-1) % N, 17, "1", "-1", "17")

    assert rel.verify_relation(good, point_w, point_k)
    assert not rel.verify_relation(bad, point_w, point_k)


def test_signature_bindings_round_trip():
    w = 0xDEADBEEFCAFE
    d = block1.recover_signer_from_wallet(w)
    assert block1.recover_wallet_from_signer(d) == w % N

    k = 0xFEEDFACE1234
    du = user_signature.recover_signer_private_key(k)
    assert user_signature.recover_nonce_from_signer(du) == k % N


def test_named_checks_cover_all_scalar_pairs():
    point_w = rel.decompress_pubkey(block1.PUBLIC_KEY_COMPRESSED)
    point_k = rel.decompress_pubkey(user_signature.NONCE_PUBLIC_KEY)

    checks = rel.named_relation_checks(point_w, point_k)

    assert len(checks) == 6
    assert not any(check["holds"] for check in checks)


def test_report_renders_null_result():
    report = rel.SearchReport(pairs_tested=10, gamma_bits=4, grid=2, multipliers=5)
    payload = rel.build_report(report)

    assert payload["hits"] == []
    assert "No linear relation" in payload["conclusion"]
    assert "Search space" in rel.render_markdown(payload)
