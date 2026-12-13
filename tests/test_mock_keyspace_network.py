"""Tests for the mock keyspace-delegation network."""

from __future__ import annotations

import pytest

from mock_keyspace_network import (
    DEFAULT_BITS,
    MockKeyspaceNetwork,
    _stream_keys,
)


def _run(bits: int = 14, nodes: int = 3, backend: str = "process", mode: str = "hash",
         checkers: int = 0, check_mode: str = "same",
         units: int | None = None, unit_keys: int | None = None, seconds: float = 60.0):
    net = MockKeyspaceNetwork(bits=bits, nodes=nodes, backend=backend, mode=mode,
                              checkers=checkers, check_mode=check_mode,
                              units=units, unit_keys=unit_keys, seconds=seconds)
    net.start()
    try:
        summary = net.run(live=False)
        return net, summary
    finally:
        net.stop()


@pytest.mark.parametrize("backend", ["process", "thread"])
@pytest.mark.parametrize("mode", ["ec", "hash"])
def test_small_keyspace_fully_delegated_and_covered(backend, mode):
    """Every unit on a small exhaustive space is claimed exactly once."""
    bits = 12
    net, summary = _run(bits=bits, nodes=3, backend=backend, mode=mode,
                        units=16, unit_keys=1 << (bits - 4))
    assert summary["complete"] is True
    assert summary["gen_keys"] == net.span
    cov = net.coverage()
    assert cov["ok"] is True
    assert cov["units_claimed"] == net.units
    assert cov["missing"] == [] and cov["duplicates"] == []


@pytest.mark.parametrize("check_mode", ["same", "addr"])
def test_dedicated_checker_consumes_all_generated(check_mode):
    """A dedicated checker verifies every generated unit exactly once."""
    bits = 12
    nodes = 2
    net, summary = _run(bits=bits, nodes=nodes, checkers=1, check_mode=check_mode,
                        units=8, unit_keys=1 << (bits - 3), mode="hash")
    assert summary["complete"] is True
    assert summary["gen_keys"] == net.span
    assert summary["check_keys"] == net.span, "checker must consume every generated key"
    assert len(net._check_log) == net.units


def test_work_stealing_spreads_across_nodes():
    """Many small units spread across all nodes (fast nodes pull more)."""
    bits = 16
    nodes = 4
    net, summary = _run(bits=bits, nodes=nodes, units=1024, unit_keys=32, mode="hash")
    active = [i for i, st in net.states.items() if st.units]
    assert len(active) == nodes, "every node should have pulled units"
    assert summary["complete"] is True


def test_thread_backend_completes_small_space():
    net, summary = _run(bits=13, nodes=4, backend="thread", mode="hash",
                        units=8, unit_keys=1 << 10)
    assert summary["complete"] is True
    assert summary["gen_keys"] == net.span


def test_coverage_detects_missing_unit():
    net, summary = _run(bits=12, nodes=2, units=8, unit_keys=1 << 9, mode="hash")
    assert net.coverage()["ok"] is True
    net._claim_log = [c for c in net._claim_log if c[0] != 3]
    cov = net.coverage()
    assert cov["ok"] is False
    assert 3 in cov["missing"]


def test_coverage_detects_duplicate_unit():
    net, summary = _run(bits=12, nodes=2, units=8, unit_keys=1 << 9, mode="hash")
    dup = next(c for c in net._claim_log if c[0] == 2)
    net._claim_log.append(dup)
    cov = net.coverage()
    assert cov["ok"] is False
    assert 2 in cov["duplicates"]


def test_stream_keys_ec_deterministic_and_in_range():
    a = _stream_keys(1 << 70, 5, "ec")
    b = _stream_keys(1 << 70, 5, "ec")
    assert a == b
    c = _stream_keys((1 << 70) + 1, 5, "ec")
    assert a != c


def test_stream_keys_hash_differs_by_start():
    assert _stream_keys(100, 4, "hash") != _stream_keys(101, 4, "hash")


def test_defaults_match_puzzle71_space():
    net = MockKeyspaceNetwork()
    assert net.bits == DEFAULT_BITS == 71
    assert net.lo == 1 << 70
    assert net.hi == (1 << 71) - 1
    assert net.span == 1 << 70
    assert net.exhaustive is False  # practice batches, not full sweep


def test_small_space_is_exhaustive():
    net = MockKeyspaceNetwork(bits=16)
    assert net.exhaustive is True
    assert net.unit_keys * net.units >= net.span


def test_no_checkers_means_no_check_queue():
    net = MockKeyspaceNetwork(bits=71)
    assert net.checkers == 0
    assert net._check_q is None


def test_invalid_args_rejected():
    with pytest.raises(ValueError):
        MockKeyspaceNetwork(bits=0)
    with pytest.raises(ValueError):
        MockKeyspaceNetwork(bits=300)
    with pytest.raises(ValueError):
        MockKeyspaceNetwork(nodes=0)
    with pytest.raises(ValueError):
        MockKeyspaceNetwork(backend="nope")
    with pytest.raises(ValueError):
        MockKeyspaceNetwork(mode="nope")
    with pytest.raises(ValueError):
        MockKeyspaceNetwork(checkers=-1)
