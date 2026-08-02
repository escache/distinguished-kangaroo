"""
Creative / speculative theories for the Bitcoin puzzle key corpus.

Each theory is an executable probe scored against tier-matched random controls.
These are deliberately unconventional hypotheses beyond standard C-Theory and
generator-oracle sweeps.
"""

from __future__ import annotations

import csv
import hashlib
import math
import random
import statistics
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

from kangaroo_solver.ctheory import decompose_full
from kangaroo_solver.ctheory_arithmetic import chi_square_p, ks_uniform
from kangaroo_solver.puzzle_db import load_puzzles
from kangaroo_solver.secp256k1 import decompress_pubkey, verify_private_key

CSV_PATH = Path(__file__).resolve().parents[1] / "data" / "puzzle_targets.csv"

SEED = 20260802
RANDOM_TRIALS = 150


@dataclass
class TheoryResult:
    theory_id: str
    name: str
    hypothesis: str
    signal_score: float
    significant: bool
    detail: str
    metrics: dict = field(default_factory=dict)
    next_experiment: str = ""

    def as_dict(self) -> dict:
        return {
            "theory_id": self.theory_id,
            "name": self.name,
            "hypothesis": self.hypothesis,
            "signal_score": round(self.signal_score, 4),
            "significant": self.significant,
            "detail": self.detail,
            "metrics": self.metrics,
            "next_experiment": self.next_experiment,
        }


def corpus() -> list[tuple[int, int, str]]:
    """(tier, private_key, pubkey_hex) for solved puzzles with pubkeys."""
    out = []
    for p in load_puzzles():
        if p.private_key and p.public_key:
            out.append((p.number, int(p.private_key, 16), p.public_key))
    return out


def corpus_with_dates() -> list[tuple[int, int, str, str]]:
    """Add solve_date from CSV when present."""
    rows: dict[int, tuple[int, str, str]] = {}
    for p in load_puzzles():
        if p.private_key and p.public_key:
            rows[p.number] = (int(p.private_key, 16), p.public_key, "")
    with CSV_PATH.open(newline="") as f:
        for row in csv.DictReader(f):
            n = int(row["bits"])
            if n in rows and row.get("solve_date"):
                k, pub, _ = rows[n]
                rows[n] = (k, pub, row["solve_date"].strip())
    return [(n, k, pub, d) for n, (k, pub, d) in sorted(rows.items())]


def _keys_only(c: list[tuple[int, int, str]]) -> list[tuple[int, int]]:
    return [(n, k) for n, k, _ in c]


def _random_corpora(keys: list[tuple[int, int]], trials: int = RANDOM_TRIALS) -> list[list[tuple[int, int]]]:
    tiers = [n for n, _ in keys]
    rng = random.Random(SEED)
    return [
        [(n, rng.randrange(1 << (n - 1), 1 << n)) for n in tiers]
        for _ in range(trials)
    ]


def _star_discrepancy(points: list[float]) -> float:
    """Normalized 1D star discrepancy on [0,1]."""
    if len(points) < 2:
        return 0.0
    xs = sorted(points)
    n = len(xs)
    d = 0.0
    for i, x in enumerate(xs, 1):
        d = max(d, i / n - x, x - (i - 1) / n)
    return d


def _benford_first_digit(x: int) -> int:
    s = str(x).lstrip("0")
    return int(s[0]) if s else 0


def _zeckendorf_weight(n: int) -> int:
    """Number of non-zero Fibonacci terms in Zeckendorf representation."""
    fibs = [1, 2]
    while fibs[-1] < n:
        fibs.append(fibs[-1] + fibs[-2])
    count = 0
    for f in reversed(fibs):
        if f <= n:
            n -= f
            count += 1
    return count


def _taxicab_decomposition(k: int, limit: int = 5000) -> tuple[int, int] | None:
    """k = a³ + b³ with a ≤ b < limit (Hardy-Ramanujan style)."""
    for a in range(limit):
        a3 = a * a * a
        if a3 > k:
            break
        rem = k - a3
        b = round(rem ** (1 / 3))
        for cand in (b - 1, b, b + 1):
            if cand >= a and cand * cand * cand == rem:
                return a, cand
    return None


# ---------------------------------------------------------------------------
# Creative theories
# ---------------------------------------------------------------------------


def theory_low_discrepancy(corp: list[tuple[int, int, str]]) -> TheoryResult:
    """Keys sit on a low-discrepancy sequence in their tier intervals (quasi-random placement)."""
    keys = _keys_only(corp)
    positions = []
    for n, k in keys:
        lo, hi = 1 << (n - 1), (1 << n) - 1
        positions.append((k - lo) / (hi - lo + 1))
    real_d = _star_discrepancy(positions)
    randoms = _random_corpora(keys)
    rand_d = []
    for rc in randoms:
        ps = []
        for n, k in rc:
            lo, hi = 1 << (n - 1), (1 << n) - 1
            ps.append((k - lo) / (hi - lo + 1))
        rand_d.append(_star_discrepancy(ps))
    significant = real_d < min(rand_d) - 0.02
    return TheoryResult(
        "low_discrepancy",
        "Low-discrepancy tier placement",
        "Creator placed keys on a van der Corput / Halton-style lattice in each tier.",
        max(0.0, (statistics.mean(rand_d) - real_d) / statistics.mean(rand_d)) if significant else 0.0,
        significant,
        f"star discrepancy {real_d:.4f}; random mean {statistics.mean(rand_d):.4f}",
        {"real": real_d, "random_mean": statistics.mean(rand_d)},
        "Try Hammersley 2D (tier index, position) joint discrepancy.",
    )


def theory_benford_r1(corp: list[tuple[int, int, str]]) -> TheoryResult:
    """R1 leading decimal digits follow Benford's law (human/chosen anchors)."""
    keys = _keys_only(corp)
    digits = [_benford_first_digit(decompose_full(k).r1) for _n, k in keys if decompose_full(k).r1 > 0]
    counts = [sum(1 for d in digits if d == i) for i in range(1, 10)]
    expected = [len(digits) * math.log10(1 + 1 / i) for i in range(1, 10)]
    stat = sum((o - e) ** 2 / e for o, e in zip(counts, expected))
    p = chi_square_p(stat, 8)
    randoms = _random_corpora(keys)
    rand_p = []
    for rc in randoms:
        ds = [_benford_first_digit(decompose_full(k).r1) for _n, k in rc if decompose_full(k).r1 > 0]
        c = [sum(1 for d in ds if d == i) for i in range(1, 10)]
        e = [len(ds) * math.log10(1 + 1 / i) for i in range(1, 10)]
        s = sum((o - ex) ** 2 / ex for o, ex in zip(c, e))
        rand_p.append(chi_square_p(s, 8))
    significant = p < 0.05 and p < min(rand_p)
    return TheoryResult(
        "benford_r1",
        "Benford law on R1",
        "C-Theory anchors R1 were typed or chosen with human digit bias.",
        max(0.0, (0.05 - p) / 0.05) if significant else 0.0,
        significant,
        f"χ² p={p:.3f} on R1 first digits; random min p={min(rand_p):.3f}",
        {"p": p, "counts": counts},
        "Extend to R2, S3; compare to uniform-on-log scale.",
    )


def theory_taxicab(corp: list[tuple[int, int, str]]) -> TheoryResult:
    """k = a³ + b³ for small a,b (taxicab / Hardy-Ramanujan representation)."""
    keys = _keys_only(corp)
    hits = 0
    witnesses = []
    for n, k in keys:
        if n < 20:
            continue
        t = _taxicab_decomposition(k, limit=2000 if n < 80 else 5000)
        if t:
            hits += 1
            witnesses.append({"n": n, "a": t[0], "b": t[1]})
    randoms = _random_corpora([(n, k) for n, k in keys if n >= 20])
    rand_hits = []
    for rc in randoms:
        rh = sum(1 for n, k in rc if n >= 20 and _taxicab_decomposition(k, limit=2000 if n < 80 else 5000))
        rand_hits.append(rh)
    significant = hits > max(rand_hits) + 1
    return TheoryResult(
        "taxicab",
        "Taxicab cube sum k = a³ + b³",
        "Keys are sums of two cubes with small components (aesthetic number choice).",
        min(1.0, hits / max(1, max(rand_hits))),
        significant,
        f"{hits} high-N taxicab reps; random max {max(rand_hits)}",
        {"hits": hits, "witnesses": witnesses[:5], "random_max": max(rand_hits)},
        "Search a³ + b³ + c³ or signed cubes; UniMath taxicab-numbers module.",
    )


def theory_pubkey_stego(corp: list[tuple[int, int, str]]) -> TheoryResult:
    """Low bits of pubkey x encode private-key information (subliminal channel)."""
    correlations = []
    for _n, k, pub in corp:
        pt = decompress_pubkey(pub)
        if not pt:
            continue
        x, _y = pt
        # XOR low 32 bits of x with k
        overlap = (x ^ k) & ((1 << 32) - 1)
        correlations.append(overlap.bit_count() / 32)
    real_mean = statistics.mean(correlations)
    keys = _keys_only(corp)
    randoms = _random_corpora(keys)
    rand_means = []
    pub_map = {n: pub for n, _k, pub in corp}
    for rc in randoms:
        vals = []
        for n, k in rc:
            pt = decompress_pubkey(pub_map[n])
            if pt:
                x, _ = pt
                vals.append(((x ^ k) & ((1 << 32) - 1)).bit_count() / 32)
        if vals:
            rand_means.append(statistics.mean(vals))
    significant = abs(real_mean - 0.5) > 0.05 and abs(real_mean - statistics.mean(rand_means)) > 0.03
    return TheoryResult(
        "pubkey_stego",
        "Pubkey-x steganography",
        "Creator embedded k-hints in low bits of pubkey x-coordinate.",
        abs(real_mean - 0.5),
        significant,
        f"mean XOR-popcount/32 = {real_mean:.3f}; random {statistics.mean(rand_means):.3f}",
        {"real_mean": real_mean, "random_mean": statistics.mean(rand_means)},
        "Test k mod 2^32 == f(x mod 2^32); GLV λ channel.",
    )


def theory_polynomial_tier_index(corp: list[tuple[int, int, str]]) -> TheoryResult:
    """k_n ≈ poly(N) across puzzle numbers (not bit-width), normalized per tier."""
    keys = sorted(_keys_only(corp), key=lambda x: x[0])
    # Normalized offset y = (k - lo) / width
    points = []
    for n, k in keys:
        lo = 1 << (n - 1)
        width = 1 << (n - 1)
        points.append((n, (k - lo) / width))
    # LOO linear fit y ~ a*N + b
    loo_err = []
    for i, (n, y) in enumerate(points):
        train = [(N, Y) for j, (N, Y) in enumerate(points) if j != i and N >= 20]
        if len(train) < 5:
            continue
        Nm = statistics.mean(N for N, _ in train)
        Ym = statistics.mean(Y for _, Y in train)
        num = sum((N - Nm) * (Y - Ym) for N, Y in train)
        den = sum((N - Nm) ** 2 for N, _ in train)
        a = num / den if den else 0
        b = Ym - a * Nm
        pred = a * n + b
        loo_err.append(abs(y - pred))
    real_mae = statistics.mean(loo_err) if loo_err else 1.0
    randoms = _random_corpora(keys)
    rand_mae = []
    for rc in randoms:
        pts = []
        for n, k in sorted(rc, key=lambda x: x[0]):
            lo = 1 << (n - 1)
            width = 1 << (n - 1)
            pts.append((n, (k - lo) / width))
        errs = []
        for i, (n, y) in enumerate(pts):
            if n < 20:
                continue
            train = [(N, Y) for j, (N, Y) in enumerate(pts) if j != i]
            if len(train) < 5:
                continue
            Nm = statistics.mean(N for N, _ in train)
            Ym = statistics.mean(Y for _, Y in train)
            num = sum((N - Nm) * (Y - Ym) for N, Y in train)
            den = sum((N - Nm) ** 2 for N, _ in train)
            a = num / den if den else 0
            b = Ym - a * Nm
            errs.append(abs(y - (a * n + b)))
        if errs:
            rand_mae.append(statistics.mean(errs))
    significant = real_mae < min(rand_mae) - 0.02 if rand_mae else False
    return TheoryResult(
        "poly_tier_index",
        "Polynomial in puzzle number N",
        "Normalized key offset is predictable from tier index via low-degree poly.",
        max(0.0, (statistics.mean(rand_mae) - real_mae) / statistics.mean(rand_mae)) if significant else 0.0,
        significant,
        f"LOO linear MAE {real_mae:.4f}; random mean {statistics.mean(rand_mae):.4f}",
        {"loo_mae": real_mae, "random_mae": statistics.mean(rand_mae)},
        "Try quadratic N² and harmonic 1/N schedules.",
    )


def theory_bit_jaccard_consecutive(corp: list[tuple[int, int, str]]) -> TheoryResult:
    """Consecutive keys share unusually many bit positions (not just magnitude overlap)."""
    keys = sorted(_keys_only(corp), key=lambda x: x[0])
    jaccards = []
    for (_n1, k1), (_n2, k2) in zip(keys, keys[1:]):
        width = max(k1.bit_length(), k2.bit_length(), 1)
        mask = (1 << width) - 1
        inter = (k1 & k2).bit_count()
        union = (k1 | k2).bit_count()
        jaccards.append(inter / union if union else 0)
    real_mean = statistics.mean(jaccards)
    randoms = _random_corpora(keys)
    rand_means = []
    for rc in sorted(randoms, key=lambda x: x[0][0])[:RANDOM_TRIALS]:
        oc = sorted(rc, key=lambda x: x[0])
        js = []
        for (_, a), (_, b) in zip(oc, oc[1:]):
            w = max(a.bit_length(), b.bit_length(), 1)
            inter = (a & b).bit_count()
            union = (a | b).bit_count()
            js.append(inter / union if union else 0)
        rand_means.append(statistics.mean(js))
    significant = real_mean > statistics.mean(rand_means) + 2 * statistics.pstdev(rand_means)
    return TheoryResult(
        "bit_jaccard",
        "Consecutive bit-Jaccard overlap",
        "Keys share bit positions beyond what magnitude growth explains.",
        max(0.0, real_mean - statistics.mean(rand_means)),
        significant,
        f"mean Jaccard {real_mean:.4f}; random {statistics.mean(rand_means):.4f}",
        {"real": real_mean, "random": statistics.mean(rand_means)},
        "XOR-delta burst analysis; sparse_key_xor_tail.py.",
    )


def theory_mersenne_proximity(corp: list[tuple[int, int, str]]) -> TheoryResult:
    """k is unusually close to 2^m − 1 or 2^m + small (Mersenne-adjacent aesthetics)."""
    keys = _keys_only(corp)
    margins = []
    for n, k in keys:
        m = k.bit_length()
        dist_minus = abs(k - ((1 << m) - 1))
        dist_plus = abs(k - (1 << m))
        margins.append(min(dist_minus, dist_plus) / (1 << (n - 1)))
    real_mean = statistics.mean(margins)
    randoms = _random_corpora(keys)
    rand_means = [statistics.mean(
        min(abs(k - ((1 << k.bit_length()) - 1)), abs(k - (1 << k.bit_length()))) / (1 << (n - 1))
        for n, k in rc
    ) for rc in randoms]
    significant = real_mean < min(rand_means) - 0.01
    return TheoryResult(
        "mersenne_adjacent",
        "Mersenne-adjacent keys",
        "Creator favored keys near 2^m ± 1 (perfect-number aesthetic).",
        max(0.0, (statistics.mean(rand_means) - real_mean) / statistics.mean(rand_means)) if significant else 0.0,
        significant,
        f"mean relative margin {real_mean:.4f}; random {statistics.mean(rand_means):.4f}",
        {"real": real_mean, "random": statistics.mean(rand_means)},
        "Check 2^N - delta with small delta tied to puzzle number.",
    )


def theory_zeckendorf_sparsity(corp: list[tuple[int, int, str]]) -> TheoryResult:
    """Keys have sparse Zeckendorf (Fibonacci) representations — golden-ratio bias."""
    keys = _keys_only(corp)
    weights = [_zeckendorf_weight(k) for _n, k in keys if k > 0]
    real_mean = statistics.mean(weights) / statistics.mean(k.bit_length() for _n, k in keys if k > 0)
    randoms = _random_corpora(keys)
    rand = []
    for rc in randoms:
        ws = [_zeckendorf_weight(k) for _n, k in rc]
        rand.append(statistics.mean(ws) / statistics.mean(k.bit_length() for _n, k in rc))
    significant = abs(real_mean - statistics.mean(rand)) > 0.02
    return TheoryResult(
        "zeckendorf",
        "Zeckendorf sparsity",
        "Private keys are sparse in Fibonacci base (φ-lattice bias).",
        abs(real_mean - statistics.mean(rand)),
        significant and real_mean < statistics.mean(rand),
        f"weight/bits {real_mean:.4f}; random {statistics.mean(rand):.4f}",
        {"real": real_mean, "random": statistics.mean(rand)},
        "Compare to binary weight; golden-ratio cutting sequence.",
    )


def theory_crt_common_residue(corp: list[tuple[int, int, str]]) -> TheoryResult:
    """All keys share a hidden residue k ≡ r (mod M) for structured M (CRT secret)."""
    keys = _keys_only(corp)
    mods = [3, 5, 7, 11, 13, 17, 19, 23, 29, 31]
    best_mod = 0
    best_frac = 0.0
    best_res = 0
    for m in mods:
        residues = [k % m for _n, k in keys]
        dominant = max(set(residues), key=residues.count)
        frac = residues.count(dominant) / len(residues)
        if frac > best_frac:
            best_frac = frac
            best_mod = m
            best_res = dominant
    randoms = _random_corpora(keys)
    rand_max = 0.0
    for m in mods:
        for rc in randoms:
            residues = [k % m for _n, k in rc]
            dominant = max(set(residues), key=residues.count)
            rand_max = max(rand_max, residues.count(dominant) / len(residues))
    significant = best_frac > rand_max + 0.05
    return TheoryResult(
        "crt_residue",
        "Shared CRT residue",
        "All keys congruent mod a hidden composite M (nested Chinese remainder).",
        best_frac if significant else 0.0,
        significant,
        f"strongest bias mod {best_mod}: residue {best_res} at {best_frac:.1%}",
        {"mod": best_mod, "residue": best_res, "fraction": best_frac, "random_max": rand_max},
        "Combine moduli via CRT; test k mod product of first n primes.",
    )


def theory_collatz_stopping(corp: list[tuple[int, int, str]]) -> TheoryResult:
    """Collatz stopping time of k clusters (playful — tests arithmetic smoothness)."""
    def collatz_steps(x: int, limit: int = 10_000) -> int:
        steps = 0
        while x > 1 and steps < limit:
            x = x // 2 if x % 2 == 0 else 3 * x + 1
            steps += 1
        return steps

    keys = [(n, k) for n, k in _keys_only(corp) if n >= 20]
    real_steps = [collatz_steps(k) for _n, k in keys]
    randoms = _random_corpora(keys)
    rand_means = [statistics.mean(collatz_steps(k) for _n, k in rc) for rc in randoms]
    real_mean = statistics.mean(real_steps)
    significant = abs(real_mean - statistics.mean(rand_means)) > 50
    return TheoryResult(
        "collatz",
        "Collatz stopping time",
        "Keys chosen for short/long 3n+1 trajectories (pure speculation).",
        0.0,
        significant,
        f"mean steps {real_mean:.0f}; random {statistics.mean(rand_means):.0f}",
        {"real": real_mean, "random": statistics.mean(rand_means)},
        "Likely noise; included as a null creative control.",
    )


def theory_address_numerology(corp: list[tuple[int, int, str]]) -> TheoryResult:
    """Puzzle number N equals digital root of k or address hash (numerology channel)."""
    hits = 0
    total = 0
    for n, k, pub in corp:
        total += 1
        dr_k = k % 9 or 9
        if dr_k == n % 9 or dr_k == n:
            hits += 1
    rate = hits / total if total else 0
    significant = rate > 0.25  # well above 1/9 for mod 9
    return TheoryResult(
        "numerology_dr",
        "Digital root = puzzle tier",
        "Puzzle number encoded in digital root of private key.",
        rate,
        significant,
        f"digital-root hits {hits}/{total} ({rate:.1%})",
        {"hits": hits, "total": total},
        "Try Pythagorean numerology on addresses (NumerologyAnalyzer).",
    )


MIN_BRAINWALLET_TIER = 16


def _brainwallet_tier_hits(corp: list[tuple[int, int, str]]) -> tuple[set[int], list[dict]]:
    """Return tiers with at least one verified brainwallet/BIP39 hit (n >= MIN_BRAINWALLET_TIER)."""
    phrases = [
        lambda n: f"puzzle{n}",
        lambda n: f"puzzle {n}",
        lambda n: f"Bitcoin puzzle {n}",
        lambda n: f"btc puzzle {n}",
        lambda n: f"satoshi puzzle {n}",
        lambda n: f"private key {n}",
        lambda n: str(n),
        lambda n: f"{n}",
    ]
    modes = ("sha256", "dbl_sha256")
    tier_hits: set[int] = set()
    witnesses: list[dict] = []
    for n, k_exp, pub in corp:
        if n < MIN_BRAINWALLET_TIER:
            continue
        lo, hi = 1 << (n - 1), (1 << n) - 1
        width = hi - lo + 1
        for phrase_fn in phrases:
            msg = phrase_fn(n).encode()
            for mode in modes:
                d = hashlib.sha256(msg).digest()
                if mode == "dbl_sha256":
                    d = hashlib.sha256(d).digest()
                cand = lo + (int.from_bytes(d, "big") % width)
                if cand == k_exp and verify_private_key(cand, pub):
                    tier_hits.add(n)
                    witnesses.append({"n": n, "phrase": phrase_fn(n), "mode": mode})
                    break
            if n in tier_hits:
                break
    try:
        from weak_entropy_wallet import wordlist

        wl = wordlist()
        for n, k_exp, pub in corp:
            if n < MIN_BRAINWALLET_TIER or n > 30:
                continue
            lo, hi = 1 << (n - 1), (1 << n) - 1
            width = hi - lo + 1
            for wi in (0, 1, n % len(wl), (n * 7) % len(wl)):
                mnemonic = f"{wl[wi]} {wl[(wi + n) % len(wl)]}"
                seed = hashlib.pbkdf2_hmac("sha512", mnemonic.encode(), b"mnemonic", 2048, dklen=64)
                cand = lo + (int.from_bytes(seed[:32], "big") % width)
                if cand == k_exp and verify_private_key(cand, pub):
                    tier_hits.add(n)
                    witnesses.append({"n": n, "phrase": mnemonic, "mode": "bip39_2word"})
                    break
    except FileNotFoundError:
        pass
    return tier_hits, witnesses


def theory_brainwallet_schedule(corp: list[tuple[int, int, str]]) -> TheoryResult:
    """k_n from SHA256/brainwallet phrases indexed by puzzle tier."""
    tier_hits, witnesses = _brainwallet_tier_hits(corp)
    keys = _keys_only(corp)
    randoms = _random_corpora(keys)
    pub_by_tier = {n: pub for n, _k, pub in corp}
    rand_hits = []
    for rc in randoms:
        fake_corp = [(n, k_rand, pub_by_tier[n]) for n, k_rand in rc]
        rand_hits.append(len(_brainwallet_tier_hits(fake_corp)[0]))
    real_hits = len(tier_hits)
    significant = real_hits > 0 and real_hits > max(rand_hits, default=0)
    return TheoryResult(
        "brainwallet",
        "Brainwallet / BIP39 phrase schedule",
        "k_n = SHA256('puzzle'‖n) or short BIP39 mnemonic per tier.",
        min(1.0, real_hits / 3) if significant else 0.0,
        significant,
        f"{real_hits} tier hits (n>={MIN_BRAINWALLET_TIER}); random max {max(rand_hits, default=0)}",
        {"tier_hits": sorted(tier_hits), "witnesses": witnesses[:10]},
        "Expand phrase catalog; test Electrum version bytes + full wordlist combos.",
    )


def theory_solve_date_encoding(corp: list[tuple[int, int, str]]) -> TheoryResult:
    """Low bits of k encode solve_date ordinal or days-since-epoch from funding."""
    dated = [(n, k, pub, d) for n, k, pub, d in corpus_with_dates() if d]
    if len(dated) < 10:
        return TheoryResult(
            "solve_date",
            "Solve-date bit encoding",
            "Private key low bits encode on-chain solve/funding date.",
            0.0,
            False,
            "insufficient solve_date metadata",
            {},
            "Fetch block timestamps for first-spend txs via API.",
        )
    correlations = []
    day_hits = 0
    for n, k, _pub, ds in dated:
        dt = datetime.strptime(ds, "%Y-%m-%d")
        ordinal = dt.toordinal()
        lo = 1 << (n - 1)
        rem = k - lo
        width = 1 << (n - 1)
        frac = rem / width
        # encode day in low 16 bits hypothesis
        if (rem & 0xFFFF) == (ordinal & 0xFFFF) or (rem % 366) == (dt.timetuple().tm_yday % 366):
            day_hits += 1
        correlations.append((ordinal % 1000) / 1000.0 - frac)
    real_corr = abs(sum(correlations) / len(correlations))
    keys = _keys_only(corp)
    randoms = _random_corpora(keys)
    rand_corr = []
    for rc in randoms:
        vals = []
        for i, (n, k) in enumerate(rc):
            if i >= len(dated):
                break
            _n, _k, _p, ds = dated[i]
            dt = datetime.strptime(ds, "%Y-%m-%d")
            lo = 1 << (n - 1)
            frac = (k - lo) / (1 << (n - 1))
            vals.append((dt.toordinal() % 1000) / 1000.0 - frac)
        if vals:
            rand_corr.append(abs(sum(vals) / len(vals)))
    significant = day_hits > 3 or (rand_corr and real_corr > max(rand_corr) + 0.05)
    return TheoryResult(
        "solve_date",
        "Solve-date bit encoding",
        "Private key remainder encodes solve/funding calendar date.",
        day_hits / len(dated) if significant else 0.0,
        significant,
        f"date-pattern hits {day_hits}/{len(dated)}; mean ordinal-offset {real_corr:.4f}",
        {"day_hits": day_hits, "dated_keys": len(dated), "ordinal_offset": real_corr},
        "Pull real block timestamps for coinbase/funding txs; test UTC hour/minute.",
    )


THEORY_CHECKS = [
    theory_low_discrepancy,
    theory_benford_r1,
    theory_taxicab,
    theory_pubkey_stego,
    theory_polynomial_tier_index,
    theory_bit_jaccard_consecutive,
    theory_mersenne_proximity,
    theory_zeckendorf_sparsity,
    theory_crt_common_residue,
    theory_collatz_stopping,
    theory_address_numerology,
    theory_brainwallet_schedule,
    theory_solve_date_encoding,
]


def run_creative_theories(corp: list[tuple[int, int, str]] | None = None) -> dict:
    corp = corp or corpus()
    results = [fn(corp) for fn in THEORY_CHECKS]
    ranked = sorted(results, key=lambda r: r.signal_score, reverse=True)
    return {
        "corpus_size": len(corp),
        "theories_run": len(results),
        "results": [r.as_dict() for r in results],
        "ranked": [r.theory_id for r in ranked],
        "significant": [r.theory_id for r in ranked if r.significant],
        "top": ranked[0].as_dict() if ranked else None,
    }
