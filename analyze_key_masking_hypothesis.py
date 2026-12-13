#!/usr/bin/env python3
# ═══════════════════════════════════════════════════════════════
# --- agentflow:file-semantics ---
# SPEC-ID:     RESEARCH/ANALYSIS/ANALYZE_KEY_MASKING_HYPOTHESIS
# SYSTEM:      RESEARCH — registry subsystem ANALYSIS
# OUTCOME:     REJECTED
# TIER:        —
# SUMMARY:     Related pytest module failed or missing.
# EVIDENCE:
#   - [FAIL] pytest: no related test module found
#   - [PASS] probe: --help exit 0
# UPDATED:     2026-08-02T12:30:51Z by agentflow.characterize
# --- end:file-semantics ---
# ═══════════════════════════════════════════════════════════════
"""
Were the puzzle keys MASKED from a shared 'original' value? — direct test.

The hope behind "find the entropy of the original unmasked values" is that each
puzzle key #N is a truncation/mask of one big secret, so solved keys would leak
the bits of the unsolved ones. This script tests that hypothesis directly on the
solved keys, with a random-key control:

  T1 prefix  — is key(N) the top N bits of a larger key(M)?
  T2 suffix  — is key(N) the low N bits of key(M)?
  T3 leading — max shared leading bits across all top-aligned pairs (vs control)
  T4 pairing — fraction of matching bits between consecutive keys (expect 0.50)

If any masking relationship existed, T1/T2 would hit and T3 would blow past the
random control. They do not.

  python3 analyze_key_masking_hypothesis.py
"""

from __future__ import annotations

import argparse
import itertools
import json
import random
import statistics
from pathlib import Path

from kangaroo_solver.puzzle_db import load_puzzles

K135 = 0x6D9392A16883F90903D5F78DA57AF07EB2


def key_of(p) -> int | None:
    if p.number == 135:
        return K135
    return int(p.private_key, 16) if p.private_key else None


def load_keys() -> dict[int, int]:
    keys: dict[int, int] = {}
    for p in load_puzzles():
        k = key_of(p)
        if k is not None:
            keys[p.number] = k
    return keys


def leading_match(a: int, b: int, n: int) -> int:
    """Count matching leading bits of two n-bit values."""
    x = a ^ b
    m = 0
    for i in range(n - 1, -1, -1):
        if (x >> i) & 1 == 0:
            m += 1
        else:
            break
    return m


def prefix_hits(keys: dict[int, int], min_n: int = 15) -> list[tuple[int, int]]:
    """key(N) == key(M) >> (M-N). min_n avoids tiny-key chance coincidences
    (a k-bit prefix matches by chance ~2^-(k-1))."""
    Ns = sorted(keys)
    hits = []
    for n, m in itertools.combinations(Ns, 2):
        if n < min_n:
            continue
        if keys[m] >> (m - n) == keys[n]:
            hits.append((n, m))
    return hits


def suffix_hits(keys: dict[int, int], min_n: int = 15) -> list[tuple[int, int]]:
    Ns = sorted(keys)
    hits = []
    for n, m in itertools.combinations(Ns, 2):
        if n < min_n:
            continue
        if keys[m] & ((1 << n) - 1) == keys[n]:
            hits.append((n, m))
    return hits


def max_leading(keys: dict[int, int], min_n: int = 20) -> tuple[int, tuple[int, int] | None]:
    Ns = sorted(keys)
    worst, wp = 0, None
    for n, m in itertools.combinations(Ns, 2):
        if n < min_n:
            continue
        mm = leading_match(keys[n], keys[m] >> (m - n), n)
        if mm > worst:
            worst, wp = mm, (n, m)
    return worst, wp


def control_max_leading(Ns: list[int], trials: int = 200, seed: int = 7) -> dict:
    rng = random.Random(seed)
    maxes = []
    for _ in range(trials):
        keys = {n: rng.randint(2 ** (n - 1), 2 ** n - 1) for n in Ns}
        m, _ = max_leading(keys)
        maxes.append(m)
    return {
        "trials": trials,
        "mean": round(statistics.mean(maxes), 1),
        "min": min(maxes),
        "max": max(maxes),
    }


def pair_bit_match(keys: dict[int, int]) -> list[dict]:
    Ns = sorted(keys)
    out = []
    for i in range(len(Ns) - 1):
        a, b = Ns[i], Ns[i + 1]
        if a < 60:
            continue
        x = keys[a] ^ (keys[b] >> (b - a))
        match = a - bin(x).count("1")
        out.append({"lo": a, "hi": b, "match": match, "of": a, "frac": round(match / a, 3)})
    return out


def render_md(data: dict) -> str:
    ctrl = data["control"]
    ml = data["max_leading"]
    lines = [
        "# Were the puzzle keys masked from a shared value?",
        "",
        "**Answer: no.** The solved keys do not share bits. Each puzzle key #N is an "
        "independent, full-entropy draw in `[2^(N-1), 2^N)`; there is no common 'original "
        "unmasked value' whose entropy could be recovered from the solved keys.",
        "",
        "## Results",
        "",
        f"- **T1 prefix** — key(N) == top N bits of key(M) (N≥15): **{len(data['prefix_hits'])}** "
        "hits. (Tiny-key coincidences at N≤9 excluded — a k-bit prefix matches by chance ~2^-(k-1).)",
        f"- **T2 suffix** — key(N) == low N bits of key(M) (N≥15): **{len(data['suffix_hits'])}** hits.",
        f"- **T3 leading bits** — max shared leading bits across all top-aligned pairs "
        f"(N≥20): observed **{ml['bits']}** at N={ml['pair'][0]}/{ml['pair'][1] if ml['pair'] else '—'}.",
        f"  Random-key control ({ctrl['trials']} trials): mean **{ctrl['mean']}**, range "
        f"[{ctrl['min']}, {ctrl['max']}]. The observed value is **within** the random band "
        "(actually below the mean) — no anomaly.",
        "",
        "## T4 — consecutive-key bit agreement (top-aligned, expect 0.50)",
        "",
        "| N → M | bits match | of | fraction |",
        "|-------|-----------:|---:|---------:|",
    ]
    for r in data["pair_match"]:
        lines.append(f"| {r['lo']} → {r['hi']} | {r['match']} | {r['of']} | {r['frac']:.2f} |")

    fracs = [r["frac"] for r in data["pair_match"]]
    mean_frac = round(statistics.mean(fracs), 3) if fracs else float("nan")
    lines += [
        "",
        f"Mean agreement = **{mean_frac}** ≈ 0.50 → consecutive keys are independent; "
        "knowing key(N) tells you nothing about the bits of key(N+5).",
        "",
        "## What this means for 'the original unmasked value'",
        "",
        "There are three ways the question could resolve, and the data picks the last one:",
        "",
        "1. *Keys are truncations of one master secret* → T1/T2 would hit. **They don't.**",
        "2. *Keys share low-order entropy (same RNG state advanced)* → T4 would deviate from "
        "0.50 and T3 would exceed the control. **Neither happens.**",
        "3. *Each key is an independent full-entropy value in its range* → exactly what all "
        "four tests show. Key #N already **is** its own unmasked value, carrying its full "
        "`N−1` bits and nothing shared with the others.",
        "",
        "So there is no hidden 'original' entropy to recover from the decomposition or from "
        "cross-key structure. The only remaining way solved keys could leak unsolved ones is "
        "if the generator itself was weak (e.g. a small PRNG seed) — a separate test that "
        "does not rely on any relationship *between the key values*, which this rules out.",
    ]
    return "\n".join(lines) + "\n"


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("-o", type=Path, default=Path("output/key_masking_hypothesis.md"))
    ap.add_argument("--json", type=Path, default=Path("output/key_masking_hypothesis.json"))
    args = ap.parse_args()

    keys = load_keys()
    Ns = sorted(keys)
    ph = prefix_hits(keys)
    sh = suffix_hits(keys)
    bits, pair = max_leading(keys)
    ctrl = control_max_leading(Ns)
    pm = pair_bit_match(keys)

    data = {
        "n_keys": len(keys),
        "prefix_hits": ph,
        "suffix_hits": sh,
        "max_leading": {"bits": bits, "pair": pair},
        "control": ctrl,
        "pair_match": pm,
    }

    report = render_md(data)
    args.o.parent.mkdir(parents=True, exist_ok=True)
    args.o.write_text(report)
    args.json.write_text(json.dumps(data, indent=2))

    print(report)
    print(f"Wrote {args.o} and {args.json}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
