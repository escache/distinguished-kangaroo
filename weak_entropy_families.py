"""Weak-entropy PRNG families beyond the libbitcoin/Milk Sad MT19937 case.

`weak_entropy_prng` models the C++ `std::mt19937` path (CVE-2023-39910).  This
module adds the other non-CSPRNG families that show up in wallet key
generation: Java/Android, PHP (both the modern and the pre-7.1 broken twist),
glibc, libstdc++ Lehmer generators, avr-libc (DIY hardware seed makers), the
V8 JavaScript engine and .NET.

Every family exposes ``keystream(seed, nbytes)`` modelling how the vulnerable
software turns PRNG output into key material, and is registered in `FAMILIES`
with the size of the seed space that has to be searched.

Ground-truth vectors for the families marked ``verified_against`` in `FAMILIES`
were produced with the real runtimes (see `tests/test_weak_entropy_families.py`
and `docs/WEAK_ENTROPY_METHODS.md`).
"""

from __future__ import annotations

import hashlib
import struct
from dataclasses import dataclass
from typing import Callable, Iterable, Sequence

U32 = 0xFFFFFFFF
U64 = 0xFFFFFFFFFFFFFFFF


# ---------------------------------------------------------------------------
# Java / Android — java.util.Random (48-bit truncated LCG)
# ---------------------------------------------------------------------------


class JavaRandom:
    """`java.util.Random`: 48-bit LCG, the default `Random()` in JVM wallets."""

    MULT = 0x5DEECE66D
    ADD = 0xB
    MASK = (1 << 48) - 1

    def __init__(self, seed: int) -> None:
        self.seed = (seed ^ self.MULT) & self.MASK

    def next(self, bits: int) -> int:
        self.seed = (self.seed * self.MULT + self.ADD) & self.MASK
        return self.seed >> (48 - bits)

    def next_int(self) -> int:
        value = self.next(32)
        return value - (1 << 32) if value >= (1 << 31) else value

    def next_long(self) -> int:
        value = (self.next(32) << 32) + self.next_int()
        value &= U64
        return value - (1 << 64) if value >= (1 << 63) else value

    def next_bytes(self, nbytes: int) -> bytes:
        out = bytearray()
        while len(out) < nbytes:
            rnd = self.next(32)
            for _ in range(min(4, nbytes - len(out))):
                out.append(rnd & 0xFF)
                rnd >>= 8
        return bytes(out)


def java_random_bytes(seed: int, nbytes: int = 32) -> bytes:
    """`new Random(seed).nextBytes(new byte[nbytes])`."""
    return JavaRandom(seed).next_bytes(nbytes)


def java_random_seed_from_millis(millis: int) -> int:
    """`new Random(System.currentTimeMillis())` — the common wallet misuse."""
    return millis & U64


def java_sha1prng_bytes(seed: bytes | int, nbytes: int = 32) -> bytes:
    """SUN `SHA1PRNG` after an explicit `setSeed()` (fully deterministic).

    `SecureRandom.setSeed()` before the first `nextBytes()` replaces the
    internal state instead of mixing into it, so a low-entropy seed (a
    timestamp, a PID, a user string) makes the output enumerable.  This is the
    shape of the Android SecureRandom failures (CVE-2013-7372) and of Java
    keygen code that calls `setSeed(System.currentTimeMillis())`.

    An `int` seed is serialised the way `SecureRandom.setSeed(long)` does
    (little-endian).  Note that the JVM *ignores* `setSeed(0L)`, so seed 0 here
    only corresponds to an explicit 8-zero-byte `setSeed(byte[])`.
    """
    if isinstance(seed, int):
        # SecureRandom.setSeed(long) serialises little-endian
        seed = struct.pack("<Q", seed & U64)
    state = bytearray(hashlib.sha1(seed).digest())
    out = bytearray()
    while len(out) < nbytes:
        block = hashlib.sha1(bytes(state)).digest()
        out.extend(block[: min(20, nbytes - len(out))])
        _sha1prng_update_state(state, block)
    return bytes(out)


def _sha1prng_update_state(state: bytearray, output: bytes) -> None:
    """OpenJDK `SecureRandom.updateState()` — note the *signed* byte addition."""

    def signed(byte: int) -> int:
        return byte - 256 if byte > 127 else byte

    last = 1
    changed = False
    for i in range(len(state)):
        value = signed(state[i]) + signed(output[i]) + last
        byte = value & 0xFF
        changed = changed or state[i] != byte
        state[i] = byte
        last = value >> 8
    if not changed:
        state[0] = (state[0] + 1) & 0xFF


# ---------------------------------------------------------------------------
# glibc — random()/rand() TYPE_3 additive feedback generator
# ---------------------------------------------------------------------------


class GlibcRandom:
    """glibc `random()` (and `rand()`, which is the same TYPE_3 generator)."""

    DEG = 31
    SEP = 3

    def __init__(self, seed: int) -> None:
        seed &= U32
        if seed == 0:
            seed = 1
        self.r = [seed]
        for i in range(1, self.DEG):
            hi, lo = divmod(self.r[i - 1], 127773)
            word = 16807 * lo - 2836 * hi
            if word < 0:
                word += 0x7FFFFFFF
            self.r.append(word)
        self.r.extend(self.r[: self.SEP])
        for _ in range(10 * self.DEG):
            self.next()

    def next(self) -> int:
        value = (self.r[-self.DEG] + self.r[-self.SEP]) & U32
        self.r.append(value)
        return value >> 1


def glibc_rand_bytes(seed: int, nbytes: int = 32) -> bytes:
    """`srand(seed); for (...) key[i] = rand() & 0xff;` — the tutorial pattern."""
    rng = GlibcRandom(seed)
    return bytes(rng.next() & 0xFF for _ in range(nbytes))


# ---------------------------------------------------------------------------
# Lehmer generators — libstdc++ minstd, avr-libc (Arduino) random()
# ---------------------------------------------------------------------------


class Lehmer:
    """Multiplicative LCG ``x = a*x mod (2^31 - 1)`` (Park–Miller family)."""

    MOD = 0x7FFFFFFF

    def __init__(self, seed: int, mult: int) -> None:
        self.state = (seed % self.MOD) or 1
        self.mult = mult

    def next(self) -> int:
        self.state = (self.state * self.mult) % self.MOD
        return self.state


def minstd_rand0_bytes(seed: int, nbytes: int = 32) -> bytes:
    """`std::minstd_rand0` (a=16807) truncated to bytes — CVE-2024-23660 shape."""
    rng = Lehmer(seed, 16807)
    return bytes(rng.next() & 0xFF for _ in range(nbytes))


def minstd_rand_bytes(seed: int, nbytes: int = 32) -> bytes:
    """`std::minstd_rand` (a=48271) truncated to bytes."""
    rng = Lehmer(seed, 48271)
    return bytes(rng.next() & 0xFF for _ in range(nbytes))


def avr_libc_rand_bytes(seed: int, nbytes: int = 32) -> bytes:
    """avr-libc `rand()` behind Arduino `random()` — DIY seed generators.

    Offline paper/hardware wallet sketches seed it with `analogRead()` noise or
    `millis()`, which leaves a tiny search space.
    """
    rng = Lehmer(seed, 16807)
    return bytes(rng.next() & 0xFF for _ in range(nbytes))


# ---------------------------------------------------------------------------
# PHP — mt_rand(), including the pre-7.1 broken twist
# ---------------------------------------------------------------------------

MT_RAND_MT19937 = "mt19937"
MT_RAND_PHP = "php"


class PhpMtRand:
    """`mt_rand()` as implemented by PHP, in either twist mode.

    PHP < 7.1 (`MT_RAND_PHP` in modern PHP) applies the tempering matrix to the
    wrong word — `loBit(u)` instead of `loBit(v)` — so its stream diverges from
    textbook MT19937.  Wallet code from that era (PHPCoinAddress and friends,
    2013-2016) therefore produced keys that a standard MT19937 search misses.
    """

    N = 624
    M = 397

    def __init__(self, seed: int, mode: str = MT_RAND_MT19937) -> None:
        if mode not in (MT_RAND_MT19937, MT_RAND_PHP):
            raise ValueError(f"unknown mt_rand mode: {mode}")
        self.mode = mode
        self.state = [0] * self.N
        self.state[0] = seed & U32
        for i in range(1, self.N):
            prev = self.state[i - 1]
            self.state[i] = (1812433253 * (prev ^ (prev >> 30)) + i) & U32
        self.index = self.N
        self._reload()

    def _twist(self, m: int, u: int, v: int) -> int:
        mixed = (u & 0x80000000) | (v & 0x7FFFFFFF)
        lo_bit = (u if self.mode == MT_RAND_PHP else v) & 1
        return m ^ (mixed >> 1) ^ (0x9908B0DF if lo_bit else 0)

    def _reload(self) -> None:
        s = self.state
        for i in range(self.N):
            s[i] = self._twist(s[(i + self.M) % self.N], s[i], s[(i + 1) % self.N])
        self.index = 0

    def next_u32(self) -> int:
        """`php_mt_rand()` — the full 32-bit tempered output."""
        if self.index >= self.N:
            self._reload()
        y = self.state[self.index]
        self.index += 1
        y ^= y >> 11
        y ^= (y << 7) & 0x9D2C5680
        y ^= (y << 15) & 0xEFC60000
        y ^= y >> 18
        return y & U32

    def rand(self) -> int:
        """`mt_rand()` with no arguments: `php_mt_rand() >> 1`."""
        return self.next_u32() >> 1

    def rand_range(self, lo: int, hi: int) -> int:
        """`mt_rand($lo, $hi)` with the scaling used by the selected mode."""
        if lo > hi:
            lo, hi = hi, lo
        if self.mode == MT_RAND_PHP:
            return lo + int((hi - lo + 1.0) * (self.rand() / (0x7FFFFFFF + 1.0)))
        umax = hi - lo
        if umax == U32:
            return lo + self.next_u32()
        umax += 1
        if umax & (umax - 1) == 0:
            return lo + (self.next_u32() & (umax - 1))
        limit = U32 - (U32 % umax) - 1
        result = self.next_u32()
        while result > limit:
            result = self.next_u32()
        return lo + result % umax


def php_mt_rand_bytes(seed: int, nbytes: int = 32, mode: str = MT_RAND_MT19937) -> bytes:
    """`for (...) $out .= chr(mt_rand(0, 255));`."""
    rng = PhpMtRand(seed, mode)
    return bytes(rng.rand_range(0, 255) for _ in range(nbytes))


def phpcoinaddress_privkey_php(seed: int, mode: str = MT_RAND_PHP) -> bytes:
    """PHPCoinAddress `create_key_pair()`: `chr(mt_rand(0, $i ? 0xff : 0xfe))`.

    Defaults to the pre-7.1 twist, which is what the deployments of that script
    ran on.
    """
    rng = PhpMtRand(seed, mode)
    return bytes(rng.rand_range(0, 0xFF if i else 0xFE) for i in range(32))


# ---------------------------------------------------------------------------
# JavaScript — V8 Math.random()
# ---------------------------------------------------------------------------

V8_CACHE_SIZE = 64


def v8_xorshift128(state0: int, state1: int) -> tuple[int, int]:
    """One step of the xorshift128 generator behind V8's `Math.random()`."""
    s1 = state0
    s0 = state1
    state0 = s0
    s1 = (s1 ^ (s1 << 23)) & U64
    s1 ^= s1 >> 17
    s1 ^= s0
    s1 ^= s0 >> 26
    return state0, s1 & U64


def v8_to_double(state0: int) -> float:
    """V8 `ToDouble()`: the top 52 bits of state0 become the mantissa."""
    bits = (state0 >> 12) | 0x3FF0000000000000
    return struct.unpack("<d", struct.pack("<Q", bits))[0] - 1.0


def v8_double_to_mantissa(value: float) -> int:
    """Inverse of `v8_to_double()`: recover the known 52 bits of state0."""
    bits = struct.unpack("<Q", struct.pack("<d", value + 1.0))[0]
    return bits & 0xFFFFFFFFFFFFF


def v8_math_random_sequence(state0: int, state1: int, count: int) -> list[float]:
    """`Math.random()` outputs in the order JavaScript observes them.

    V8 refills a 64-entry cache and hands it out in reverse, so the visible
    order is the generation order reversed inside each block.
    """
    out: list[float] = []
    while len(out) < count:
        block: list[float] = []
        for _ in range(V8_CACHE_SIZE):
            state0, state1 = v8_xorshift128(state0, state1)
            block.append(v8_to_double(state0))
        block.reverse()
        out.extend(block)
    return out[:count]


def _v8_symbolic_states(steps: int) -> list[list[int]]:
    """state0 after each step, as GF(2) masks over the 128 initial state bits.

    Bits 0-63 of a mask refer to the initial state0, bits 64-127 to state1.
    """
    state0 = [1 << i for i in range(64)]
    state1 = [1 << (64 + i) for i in range(64)]

    def shl(word: list[int], k: int) -> list[int]:
        return [word[i - k] if i >= k else 0 for i in range(64)]

    def shr(word: list[int], k: int) -> list[int]:
        return [word[i + k] if i + k < 64 else 0 for i in range(64)]

    def xor(a: list[int], b: list[int]) -> list[int]:
        return [x ^ y for x, y in zip(a, b)]

    observed: list[list[int]] = []
    for _ in range(steps):
        s1 = state0
        s0 = state1
        mixed = xor(s1, shl(s1, 23))
        mixed = xor(mixed, shr(mixed, 17))
        mixed = xor(mixed, s0)
        mixed = xor(mixed, shr(s0, 26))
        state0, state1 = s0, mixed
        observed.append(list(state0))
    return observed


def v8_recover_state(js_values: Sequence[float]) -> tuple[int, int]:
    """Recover V8's 128-bit `Math.random()` state from observed outputs.

    `js_values` must be at least one full 64-value cache block in the order the
    page saw them.  xorshift128 is GF(2)-linear and each double leaks 52 state
    bits, so three outputs already over-determine the state; the block is
    solved by Gaussian elimination.

    Returns the state *after* the supplied block, ready to be fed to
    `v8_math_random_sequence()` to predict every subsequent draw.
    """
    if len(js_values) < V8_CACHE_SIZE:
        raise ValueError("need at least one full 64-value Math.random() block")
    block = list(js_values[:V8_CACHE_SIZE])[::-1]
    symbolic = _v8_symbolic_states(len(block))

    rows: list[int] = []
    for value, state_bits in zip(block, symbolic):
        mantissa = v8_double_to_mantissa(value)
        for bit in range(52):
            known = (mantissa >> bit) & 1
            # mantissa bit `bit` is state0 bit `bit + 12`
            rows.append((state_bits[bit + 12] << 1) | known)

    solution = _solve_gf2(rows, 128)
    state0 = solution & U64
    state1 = (solution >> 64) & U64
    for _ in range(len(block)):
        state0, state1 = v8_xorshift128(state0, state1)
    return state0, state1


def _solve_gf2(rows: Iterable[int], nvars: int) -> int:
    """Solve a GF(2) system; each row is ``(coeffs << 1) | rhs``."""
    pivots: dict[int, int] = {}
    for row in rows:
        while row >> 1:
            col = (row >> 1).bit_length() - 1
            if col not in pivots:
                pivots[col] = row
                break
            row ^= pivots[col]
        else:
            if row & 1:
                raise ValueError("inconsistent system — outputs are not from V8")
    if len(pivots) < nvars:
        raise ValueError(f"underdetermined: {len(pivots)} of {nvars} bits")
    solution = 0
    for col in sorted(pivots):
        row = pivots[col]
        value = row & 1
        coeffs = (row >> 1) & ~(1 << col)
        value ^= bin(coeffs & solution).count("1") & 1
        solution |= value << col
    return solution


def v8_mwc1616(state0: int, state1: int) -> tuple[int, int, float]:
    """Legacy Chrome (<M49) `Math.random()`: two 16-bit multiply-with-carry halves."""
    state0 = (18030 * (state0 & 0xFFFF) + (state0 >> 16)) & U32
    state1 = (30903 * (state1 & 0xFFFF) + (state1 >> 16)) & U32
    random = ((state0 << 14) + (state1 & 0x3FFFF)) & 0x3FFFFFFF
    return state0, state1, random / (1 << 30)


def v8_mwc1616_bytes(seed: int, nbytes: int = 32) -> bytes:
    """Randstorm-era browser keystream: `Math.random()*256` byte fill."""
    state0 = seed & U32 or 1
    state1 = (seed >> 32) & U32 or 0x9E3779B9
    out = bytearray()
    while len(out) < nbytes:
        state0, state1, value = v8_mwc1616(state0, state1)
        out.append(int(value * 256) & 0xFF)
    return bytes(out)


# ---------------------------------------------------------------------------
# .NET — System.Random (Knuth subtractive)
# ---------------------------------------------------------------------------


def _i32(value: int) -> int:
    """Wrap to a signed 32-bit int the way C# arithmetic does."""
    return ((value + (1 << 31)) & U32) - (1 << 31)


class DotNetRandom:
    """`System.Random` (.NET Framework / .NET Core < 6 with an explicit seed).

    `new Random()` seeded itself from `Environment.TickCount` in those
    versions, leaving a ~2^32 space that collapses further when the machine
    uptime at key generation is known.
    """

    MBIG = 0x7FFFFFFF
    MSEED = 161803398

    def __init__(self, seed: int) -> None:
        seed_array = [0] * 56
        subtraction = self.MBIG if seed == -(1 << 31) else abs(seed)
        mj = _i32(self.MSEED - subtraction)
        seed_array[55] = mj
        mk = 1
        for i in range(1, 55):
            ii = (21 * i) % 55
            seed_array[ii] = mk
            mk = _i32(mj - mk)
            if mk < 0:
                mk += self.MBIG
            mj = seed_array[ii]
        for _ in range(1, 5):
            for i in range(1, 56):
                seed_array[i] = _i32(seed_array[i] - seed_array[1 + (i + 30) % 55])
                if seed_array[i] < 0:
                    seed_array[i] += self.MBIG
        self.seed_array = seed_array
        self.inext = 0
        self.inextp = 21

    def internal_sample(self) -> int:
        self.inext = 1 if self.inext + 1 >= 56 else self.inext + 1
        self.inextp = 1 if self.inextp + 1 >= 56 else self.inextp + 1
        value = _i32(self.seed_array[self.inext] - self.seed_array[self.inextp])
        if value == self.MBIG:
            value -= 1
        if value < 0:
            value += self.MBIG
        self.seed_array[self.inext] = value
        return value

    def next_bytes(self, nbytes: int) -> bytes:
        return bytes(self.internal_sample() % 256 for _ in range(nbytes))


def dotnet_random_bytes(seed: int, nbytes: int = 32) -> bytes:
    """`new Random(seed).NextBytes(buffer)`."""
    return DotNetRandom(seed).next_bytes(nbytes)


# ---------------------------------------------------------------------------
# Low-entropy seed material that is not a PRNG at all
# ---------------------------------------------------------------------------


def sha256_timestamp_key(unix_seconds: int, fmt: str = "%s") -> bytes:
    """`sha256(str(time()))` — the "hash something unique" paper-wallet bug."""
    if fmt == "%s":
        text = str(unix_seconds)
    else:
        from datetime import datetime, timezone

        text = datetime.fromtimestamp(unix_seconds, tz=timezone.utc).strftime(fmt)
    return hashlib.sha256(text.encode()).digest()


def sha256_millis_key(unix_millis: int) -> bytes:
    """`sha256(String.valueOf(System.currentTimeMillis()))`."""
    return hashlib.sha256(str(unix_millis).encode()).digest()


def uuid_v4_from_weak_prng(keystream: bytes) -> str:
    """Format 16 weak-PRNG bytes the way a UUIDv4 helper would."""
    b = bytearray(keystream[:16])
    b[6] = (b[6] & 0x0F) | 0x40
    b[8] = (b[8] & 0x3F) | 0x80
    h = b.hex()
    return f"{h[:8]}-{h[8:12]}-{h[12:16]}-{h[16:20]}-{h[20:]}"


def sha256_uuid_key(uuid_text: str) -> bytes:
    """`sha256(uuid4())` key derivation, as used by several web key generators."""
    return hashlib.sha256(uuid_text.encode()).digest()


# ---------------------------------------------------------------------------
# Registry
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class Family:
    id: str
    name: str
    ecosystem: str
    seed_bits: int
    reference: str
    verified_against: str
    keystream: Callable[[int, int], bytes]
    notes: str = ""


FAMILIES: dict[str, Family] = {
    f.id: f
    for f in (
        Family(
            "java_util_random",
            "java.util.Random.nextBytes (48-bit LCG)",
            "Java / Android",
            41,
            "CWE-338; Android wallet keygen using new Random()",
            "OpenJDK 17",
            java_random_bytes,
            "Seeded from currentTimeMillis in the common misuse: ~2^41 for a year.",
        ),
        Family(
            "java_sha1prng",
            "SUN SHA1PRNG after setSeed(low entropy)",
            "Java / Android",
            41,
            "CVE-2013-7372 shape; SecureRandom.setSeed misuse",
            "OpenJDK 17",
            lambda seed, n=32: java_sha1prng_bytes(seed, n),
        ),
        Family(
            "glibc_rand",
            "glibc rand()/random() TYPE_3 truncated to bytes",
            "C / C++",
            32,
            "CWE-338; srand(time(NULL)) keygen",
            "glibc 2.35",
            glibc_rand_bytes,
        ),
        Family(
            "minstd_rand0",
            "std::minstd_rand0 (Lehmer a=16807)",
            "C++",
            31,
            "CVE-2024-23660 (Trust Wallet iOS / trezor-crypto misuse)",
            "libstdc++ 11",
            minstd_rand0_bytes,
        ),
        Family(
            "minstd_rand",
            "std::minstd_rand (Lehmer a=48271)",
            "C++",
            31,
            "CWE-338",
            "libstdc++ 11",
            minstd_rand_bytes,
        ),
        Family(
            "avr_libc_rand",
            "avr-libc rand() behind Arduino random()",
            "Embedded / DIY hardware wallets",
            31,
            "DIY offline seed generators (analogRead/millis seeding)",
            "libstdc++ 11 (same Lehmer stream)",
            avr_libc_rand_bytes,
            "Arduino sketches seed with millis() or analogRead noise: << 2^31.",
        ),
        Family(
            "php_mt_rand",
            "PHP 7.1+ mt_rand() byte fill",
            "PHP",
            32,
            "Milk Sad update #17",
            "PHP 8.1",
            php_mt_rand_bytes,
        ),
        Family(
            "php_mt_rand_legacy",
            "PHP < 7.1 mt_rand() (broken twist + bad range scaling)",
            "PHP",
            32,
            "PHP bug #71152; PHPCoinAddress-era deployments",
            "PHP 8.1 (MT_RAND_PHP mode)",
            lambda seed, n=32: php_mt_rand_bytes(seed, n, MT_RAND_PHP),
            "Distinct keyspace from MT19937 — not covered by Milk Sad tooling.",
        ),
        Family(
            "phpcoinaddress_legacy",
            "PHPCoinAddress create_key_pair() on PHP < 7.1",
            "PHP",
            32,
            "Milk Sad update #17",
            "PHP 8.1 (MT_RAND_PHP mode)",
            lambda seed, n=32: phpcoinaddress_privkey_php(seed, MT_RAND_PHP)[:n],
        ),
        Family(
            "phpcoinaddress_modern",
            "PHPCoinAddress create_key_pair() on PHP >= 7.1",
            "PHP",
            32,
            "Milk Sad update #17",
            "PHP 8.1",
            lambda seed, n=32: phpcoinaddress_privkey_php(seed, MT_RAND_MT19937)[:n],
        ),
        Family(
            "v8_mwc1616",
            "Legacy Chrome Math.random() (MWC1616) byte fill",
            "JavaScript",
            32,
            "Randstorm (Unciphered 2023)",
            "",
            v8_mwc1616_bytes,
            "Pre-M49 Chrome; state recovery is cheaper than seed enumeration.",
        ),
        Family(
            "dotnet_system_random",
            "System.Random (Knuth subtractive, TickCount seed)",
            ".NET",
            32,
            "CWE-338; C# key generators using new Random()",
            "Mono 6 (.NET compat algorithm)",
            dotnet_random_bytes,
            "TickCount wraps every 49.7 days, so uptime shrinks the space further.",
        ),
        Family(
            "sha256_unix_seconds",
            "sha256(str(unix_seconds)) as the private key",
            "Any",
            31,
            "Paper-wallet / tutorial keygen pattern",
            "",
            lambda seed, n=32: sha256_timestamp_key(seed)[:n],
        ),
        Family(
            "sha256_unix_millis",
            "sha256(str(unix_millis)) as the private key",
            "Any",
            41,
            "Paper-wallet / tutorial keygen pattern",
            "",
            lambda seed, n=32: sha256_millis_key(seed)[:n],
        ),
    )
}


def family_keystream(family_id: str, seed: int, nbytes: int = 32) -> bytes:
    family = FAMILIES.get(family_id)
    if family is None:
        raise KeyError(f"unknown weak-entropy family: {family_id}")
    return family.keystream(seed, nbytes)
