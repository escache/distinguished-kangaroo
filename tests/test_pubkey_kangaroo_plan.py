from pathlib import Path

from kangaroo_solver.ctheory import decompose_full
from kangaroo_solver.pubkey_kangaroo_plan import (
    holdout_contains_key,
    kangaroo_ops_width,
    ninth_root,
    plan_pubkey_kangaroo,
    r2_to_key_interval,
)
from kangaroo_solver.puzzle_db import get_puzzle


def test_ninth_root_matches_decomposed_r2():
    p = get_puzzle(135)
    k = int(p.private_key, 16)
    assert ninth_root(k) == decompose_full(k).r2


def test_r2_interval_covers_known_key():
    p = get_puzzle(135)
    k = int(p.private_key, 16)
    r2 = decompose_full(k).r2
    lo, hi = r2_to_key_interval(r2, r2, p)
    assert lo <= k <= hi


def test_jobs_partition_the_puzzle_range():
    p = get_puzzle(140)
    plan = plan_pubkey_kangaroo(p, pct=0.005)
    jobs = plan["jobs"]
    assert jobs[0]["name"] == "probe"
    covered = []
    for job in jobs:
        covered.append((job["k_lo"], job["k_hi"]))
    covered.sort()
    assert covered[0][0] == p.range_min
    assert covered[-1][1] == p.range_max
    for a, b in zip(covered, covered[1:]):
        assert a[1] + 1 == b[0]
    assert plan["exhaust_ops_vs_full"] > 1.0
    assert jobs[0]["ops_vs_full"] < 1.0
    assert kangaroo_ops_width(p.range_max - p.range_min + 1) == plan["full_ops"]


def test_holdout_135_probe_contains_key(tmp_path: Path):
    h = holdout_contains_key(135, pct=0.005)
    assert h["key_in_probe"] is True
    assert h["probe_ops_vs_full"] < 0.5
