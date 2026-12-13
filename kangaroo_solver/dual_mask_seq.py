"""
Index-position dual-mask sequences on 32-byte (256-bit) strings.

Position 1 (1-indexed from the LSB) splits a byte into complementary masks
that sum to 255:

    1   = 0b00000001   # 1 bit
    254 = 0b11111110   # the other 7 bits of the byte

Walk a dense counter 0..255 and deposit it into the mask (software PDEP).
Gray-PDEP is the same orbit in reflected-Gray order (1-bit adjacent in the
free subspace). Gosper walks constant Hamming weight 1 and 254 on the
256-bit word.

Bit-index dual masks at position p are (1 << (p-1)) and the 254-bit
complement that drops p and its neighbour — the 256-bit reading of
"1 bit or 254 bits".
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Iterator

NBITS = 256
ALL_ONES = (1 << NBITS) - 1
NBYTES = NBITS // 8


@dataclass(frozen=True)
class XorStep:
    """One sequence step plus the XOR from the previous key (0 on the first)."""

    key: int
    diff: int

    @property
    def pop(self) -> int:
        return self.diff.bit_count()


def gray(n: int) -> int:
    return n ^ (n >> 1)


def pdep(src: int, mask: int) -> int:
    """Scatter low bits of ``src`` into the 1-bits of ``mask`` (software PDEP)."""
    out = 0
    while mask:
        lsb = mask & -mask
        if src & 1:
            out |= lsb
        src >>= 1
        mask ^= lsb
    return out


def pext(src: int, mask: int) -> int:
    """Gather bits of ``src`` at 1-bits of ``mask`` into a dense integer."""
    out = 0
    out_bit = 1
    while mask:
        lsb = mask & -mask
        if src & lsb:
            out |= out_bit
        out_bit <<= 1
        mask ^= lsb
    return out


def gosper_next(v: int) -> int:
    """Next integer with the same popcount (Gosper's hack). ``v`` must be > 0."""
    c = v & -v
    r = v + c
    return r | (((v ^ r) >> 2) // c)


def byte_dual_masks(pos_1indexed: int) -> tuple[int, int]:
    """LSB-indexed byte split. Position 1 → ``(1, 254)``."""
    if not 1 <= pos_1indexed <= NBYTES:
        raise ValueError(f"byte position must be 1..{NBYTES}, got {pos_1indexed}")
    shift = 8 * (pos_1indexed - 1)
    return 1 << shift, 0xFE << shift


def bit_dual_masks(pos_1indexed: int, nbits: int = NBITS) -> tuple[int, int]:
    """1-bit vs 254-bit (nbits-2) complementary masks at bit index ``pos``."""
    if not 1 <= pos_1indexed <= nbits:
        raise ValueError(f"bit position must be 1..{nbits}, got {pos_1indexed}")
    p = pos_1indexed - 1
    narrow = 1 << p
    neighbour = 1 << ((p + 1) % nbits)
    wide = ((1 << nbits) - 1) ^ narrow ^ neighbour
    return narrow, wide


def iter_masked_counter(base: int, mask: int, *, limit: int = 256) -> Iterator[int]:
    """Deposit ``i = 0 .. limit-1`` into ``mask``, freeze the rest of ``base``."""
    if mask == 0:
        yield base
        return
    frozen = base & ~mask
    n = min(limit, 1 << mask.bit_count())
    for i in range(n):
        yield frozen | pdep(i, mask)


def iter_gray_pdep(base: int, mask: int, *, limit: int = 256) -> Iterator[int]:
    """Same orbit as ``iter_masked_counter``, reflected-Gray order in the holes."""
    if mask == 0:
        yield base
        return
    frozen = base & ~mask
    n = min(limit, 1 << mask.bit_count())
    for i in range(n):
        yield frozen | pdep(gray(i), mask)


def iter_byte_lane(base: int, *, limit_per_pos: int = 256) -> Iterator[int]:
    """Replace each of the 32 little-endian bytes with 0..255 in turn."""
    raw = base.to_bytes(NBYTES, "little")
    n = min(256, limit_per_pos)
    for pos in range(NBYTES):
        orig = raw[pos]
        for val in range(n):
            if val == orig:
                yield base
                continue
            b = bytearray(raw)
            b[pos] = val
            yield int.from_bytes(b, "little")


def iter_dual_mask_byte(base: int, *, limit_per_mask: int = 256) -> Iterator[int]:
    """Position-indexed 1-bit / 254-bit byte splits, counter 0..255 per mask."""
    for pos in range(1, NBYTES + 1):
        narrow, wide = byte_dual_masks(pos)
        yield from iter_masked_counter(base, narrow, limit=limit_per_mask)
        yield from iter_masked_counter(base, wide, limit=limit_per_mask)


def iter_dual_mask_bit(base: int, *, limit_per_mask: int = 256) -> Iterator[int]:
    """Bit-index dual masks: flip 1 bit, or deposit 0..255 into the 254-bit complement."""
    for pos in range(1, NBITS + 1):
        narrow, wide = bit_dual_masks(pos)
        yield from iter_masked_counter(base, narrow, limit=min(2, limit_per_mask))
        yield from iter_masked_counter(base, wide, limit=limit_per_mask)


def iter_gray_pdep_dual(base: int, *, limit_per_mask: int = 256) -> Iterator[int]:
    """Byte dual masks in Gray-PDEP order."""
    for pos in range(1, NBYTES + 1):
        narrow, wide = byte_dual_masks(pos)
        yield from iter_gray_pdep(base, narrow, limit=limit_per_mask)
        yield from iter_gray_pdep(base, wide, limit=limit_per_mask)


def iter_gosper_weight(weight: int, nbits: int = NBITS) -> Iterator[int]:
    """All n-bit strings of Hamming weight ``weight``, colex via Gosper."""
    if weight <= 0 or weight > nbits:
        return
    v = (1 << weight) - 1
    last = v << (nbits - weight)
    limit = 1 << nbits
    while True:
        yield v
        if v == last:
            return
        v = gosper_next(v)
        if v <= 0 or v >= limit:
            return


def iter_gosper_xor(anchor: int, weight: int, nbits: int = NBITS) -> Iterator[int]:
    """``anchor XOR`` every weight-``weight`` mask in an ``nbits`` window."""
    yield anchor
    for mask in iter_gosper_weight(weight, nbits):
        yield anchor ^ mask


def unique_in_range(keys: Iterator[int], lo: int, hi: int, *, limit: int) -> Iterator[int]:
    """Dedup, keep ``[lo, hi]``, stop after ``limit`` yields."""
    seen: set[int] = set()
    for k in keys:
        if k < lo or k > hi or k in seen:
            continue
        seen.add(k)
        yield k
        if len(seen) >= limit:
            return


def byte_lane_reachable(anchor: int, key: int) -> bool:
    """True iff ``key`` differs from ``anchor`` in at most one little-endian byte."""
    diff = anchor ^ key
    if diff == 0:
        return True
    # Clear the lowest non-zero byte; nothing else may remain.
    shift = (diff.bit_length() - 1) // 8 * 8
    return (diff >> shift) <= 0xFF and (diff & ((1 << shift) - 1)) == 0


def dual_mask_byte_reachable(anchor: int, key: int) -> bool:
    """
    ``key`` is in the position-1..32 dual-mask orbit of ``anchor``.

    Differs in at most one byte, and that byte is either LSB-only (mask 1)
    or top-7-only (mask 254) — never both.
    """
    diff = anchor ^ key
    if diff == 0:
        return True
    if not byte_lane_reachable(anchor, key):
        return False
    shift = (diff.bit_length() - 1) // 8 * 8
    lane = (diff >> shift) & 0xFF
    return (lane & 0x01) == lane or (lane & 0xFE) == lane


def dual_mask_bit_reachable(anchor: int, key: int, *, counter_limit: int = 256) -> bool:
    """Narrow: Hamming distance 1. Wide: free bits lie in some 254-bit complement, counter < limit."""
    diff = anchor ^ key
    if diff == 0:
        return True
    if diff.bit_count() == 1:
        return True
    for pos in range(1, NBITS + 1):
        _narrow, wide = bit_dual_masks(pos)
        if diff & ~wide:
            continue
        if pext(diff, wide) < counter_limit:
            return True
    return False


def gosper_xor_reachable(anchor: int, key: int, weight: int, nbits: int = NBITS) -> bool:
    diff = (anchor ^ key) & ((1 << nbits) - 1)
    if diff == 0:
        return True
    # Bits above the window must match.
    if (anchor ^ key) & ~((1 << nbits) - 1):
        return False
    return diff.bit_count() == weight


def mask_bit_positions(mask: int) -> list[int]:
    """LSB-first list of set-bit indices. GPU PDEP scatter table."""
    bits: list[int] = []
    i = 0
    while mask:
        if mask & 1:
            bits.append(i)
        mask >>= 1
        i += 1
    return bits


def combinadic_rank(mask: int) -> int:
    """Colex rank of a combination encoded as a bitmask."""
    rank = 0
    i = 1
    bit = 0
    while mask:
        if mask & 1:
            rank += math.comb(bit, i)
            i += 1
        mask >>= 1
        bit += 1
    return rank


def combinadic_unrank(rank: int, k: int, nbits: int) -> int:
    """Bitmask of the ``rank``-th k-subset of ``nbits`` bits (colex combinadic)."""
    if k < 0 or k > nbits:
        raise ValueError(f"k={k} out of 0..{nbits}")
    if k == 0:
        if rank != 0:
            raise ValueError("rank out of range")
        return 0
    max_rank = math.comb(nbits, k)
    if not 0 <= rank < max_rank:
        raise ValueError(f"rank {rank} out of range for C({nbits},{k})={max_rank}")
    r = rank
    mask = 0
    for i in range(k, 0, -1):
        lo, hi = i - 1, nbits - 1
        while lo < hi:
            mid = (lo + hi + 1) // 2
            if math.comb(mid, i) <= r:
                lo = mid
            else:
                hi = mid - 1
        mask |= 1 << lo
        r -= math.comb(lo, i)
    return mask


def shard_range(total: int, shard_id: int, shards: int) -> tuple[int, int]:
    """Half-open ``[start, end)`` slice of ``total`` for ``shard_id`` of ``shards``."""
    if shards < 1:
        raise ValueError("shards must be >= 1")
    if not 0 <= shard_id < shards:
        raise ValueError(f"shard_id {shard_id} out of 0..{shards - 1}")
    start = shard_id * total // shards
    end = (shard_id + 1) * total // shards
    return start, end


def iter_combinadic_weight(
    weight: int,
    nbits: int = NBITS,
    *,
    shard_id: int = 0,
    shards: int = 1,
) -> Iterator[int]:
    """All weight-``weight`` masks in combinadic rank order, optionally sharded."""
    if weight < 0 or weight > nbits:
        return
    total = math.comb(nbits, weight)
    start, end = shard_range(total, shard_id, shards)
    for rank in range(start, end):
        yield combinadic_unrank(rank, weight, nbits)


def iter_gosper_from(start_mask: int, nbits: int, count: int) -> Iterator[int]:
    """Walk ``count`` Gosper steps from ``start_mask`` inside ``nbits`` bits."""
    if start_mask <= 0 or count <= 0:
        return
    last = ((1 << start_mask.bit_count()) - 1) << (nbits - start_mask.bit_count())
    limit = 1 << nbits
    v = start_mask
    for _ in range(count):
        yield v
        if v == last:
            return
        v = gosper_next(v)
        if v <= 0 or v >= limit:
            return


def iter_gosper_xor_sharded(
    anchor: int,
    weight: int,
    nbits: int = NBITS,
    *,
    shard_id: int = 0,
    shards: int = 1,
) -> Iterator[int]:
    """Anchor XOR each sharded combinadic mask; center only on shard 0."""
    if shard_id == 0:
        yield anchor
    for mask in iter_combinadic_weight(weight, nbits, shard_id=shard_id, shards=shards):
        yield anchor ^ mask


def iter_xor_steps(keys: Iterator[int]) -> Iterator[XorStep]:
    """Annotate a key walk with consecutive XOR diffs (incremental-EC form)."""
    prev: int | None = None
    for k in keys:
        diff = 0 if prev is None else prev ^ k
        yield XorStep(k, diff)
        prev = k


def iter_gray_pdep_xor_steps(base: int, mask: int, *, limit: int = 256) -> Iterator[XorStep]:
    """Gray-PDEP walk; each ``diff`` has popcount 0 (first) or 1 (thereafter)."""
    return iter_xor_steps(iter_gray_pdep(base, mask, limit=limit))


def iter_gray_pdep_bit_dual(base: int, *, limit_per_mask: int = 256) -> Iterator[int]:
    """Bit-index 1-vs-254 dual masks in Gray-PDEP order."""
    for pos in range(1, NBITS + 1):
        narrow, wide = bit_dual_masks(pos)
        yield from iter_gray_pdep(base, narrow, limit=min(2, limit_per_mask))
        yield from iter_gray_pdep(base, wide, limit=limit_per_mask)
