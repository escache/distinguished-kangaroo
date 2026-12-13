#!/usr/bin/env python3
"""Mock practice keyspace-delegation network for the 71-bit puzzle keyspace.

Purpose: benchmark and practice delegating key *generation* (and optional
*checking*) from one coordinator to N generator nodes (processes or threads),
where each node acts as an independent key generator streaming secp256k1
points.  A dedicated checker tier answers the design question:

    generate & check  (pipeline, checker keeps up)   vs
    generate > check  (checker is the bottleneck)

Delegation model (fast pull-based work stealing)
------------------------------------------------
- The coordinator defines UNITS: ``units`` work units, each ``unit_keys``
  keys long.
  * Small bitspaces (e.g. ``--bits 16``): units are a contiguous exact
    partition of the space, so a full run generates EVERY key and the
    coverage self-check verifies the space is covered with no gaps or
    duplicates.
  * The real 71-bit space (default): units are bounded practice batches
    (default 8,192 keys each) evenly spaced across [2^70, 2^71); a run
    exercises delegation/load-balancing without needing 2^70 generations.
- Generators PULL the next unit index from one shared counter
  (``multiprocessing.Value`` + ``Lock``, identical for process and thread
  backends).  The coordinator never pushes assignments, so the fastest node
  pulls more units and the total tracks the aggregate, not the slowest node.
- A shared start gate makes every node wait until all nodes are alive before
  any pulls — no start starvation.
- Optional dedicated CHECKERS: each generated unit is pushed onto a shared
  check queue; checker nodes pop units and run check pseudo-work.  The
  coordinator measures gen rate vs check rate and whether the checker kept
  up (kept_up = check completed without lagging generation).

Backends
--------
- ``process`` — each node is its own process (true parallelism, no GIL):
  the realistic backend for CPU-bound EC streaming.
- ``thread``  — each node is a thread (cheap, but GIL-bound): useful to
  demonstrate WHY processes win on CPU-bound work.

Pseudo-work
-----------
- ``--mode ec``  — real key generation: each unit seeds one `k·G` scalar
  multiply at the unit start, then streams `+G` increments (the fast path,
  ~60k keys/s/core measured). No addresses are derived; this is a MOCK.
- ``--mode hash`` — hash-only loop (~550k keys/s/core): practice the
  delegation mechanics at maximum rate, no EC.
- ``--check-mode`` — how checkers verify (when ``--checkers > 0``):
  * ``same``  — checker runs the same pseudo-work as the generator
    (equal speed, ideal checker).
  * ``addr``  — checker runs a real address-style fold
    (sha256+ripemd160 per key, like hash160 derivation): measurably
    SLOWER than the hash loop, so gen > check and the checker lags.

What this answers (run it)
--------------------------
  python3 mock_keyspace_network.py --nodes 2 --checkers 1 --mode hash --check-mode same --show
  python3 mock_keyspace_network.py --nodes 2 --checkers 1 --mode hash --check-mode addr --show

Coverage self-check (``--show``)
--------------------------------
Exact, independent of pseudo-work: after the run the coordinator verifies
every defined unit was claimed exactly once by a generator (no misses, no
double-claims), and reports whether the space was exhaustively tiled.

IMPORTANT: this is a MOCK practice network for delegation mechanics. It is
NOT a #71 solver: puzzle #71 has no pubkey and blind address scan is the
only real path; nothing here derives addresses or targets a real key.

Examples
--------
Live 4-node demo, 71-bit keyspace, hash mode:

    python3 mock_keyspace_network.py --nodes 4 --mode hash --seconds 5

Real-EC practice on the 71-bit space (slower but real key generation):

    python3 mock_keyspace_network.py --nodes 4 --mode ec --seconds 8

Small space, full completion + strict coverage check:

    python3 mock_keyspace_network.py --nodes 4 --bits 16 --mode hash --show

Generator + dedicated checker, equal-speed check (sanity):

    python3 mock_keyspace_network.py --nodes 2 --checkers 1 --mode hash \
        --check-mode same --bits 16 --show

Generator + dedicated checker, address-style (slower) check (bottleneck):

    python3 mock_keyspace_network.py --nodes 2 --checkers 2 --mode hash \
        --check-mode addr --bits 16 --show

Scaling benchmark (process vs thread):

    python3 mock_keyspace_network.py --nodes 1 --mode hash --bench --seconds 3
    python3 mock_keyspace_network.py --nodes 8 --mode hash --bench --seconds 3

Exit codes: 0 = clean run, 2 = CLI usage error, 130 = interrupted.
"""
from __future__ import annotations

import argparse
import hashlib
import math
import queue
import sys
import threading
import time
from dataclasses import dataclass, field
from multiprocessing import Lock, Process, Queue, Value
from typing import Any

from kangaroo_solver import secp256k1 as _secp
from kangaroo_solver.fast_ec import scalar_mul as _fast_scalar_mul

# Puzzle #71 keyspace by default: [2^70, 2^71).
DEFAULT_BITS = 71

# Practice unit size for large spaces (real 71-bit space is not exhaustible).
DEFAULT_UNIT_KEYS = 8192

KANGAROO = _secp.G


# ---------------------------------------------------------------------------
# helpers
# ---------------------------------------------------------------------------

def _partition(lo: int, span: int, units: int) -> list[int]:
    """Exact contiguous partition of [lo, lo+span) into `units` unit starts."""
    uk, rem = divmod(span, units)
    starts: list[int] = []
    pos = 0
    for i in range(units):
        starts.append(lo + pos)
        pos += uk + (1 if i < rem else 0)
    return starts


def _unit_sizes(span: int, units: int, unit_keys: int) -> list[int]:
    """Per-unit key counts: exact partition when exhaustive, fixed otherwise."""
    if span <= units * unit_keys:
        uk, rem = divmod(span, units)
        return [uk + (1 if i < rem else 0) for i in range(units)]
    return [unit_keys] * units


# ---------------------------------------------------------------------------
# worker (runs in a process or thread)
# ---------------------------------------------------------------------------

def _stream_keys(cstart: int, csize: int, mode: str) -> int:
    """Generate `csize` keys starting at `cstart`; return an XOR-fold.

    ``ec``: real incremental secp256k1 (one scalar-mul seed, then +G per key).
    ``hash``: sha256-over-counter loop (no EC).
    """
    acc = 0
    if mode == "ec":
        point = _fast_scalar_mul(cstart)
        for _ in range(csize):
            acc ^= point[0] & 0xFFFF
            point = _secp.point_add(point, KANGAROO)
    else:
        h = hashlib.sha256()
        k = cstart
        for _ in range(csize):
            h.update(str(k).encode("ascii"))
            acc ^= h.digest()[0]
            k += 1
    return acc


def _check_keys(cstart: int, csize: int, mode: str) -> int:
    """Verify `csize` keys; return an XOR-fold of the check result.

    ``same`` — same cost as the generator pseudo-work (ideal checker).
    ``addr`` — address-style fold: sha256+ripemd160 per key (real hashing
    cost, slower than the hash loop) — the checker becomes the bottleneck.
    """
    acc = 0
    if mode == "same":
        acc = _stream_keys(cstart, csize, "hash")
    else:  # addr
        h160 = hashlib.new("ripemd160")
        for k in range(cstart, cstart + csize):
            kh = hashlib.sha256(str(k).encode("ascii")).digest()
            h160.update(kh)
            acc ^= kh[0]
        # touch the fold so the loop isn't dead-code-eliminated
        acc ^= h160.digest()[0]
    return acc


def _worker_gen(
    *,
    node_id: int,
    unit_starts: list[int],
    unit_sizes: list[int],
    mode: str,
    out_q: Queue,
    check_q: Queue | None,
    idx: Any,
    lock: Any,
    done: Any,
    start_gate: Any,
    alive: Any,
    alive_lock: Any,
) -> None:
    """Generator node: pull unit indexes until exhausted (or done)."""
    with alive_lock:
        alive.value += 1
    while not start_gate.value:
        time.sleep(0.001)
    keys_done = 0
    t0 = time.perf_counter()
    BATCH = 64
    pending: list[tuple[int, int, int]] = []
    while not done.value:
        with lock:
            i = idx.value
            if i >= len(unit_starts):
                break
            idx.value = i + 1
        cstart = unit_starts[i]
        csize = unit_sizes[i]
        _stream_keys(cstart, csize, mode)
        keys_done += csize
        pending.append((i, cstart, csize))
        if check_q is not None:
            check_q.put((cstart, csize))
        if len(pending) >= BATCH:
            out_q.put(("units", node_id, pending, keys_done,
                       keys_done / max(1e-9, time.perf_counter() - t0)))
            pending = []
    if pending:
        out_q.put(("units", node_id, pending, keys_done,
                   keys_done / max(1e-9, time.perf_counter() - t0)))
    out_q.put(("done", node_id, keys_done, max(1e-9, time.perf_counter() - t0)))


def _worker_check(
    *,
    node_id: int,
    check_mode: str,
    out_q: Queue,
    check_q: Queue,
    done: Any,
    start_gate: Any,
    gen_exhausted: Any,
    alive: Any,
    alive_lock: Any,
) -> None:
    """Checker node: pop units from the check queue and verify them."""
    with alive_lock:
        alive.value += 1
    while not start_gate.value:
        time.sleep(0.001)
    keys_done = 0
    t0 = time.perf_counter()
    BATCH = 64
    pending: list[tuple[int, int]] = []
    while not done.value:
        try:
            cstart, csize = check_q.get(timeout=0.2)
        except queue.Empty:
            if gen_exhausted.value and check_q.empty():
                break
            continue
        _check_keys(cstart, csize, check_mode)
        keys_done += csize
        pending.append((cstart, csize))
        if len(pending) >= BATCH:
            out_q.put(("cunits", node_id, pending, keys_done,
                       keys_done / max(1e-9, time.perf_counter() - t0)))
            pending = []
    if pending:
        out_q.put(("cunits", node_id, pending, keys_done,
                   keys_done / max(1e-9, time.perf_counter() - t0)))
    out_q.put(("cdone", node_id, keys_done, max(1e-9, time.perf_counter() - t0)))


class NodeProcess(Process):
    """A node (generator or checker) running in its own process."""

    def __init__(self, *args: Any, **kw: Any):
        # node_id and role travel via kw; never touch multiprocessing.Process.
        self._nid = kw.pop("node_id", None)
        self._role = kw.pop("role", "gen")
        self._kw = kw
        super().__init__()

    def run(self) -> None:
        kw = dict(self._kw)
        kw["node_id"] = self._nid
        if self._role == "gen":
            _worker_gen(**kw)
        else:
            _worker_check(**kw)


@dataclass
class NodeState:
    """Coordinator-side live view of one node."""
    id: int
    role: str
    keys_done: int = 0
    secs: float = 0.0
    rate: float = 0.0
    status: str = "working"
    units: list[tuple[int, int]] = field(default_factory=list)  # (unit_id, cstart)

    @property
    def finished(self) -> bool:
        return self.status == "done"


# ---------------------------------------------------------------------------
# coordinator
# ---------------------------------------------------------------------------

class MockKeyspaceNetwork:
    """Delegates key generation (and optional checking) of a keyspace."""

    def __init__(
        self,
        *,
        bits: int = DEFAULT_BITS,
        nodes: int = 4,
        backend: str = "process",
        mode: str = "ec",
        checkers: int = 0,
        check_mode: str = "same",
        units: int | None = None,
        unit_keys: int | None = None,
        seconds: float = 60.0,
    ):
        if bits < 2 or bits > 256:
            raise ValueError(f"bits must be in [2, 256], got {bits}")
        if nodes < 1:
            raise ValueError("nodes must be >= 1")
        if checkers < 0:
            raise ValueError("checkers must be >= 0")
        if backend not in ("process", "thread"):
            raise ValueError("backend must be 'process' or 'thread'")
        if mode not in ("ec", "hash"):
            raise ValueError("mode must be 'ec' or 'hash'")
        if check_mode not in ("same", "addr"):
            raise ValueError("check_mode must be 'same' or 'addr'")
        self.bits = bits
        self.lo = 1 << (bits - 1)
        self.hi = (1 << bits) - 1
        self.span = self.hi - self.lo + 1
        self.nodes = nodes
        self.backend = backend
        self.mode = mode
        self.checkers = checkers
        self.check_mode = check_mode
        self.units = units or max(2 * nodes, 8)
        if unit_keys is None:
            if self.span <= self.units * DEFAULT_UNIT_KEYS:
                self.unit_keys = math.ceil(self.span / self.units)
            else:
                self.unit_keys = DEFAULT_UNIT_KEYS
        else:
            self.unit_keys = unit_keys
        self.unit_starts = _partition(self.lo, self.span, self.units)
        self.unit_sizes = _unit_sizes(self.span, self.units, self.unit_keys)
        self.exhaustive = self.span <= self.units * self.unit_keys
        self.seconds = seconds
        self.start_time = 0.0
        self.states: dict[int, NodeState] = {}
        self._idx: Value | None = None
        self._lock: Lock | None = None
        self._done: Value | None = None
        self._start_gate: Value | None = None
        self._gen_exhausted: Value | None = None
        self._alive: Value | None = None
        self._alive_lock: Lock | None = None
        self._out_q: Queue | None = None
        self._check_q: Queue | None = None
        self._procs: list[Process] = []
        self._threads: list[threading.Thread] = []
        self._drain_thread: threading.Thread | None = None
        self._claim_log: list[tuple[int, int, int]] = []  # (unit_id, cstart, csize)
        self._check_log: list[tuple[int, int]] = []  # (cstart, csize)

    # -- lifecycle ---------------------------------------------------------
    def _spawn_gen(self, node_id: int) -> None:
        kw = dict(node_id=node_id, role="gen", unit_starts=self.unit_starts,
                  unit_sizes=self.unit_sizes, mode=self.mode,
                  out_q=self._out_q, check_q=self._check_q, idx=self._idx,
                  lock=self._lock, done=self._done, start_gate=self._start_gate,
                  alive=self._alive, alive_lock=self._alive_lock)
        if self.backend == "process":
            p = NodeProcess(**kw)
            self._procs.append(p)
            p.start()
        else:
            kws = dict(kw)
            kws.pop("role", None)
            t = threading.Thread(target=_worker_gen, kwargs=kws, daemon=True)
            self._threads.append(t)
            t.start()

    def _spawn_check(self, node_id: int) -> None:
        kw = dict(node_id=node_id, role="check", check_mode=self.check_mode,
                  out_q=self._out_q, check_q=self._check_q, done=self._done,
                  start_gate=self._start_gate, gen_exhausted=self._gen_exhausted,
                  alive=self._alive, alive_lock=self._alive_lock)
        if self.backend == "process":
            p = NodeProcess(**kw)
            self._procs.append(p)
            p.start()
        else:
            kws = dict(kw)
            kws.pop("role", None)
            t = threading.Thread(target=_worker_check, kwargs=kws, daemon=True)
            self._threads.append(t)
            t.start()

    def start(self) -> "MockKeyspaceNetwork":
        self.start_time = time.perf_counter()
        self._idx = Value("l", 0)
        self._lock = Lock()
        self._done = Value("b", 0)
        self._start_gate = Value("b", 0)
        self._gen_exhausted = Value("b", 0)
        self._alive = Value("l", 0)
        self._alive_lock = Lock()
        self._out_q = Queue() if self.backend == "process" else queue.Queue()
        self._check_q = Queue() if (self.backend == "process" and self.checkers) else None
        if self.checkers and self.backend == "thread":
            self._check_q = queue.Queue()
        for i in range(self.nodes):
            self.states[i] = NodeState(id=i, role="gen")
            self._spawn_gen(i)
        for j in range(self.checkers):
            nid = self.nodes + j
            self.states[nid] = NodeState(id=nid, role="check")
            self._spawn_check(nid)
        # Open the gate only once every node has reported itself alive, so a
        # late-starting worker cannot miss all of the work (start starvation).
        target = self.nodes + self.checkers
        waited = 0.0
        while self._alive.value < target and waited < 10.0:
            time.sleep(0.01)
            waited += 0.01
        if self._start_gate is not None:
            self._start_gate.value = 1
        self._drain_thread = threading.Thread(target=self._drain, daemon=True)
        self._drain_thread.start()
        return self

    def _drain(self) -> None:
        while True:
            try:
                msg = self._out_q.get(timeout=0.25)
            except queue.Empty:
                # Release dedicated checkers as soon as generation is fully
                # done: they only stop once gen_exhausted is set, and the run
                # loop cannot observe completion while they are still gated.
                if self._gen_done() and not self._gen_exhausted.value:
                    self._gen_exhausted.value = 1
                if self._gen_done() and (
                        not self.checkers or self._check_done()
                ) and self._out_q.empty():
                    return
                continue
            kind = msg[0]
            if kind == "units":
                _, node_id, batch, keys_done, rate = msg
                st = self.states[node_id]
                st.keys_done = keys_done
                st.rate = rate
                st.status = "working"
                for unit_id, cstart, csize in batch:
                    st.units.append((unit_id, cstart))
                    self._claim_log.append((unit_id, cstart, csize))
            elif kind == "done":
                _, node_id, keys_done, secs = msg
                st = self.states[node_id]
                st.keys_done = keys_done
                st.secs = secs
                st.rate = keys_done / max(1e-9, secs)
                st.status = "done"
            elif kind == "cunits":
                _, node_id, batch, keys_done, rate = msg
                st = self.states[node_id]
                st.keys_done = keys_done
                st.rate = rate
                st.status = "working"
                self._check_log.extend(batch)
            elif kind == "cdone":
                _, node_id, keys_done, secs = msg
                st = self.states[node_id]
                st.keys_done = keys_done
                st.secs = secs
                st.rate = keys_done / max(1e-9, secs)
                st.status = "done"
        # unreachable

    def _gen_done(self) -> bool:
        return len(self._claim_log) >= self.units or all(
            st.status == "done" for st in self.states.values() if st.role == "gen"
        )

    def _check_done(self) -> bool:
        if not self.checkers:
            return True
        return len(self._check_log) >= self.units or all(
            st.status == "done" for st in self.states.values() if st.role == "check"
        )

    def _all_done(self) -> bool:
        return self._gen_done() and self._check_done()

    def _live_gauge(self) -> str:
        parts = ",".join(
            f"n{i}:{st.keys_done:,}@{st.rate:,.0f}/s"
            for i, st in sorted(self.states.items())
        )
        return f"[+{time.perf_counter() - self.start_time:6.1f}s] {parts}"

    def run(self, *, live: bool = True) -> dict:
        """Run until all units are delegated (and checked) or the timer expires."""
        deadline = time.perf_counter() + self.seconds
        while True:
            if live:
                sys.stdout.write("\r" + self._live_gauge())
                sys.stdout.flush()
                time.sleep(0.5)
            else:
                time.sleep(0.05)
            if time.perf_counter() >= deadline:
                break
            if self._all_done():
                break
        if live:
            sys.stdout.write("\r" + " " * 120 + "\r")
            sys.stdout.flush()
        # The deadline can fire while the checker tier is still gated on
        # gen_exhausted; release it so the final drain can finish the run.
        if self._gen_exhausted is not None:
            self._gen_exhausted.value = 1
        if self._drain_thread is not None and self._drain_thread.is_alive():
            # Bounded final drain: let the drain thread digest the last
            # messages so summary() sees a consistent completion state.
            end = time.perf_counter() + 5.0
            while time.perf_counter() < end and not self._all_done():
                time.sleep(0.02)
            self._drain_thread.join(timeout=0.5)
        return self.summary()

    def stop(self) -> None:
        if self._done is not None:
            self._done.value = 1
        for p in self._procs:
            p.terminate()
        for p in self._procs:
            p.join(timeout=2.0)
        for t in self._threads:
            if t.is_alive():
                t.join(timeout=0.5)

    # -- reporting ---------------------------------------------------------
    def summary(self) -> dict:
        wall = max(1e-9, time.perf_counter() - self.start_time)
        gen_keys = sum(st.keys_done for st in self.states.values() if st.role == "gen")
        check_keys = sum(st.keys_done for st in self.states.values() if st.role == "check")
        gen_secs = max(1e-9, wall)
        check_secs = max(1e-9, wall)
        gen_rate = gen_keys / gen_secs
        check_rate = check_keys / check_secs if self.checkers else None
        # did checkers keep up? check completed without being the tail
        kept_up = bool(self.checkers) and self._check_done() and (
            check_rate is None or check_rate >= gen_rate * 0.9
        )
        return {
            "bits": self.bits,
            "lo": self.lo,
            "hi": self.hi,
            "backend": self.backend,
            "mode": self.mode,
            "nodes": self.nodes,
            "checkers": self.checkers,
            "check_mode": self.check_mode,
            "units": self.units,
            "unit_keys": self.unit_keys,
            "exhaustive": self.exhaustive,
            "gen_keys": gen_keys,
            "check_keys": check_keys,
            "wall_secs": wall,
            "gen_rate": gen_rate,
            "check_rate": check_rate,
            "complete": self._all_done(),
            "checker_kept_up": kept_up,
            "per_node": {
                i: {
                    "role": st.role,
                    "keys": st.keys_done,
                    "rate": st.rate,
                    "secs": st.secs,
                    "status": st.status,
                    "units": len(st.units),
                }
                for i, st in self.states.items()
            },
        }

    def coverage(self) -> dict:
        """Every defined unit claimed exactly once by a generator."""
        claimed_ids = [u for u, _c, _s in self._claim_log]
        seen: dict[int, int] = {}
        for uid in claimed_ids:
            seen[uid] = seen.get(uid, 0) + 1
        expected = set(range(self.units))
        missing = sorted(expected - set(seen))
        dupes = sorted(u for u, c in seen.items() if c > 1)
        ok = not missing and not dupes
        return {
            "ok": ok,
            "units_claimed": len(seen),
            "units_total": self.units,
            "missing": missing[:8],
            "duplicates": dupes[:8],
            "exhaustive": self.exhaustive,
            "complete": self._all_done(),
        }

    def demo_table(self) -> str:
        gen_keys = sum(st.keys_done for st in self.states.values() if st.role == "gen")
        check_keys = sum(st.keys_done for st in self.states.values() if st.role == "check")
        lines = [
            f"Mock {self.bits}-bit keyspace delegation  "
            f"[{self.backend} x {self.nodes} gen + {self.checkers} check "
            f"nodes, mode={self.mode}, check={self.check_mode}]",
            f"  lo        : {self.lo:#x}",
            f"  hi        : {self.hi:#x}",
            f"  span      : {self.span:,} keys ({math.log2(self.span):.1f} bits)",
            f"  delegation: {self.units} units x {self.unit_keys:,} keys, "
            f"pull-based work stealing",
            f"  exhaustive: {self.exhaustive}",
            "",
            "  node | role   | units | keys generated |    rate    | secs | status",
            "  -----+--------+-------+---------------+------------+------+--------",
        ]
        for i, st in sorted(self.states.items()):
            lines.append(
                f"  {i:>4} | {st.role:<6} | {len(st.units):>5} | {st.keys_done:>13,} | "
                f"{st.rate:>9,.0f}/s | {st.secs:>4.1f} | {st.status}"
            )
        lines.append(f"  GEN {gen_keys:,} keys / CHECK {check_keys:,} keys across nodes")
        return "\n".join(lines)


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        description="Mock practice keyspace-delegation network: delegate key "
        "generation (and optional dedicated checking) for an N-bit keyspace "
        "across nodes/threads, benchmark scaling, verify coverage. MOCK ONLY.",
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
    )
    ap.add_argument("--bits", type=int, default=DEFAULT_BITS,
                    help="keyspace size in bits ([2,256]); 71 = puzzle #71 space")
    ap.add_argument("--nodes", type=int, default=4, help="number of generator nodes")
    ap.add_argument("--checkers", type=int, default=0,
                    help="number of dedicated checker nodes (0 = gen only)")
    ap.add_argument("--check-mode", choices=("same", "addr"), default="same",
                    help="same = checker keeps up; addr = slower address-style check")
    ap.add_argument("--backend", choices=("process", "thread"), default="process",
                    help="process = true-parallel nodes; thread = GIL-bound threads")
    ap.add_argument("--mode", choices=("ec", "hash"), default="ec",
                    help="ec = real incremental secp256k1; hash = hash-only loop (max rate)")
    ap.add_argument("--units", type=int, default=None,
                    help="number of work units to delegate (default 2x nodes, min 8)")
    ap.add_argument("--unit-keys", type=int, default=None,
                    help="keys per work unit (default: tile small spaces, 8192 on large)")
    ap.add_argument("--seconds", type=float, default=60.0,
                    help="run before the coordinator stops delegating")
    ap.add_argument("--bench", action="store_true",
                    help="benchmark mode: no live gauges, one aggregate throughput")
    ap.add_argument("--show", action="store_true",
                    help="print per-node table + coverage self-check at the end")
    args = ap.parse_args(argv)

    try:
        net = MockKeyspaceNetwork(bits=args.bits, nodes=args.nodes,
                                  backend=args.backend, mode=args.mode,
                                  checkers=args.checkers, check_mode=args.check_mode,
                                  units=args.units, unit_keys=args.unit_keys,
                                  seconds=args.seconds)
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    net.start()
    try:
        summary = net.run(live=not args.bench)
    except KeyboardInterrupt:
        net.stop()
        print("\ninterrupted", file=sys.stderr)
        return 130

    if args.show:
        print(net.demo_table())
        cov = net.coverage()
        print(f"coverage: ok={cov['ok']} units_claimed={cov['units_claimed']}/"
              f"{cov['units_total']} exhaustive={cov['exhaustive']} "
              f"complete={cov['complete']}")
        if cov["missing"]:
            print(f"  missing unit ids: {cov['missing']}")
        if cov["duplicates"]:
            print(f"  duplicate unit ids: {cov['duplicates']}")

    if args.bench:
        r = summary["gen_rate"]
        per = ",".join(f"n{i}:{v['rate']:,.0f}" for i, v in sorted(summary["per_node"].items()))
        print(f"bench [{args.backend}x{args.nodes} gen+{args.checkers} check, "
              f"mode={args.mode}, {args.bits}-bit] gen={summary['gen_keys']:,} keys "
              f"in {summary['wall_secs']:.1f}s -> {r:,.0f} keys/s  ({per})")
    else:
        extra = ""
        if args.checkers:
            extra = (f", check={summary['check_rate']:,.0f}/s "
                     f"kept_up={summary['checker_kept_up']}")
        print(f"ran {summary['wall_secs']:.1f}s: gen={summary['gen_keys']:,} keys "
              f"({summary['gen_rate']:,.0f}/s), check={summary['check_keys']:,}{extra}, "
              f"complete={summary['complete']}")

    net.stop()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
