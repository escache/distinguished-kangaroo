#!/usr/bin/env python3
"""Search for an algebraic relation between Puzzle #160 and the Block 1 key.

Four unknown scalars sit behind two manual-nonce ECDSA signatures:

    w      Block 1 coinbase key   (W = w·G, Aranyn nonce)
    d_a    Aranyn signer key      (P_a = d_a·G),  w ≡ A_a + B_a·d_a  (mod n)
    k      Puzzle #160 key        (K = k·G, user-signature nonce)
    d_u    user signer key        (P_u = d_u·G), k ≡ A_u + B_u·d_u  (mod n)

Both signer keys are affine in (w, k), so *every* linear relation among the four
scalars collapses to

    α·w + β·k + γ ≡ 0   (mod n)

which is testable on public data alone: α·W + β·K = −γ·G. This program sweeps
(α, β) over a small-integer grid plus structured multipliers (powers of two, the
GLV endomorphism λ, the signature constants and their inverses) and looks the
resulting point up in a precomputed table of γ·G for |γ| ≤ 2^gamma_bits, with an
optional BSGS extension to larger γ (the negated multiplier pair covers the
opposite sign).

A hit would collapse the two ECDLPs into one (solve either key, get the other
for free); a miss bounds the relation space that has been ruled out.

Usage:
  python3 search_160_block1_relation.py
  python3 search_160_block1_relation.py --grid 128 --gamma-bits 20
  python3 search_160_block1_relation.py --gamma-bits 20 --deep-gamma-bits 30
"""

from __future__ import annotations

import argparse
import hashlib
import json
import time
from dataclasses import dataclass, field
from pathlib import Path

from kangaroo_solver import block1, user_signature
from kangaroo_solver.secp256k1 import (
    N,
    P,
    compress_pubkey,
    decompress_pubkey,
    point_add,
    scalar_mul,
)

Point = tuple[int, int]

# secp256k1 GLV endomorphism: λ³ ≡ 1 (mod n), (β·x, y) = λ·(x, y)
LAMBDA = 0x5363AD4CC05C30E0A5261C028812645A122E22EA20816678DF02967C1B23BD72
BETA = 0x7AE96A2B657C07106E64479EAC3434E99CF0497512F58995C1396C28719501EE


@dataclass(frozen=True)
class Multiplier:
    label: str
    value: int


@dataclass(frozen=True)
class Relation:
    """α·w + β·k + γ ≡ 0 (mod n)."""

    alpha: int
    beta: int
    gamma: int
    alpha_label: str
    beta_label: str
    gamma_label: str

    def as_dict(self) -> dict:
        return {
            "alpha": hex(self.alpha),
            "beta": hex(self.beta),
            "gamma": hex(self.gamma),
            "alpha_label": self.alpha_label,
            "beta_label": self.beta_label,
            "gamma_label": self.gamma_label,
            "equation": f"{self.alpha_label}·w + {self.beta_label}·k + {self.gamma_label} ≡ 0 (mod n)",
        }


@dataclass
class SearchReport:
    pairs_tested: int = 0
    gamma_table_size: int = 0
    gamma_bits: int = 0
    deep_gamma_bits: int = 0
    grid: int = 0
    multipliers: int = 0
    elapsed_s: float = 0.0
    hits: list[Relation] = field(default_factory=list)
    structural: list[dict] = field(default_factory=list)
    named_checks: list[dict] = field(default_factory=list)


def scalar_mul_signed(value: int, point: Point) -> Point | None:
    return scalar_mul(value % N, point)


# ---------------------------------------------------------------- multipliers


def structured_multipliers() -> list[Multiplier]:
    """Non-small multipliers a puzzle designer might plausibly use."""
    out: list[Multiplier] = []

    def add(label: str, value: int) -> None:
        value %= N
        if value:
            out.append(Multiplier(label, value))

    for t in range(1, 161):
        add(f"2^{t}", 1 << t)
        add(f"-2^{t}", -(1 << t))
        add(f"2^-{t}", pow(1 << t, -1, N))
        add(f"-2^-{t}", -pow(1 << t, -1, N))

    add("lambda", LAMBDA)
    add("lambda^2", LAMBDA * LAMBDA)
    add("-lambda", -LAMBDA)
    add("-lambda^2", -(LAMBDA * LAMBDA))

    for name, value in (
        ("A_aranyn", block1.A),
        ("B_aranyn", block1.B),
        ("A_user", user_signature.A),
        ("B_user", user_signature.B),
    ):
        add(name, value)
        add(f"-{name}", -value)
        add(f"{name}^-1", pow(value, -1, N))
        add(f"-{name}^-1", -pow(value, -1, N))

    return out


def multiplier_set(grid: int, structured: bool = True) -> list[Multiplier]:
    """Small integers ±1..grid (plus 0) and, optionally, structured multipliers.

    Integer pairs (α, β) also cover every rational ratio α/β, so scanning the
    grid is equivalent to scanning rational slopes with numerator and
    denominator bounded by `grid`.
    """
    seen: dict[int, Multiplier] = {}

    def add(mult: Multiplier) -> None:
        seen.setdefault(mult.value % N, mult)

    add(Multiplier("0", 0))
    for i in range(1, grid + 1):
        add(Multiplier(str(i), i % N))
        add(Multiplier(str(-i), (-i) % N))
    if structured:
        for mult in structured_multipliers():
            add(mult)
    return list(seen.values())


# --------------------------------------------------------------- gamma tables


def structured_gammas() -> list[tuple[str, int]]:
    """Offsets worth testing beyond the contiguous small-|γ| table."""
    out: list[tuple[str, int]] = []
    for t in range(1, 256):
        out.append((f"2^{t}", 1 << t))
        out.append((f"2^{t}-1", (1 << t) - 1))
    out.extend(
        [
            ("n/2", N // 2),
            ("puzzle160_range_min", user_signature.RANGE_MIN),
            ("puzzle160_range_max", user_signature.RANGE_MAX),
            ("trailing_138", block1.TRAILING_138),
            ("block1_r", block1.R),
            ("block1_s", block1.S),
            ("block1_z", block1.Z),
            ("user_r", user_signature.R),
            ("user_s", user_signature.S),
            ("user_z", user_signature.Z),
            ("A_aranyn", block1.A),
            ("B_aranyn", block1.B),
            ("A_user", user_signature.A),
            ("B_user", user_signature.B),
        ]
    )
    return out


def build_gamma_table(bits: int, verbose: bool = False) -> tuple[dict[int, int], dict[int, str]]:
    """x(γ·G) → γ for 1 ≤ γ ≤ 2^bits, plus a label map for structured γ.

    x(γ·G) == x(−γ·G), so one table entry covers both signs; the sign is
    resolved by comparing the full point at lookup time.
    """
    table: dict[int, int] = {}
    labels: dict[int, str] = {}
    generator = scalar_mul(1)
    assert generator is not None

    current: Point | None = None
    total = 1 << bits
    t0 = time.time()
    for gamma in range(1, total + 1):
        current = point_add(current, generator)
        if current is None:
            continue
        table.setdefault(current[0], gamma)
        if verbose and gamma % 100_000 == 0:
            print(f"  gamma table {gamma:,}/{total:,} ({time.time() - t0:.0f}s)", flush=True)

    for label, gamma in structured_gammas():
        point = scalar_mul(gamma % N)
        if point is None:
            continue
        table.setdefault(point[0], gamma % N)
        labels.setdefault(point[0], label)
    return table, labels


# ------------------------------------------------------------------- searches


def verify_relation(relation: Relation, point_w: Point, point_k: Point) -> bool:
    """Independent check that α·W + β·K + γ·G is the point at infinity."""
    total = point_add(
        point_add(scalar_mul_signed(relation.alpha, point_w), scalar_mul_signed(relation.beta, point_k)),
        scalar_mul(relation.gamma % N),
    )
    return total is None


def _resolve_gamma(point: Point, gamma: int) -> int:
    """Given α·W + β·K = point and x(±γ·G) == x(point), return the signed γ."""
    positive = scalar_mul(gamma % N)
    return (-gamma) % N if positive == point else gamma % N


def search_linear_relations(
    point_w: Point,
    point_k: Point,
    multipliers: list[Multiplier],
    table: dict[int, int],
    labels: dict[int, str],
    deep_gamma_bits: int = 0,
    gamma_bits: int = 0,
    verbose: bool = False,
) -> tuple[list[Relation], int]:
    """Sweep α·W + β·K against the γ·G table. Returns (hits, pairs tested)."""
    alpha_points = {mult.value: scalar_mul_signed(mult.value, point_w) for mult in multipliers}
    beta_points = {mult.value: scalar_mul_signed(mult.value, point_k) for mult in multipliers}

    giant_steps = 0
    giant_point: Point | None = None
    if deep_gamma_bits > gamma_bits:
        giant_steps = 1 << (deep_gamma_bits - gamma_bits)
        giant_point = scalar_mul(1 << gamma_bits)

    hits: list[Relation] = []
    pairs = 0
    t0 = time.time()
    for alpha in multipliers:
        pa = alpha_points[alpha.value]
        for beta in multipliers:
            if alpha.value == 0 and beta.value == 0:
                continue
            pairs += 1
            point = point_add(pa, beta_points[beta.value])
            if point is None:
                hits.append(Relation(alpha.value, beta.value, 0, alpha.label, beta.label, "0"))
                continue

            gamma = table.get(point[0])
            if gamma is not None:
                signed = _resolve_gamma(point, gamma)
                hits.append(
                    Relation(
                        alpha.value,
                        beta.value,
                        signed,
                        alpha.label,
                        beta.label,
                        labels.get(point[0], str(gamma if signed == gamma % N else -gamma)),
                    )
                )
                continue

            if giant_steps and giant_point is not None:
                cursor = point
                for step in range(1, giant_steps + 1):
                    cursor = point_add(cursor, giant_point)
                    if cursor is None:
                        hits.append(
                            Relation(
                                alpha.value,
                                beta.value,
                                (step << gamma_bits) % N,
                                alpha.label,
                                beta.label,
                                f"{step}·2^{gamma_bits}",
                            )
                        )
                        break
                    small = table.get(cursor[0])
                    if small is None:
                        continue
                    signed_small = _resolve_gamma(cursor, small)
                    signed = (signed_small + (step << gamma_bits)) % N
                    hits.append(
                        Relation(alpha.value, beta.value, signed, alpha.label, beta.label, f"±{small}+{step}·2^{gamma_bits}")
                    )
                    break
        if verbose:
            print(f"  swept α={alpha.label} ({pairs:,} pairs, {time.time() - t0:.0f}s)", flush=True)

    return [hit for hit in hits if verify_relation(hit, point_w, point_k)], pairs


def named_relation_checks(point_w: Point, point_k: Point) -> list[dict]:
    """Explicit hypotheses about how the two puzzles could be tied together."""
    b_aranyn_inv = pow(block1.B, -1, N)
    b_user_inv = pow(user_signature.B, -1, N)

    # Each scalar as (coefficient on w, coefficient on k, constant), mod n.
    scalars = {
        "w": (1, 0, 0),
        "d_aranyn": (b_aranyn_inv, 0, (-block1.A * b_aranyn_inv) % N),
        "k160": (0, 1, 0),
        "d_user": (0, b_user_inv, (-user_signature.A * b_user_inv) % N),
    }

    checks: list[dict] = []
    names = list(scalars)
    for i, left in enumerate(names):
        for right in names[i + 1 :]:
            la, lb, lc = scalars[left]
            ra, rb, rc = scalars[right]
            relation = Relation(
                (la - ra) % N,
                (lb - rb) % N,
                (lc - rc) % N,
                f"[{left}-{right}]w",
                f"[{left}-{right}]k",
                f"[{left}-{right}]const",
            )
            checks.append(
                {
                    "hypothesis": f"{left} == {right}",
                    "holds": verify_relation(relation, point_w, point_k),
                }
            )
    return checks


def structural_notes(point_w: Point, point_k: Point) -> list[dict]:
    """Byte/field-level comparisons of the two public keys (non-algebraic)."""
    xw, xk = point_w[0], point_k[0]
    xor = xw ^ xk
    notes = [
        {"check": "x160 == xblock1", "result": xw == xk},
        {"check": "popcount(x160 ^ xblock1)", "result": bin(xor).count("1")},
        {"check": "x160 ^ xblock1", "result": hex(xor)},
        {"check": "(x160 - xblock1) mod p", "result": hex((xk - xw) % P)},
        {"check": "(x160 / xblock1) mod p", "result": hex((xk * pow(xw, -1, P)) % P)},
        {"check": "x160 == beta·xblock1 (GLV image)", "result": xk == (BETA * xw) % P},
        {"check": "xblock1 == beta·x160 (GLV image)", "result": xw == (BETA * xk) % P},
        {
            "check": "sha256(xblock1) == x160",
            "result": int.from_bytes(hashlib.sha256(xw.to_bytes(32, "big")).digest(), "big") == xk,
        },
        {
            "check": "sha256(x160) == xblock1",
            "result": int.from_bytes(hashlib.sha256(xk.to_bytes(32, "big")).digest(), "big") == xw,
        },
        {
            "check": "byte-reverse(xblock1) == x160",
            "result": int.from_bytes(xw.to_bytes(32, "big")[::-1], "big") == xk,
        },
    ]
    return notes


def relation_implication(relation: Relation) -> dict:
    """What a hit would buy: which ECDLP collapses into which."""
    implication: dict = {"relation": relation.as_dict()}
    if relation.alpha and relation.beta:
        implication["reduction"] = (
            "solving either key yields the other instantly: "
            "k ≡ -(α·w + γ)/β and w ≡ -(β·k + γ)/α (mod n)"
        )
        beta_inv = pow(relation.beta, -1, N)
        implication["k_from_w"] = {
            "coefficient": hex((-relation.alpha * beta_inv) % N),
            "offset": hex((-relation.gamma * beta_inv) % N),
        }
    elif relation.beta:
        implication["reduction"] = "Puzzle #160 key is determined outright: k ≡ -γ/β (mod n)"
        implication["k"] = hex((-relation.gamma * pow(relation.beta, -1, N)) % N)
    elif relation.alpha:
        implication["reduction"] = "Block 1 key is determined outright: w ≡ -γ/α (mod n)"
        implication["w"] = hex((-relation.gamma * pow(relation.alpha, -1, N)) % N)
    return implication


# --------------------------------------------------------------------- report


def build_report(report: SearchReport) -> dict:
    return {
        "targets": {
            "block1_pubkey": block1.PUBLIC_KEY_COMPRESSED,
            "block1_signer_pubkey": block1.SIGNER_PUBLIC_KEY,
            "puzzle160_pubkey": user_signature.NONCE_PUBLIC_KEY,
            "puzzle160_signer_pubkey": user_signature.SIGNER_PUBLIC_KEY,
            "puzzle160_range": [hex(user_signature.RANGE_MIN), hex(user_signature.RANGE_MAX)],
        },
        "model": {
            "unknowns": ["w (block1)", "d_aranyn", "k (puzzle #160)", "d_user"],
            "signature_bindings": [
                "w ≡ A_aranyn + B_aranyn·d_aranyn (mod n)",
                "k ≡ A_user + B_user·d_user (mod n)",
            ],
            "searched_form": "α·w + β·k + γ ≡ 0 (mod n)  ⇔  α·W + β·K = −γ·G",
        },
        "search_space": {
            "grid": report.grid,
            "multipliers": report.multipliers,
            "pairs_tested": report.pairs_tested,
            "gamma_bits": report.gamma_bits,
            "deep_gamma_bits": report.deep_gamma_bits,
            "gamma_table_size": report.gamma_table_size,
            "elapsed_s": round(report.elapsed_s, 1),
        },
        "named_checks": report.named_checks,
        "structural": report.structural,
        "hits": [relation_implication(hit) for hit in report.hits],
        "conclusion": (
            "relation found — see hits"
            if report.hits
            else (
                "No linear relation α·w + β·k + γ ≡ 0 exists within the searched space. "
                "The two ECDLPs remain independent; #160 and Block 1 must be solved separately."
            )
        ),
    }


def render_markdown(payload: dict, json_path: str = "output/relation_160_block1.json") -> str:
    space = payload["search_space"]
    lines = [
        "# Puzzle #160 ↔ Block 1 relation search",
        "",
        "Both puzzles are manual-nonce ECDSA signatures, so their signer keys are affine",
        "in the two nonce keys. Every linear relation therefore reduces to",
        "`α·w + β·k + γ ≡ 0 (mod n)`, testable on public keys alone via `α·W + β·K = −γ·G`.",
        "",
        "## Search space",
        "",
        f"- Small-integer grid: ±1..{space['grid']} (covers all rational slopes with terms ≤ {space['grid']})",
        f"- Multipliers per side: {space['multipliers']:,} (grid + powers of two, λ, signature constants, inverses)",
        f"- (α, β) pairs tested: {space['pairs_tested']:,}",
        f"- |γ| covered: ≤ 2^{space['gamma_bits']}"
        + (f" contiguous, extended by BSGS to 2^{space['deep_gamma_bits']}" if space["deep_gamma_bits"] else "")
        + f" (+{len(structured_gammas())} structured offsets)",
        f"- Runtime: {space['elapsed_s']}s",
        "",
        "## Named hypotheses",
        "",
    ]
    for check in payload["named_checks"]:
        lines.append(f"- `{check['hypothesis']}`: {'HOLDS' if check['holds'] else 'ruled out'}")
    lines += ["", "## Public-key structure (non-algebraic)", ""]
    for note in payload["structural"]:
        lines.append(f"- `{note['check']}`: {note['result']}")
    lines += ["", "## Result", ""]
    if payload["hits"]:
        for hit in payload["hits"]:
            lines.append(f"- **{hit['relation']['equation']}** — {hit.get('reduction', '')}")
    else:
        lines.append(payload["conclusion"])
    lines += ["", f"Machine-readable: `{json_path}`", ""]
    return "\n".join(lines)


# ------------------------------------------------------------------------ CLI


def run_search(
    grid: int = 64,
    gamma_bits: int = 18,
    deep_gamma_bits: int = 0,
    structured: bool = True,
    verbose: bool = True,
) -> SearchReport:
    point_w = decompress_pubkey(block1.PUBLIC_KEY_COMPRESSED)
    point_k = decompress_pubkey(user_signature.NONCE_PUBLIC_KEY)

    multipliers = multiplier_set(grid, structured=structured)
    if verbose:
        print(f"Block 1 W      : {compress_pubkey(point_w)}", flush=True)
        print(f"Puzzle #160 K  : {compress_pubkey(point_k)}", flush=True)
        print(f"Multipliers    : {len(multipliers):,} per side", flush=True)
        print(f"Gamma table    : 2^{gamma_bits} entries (building…)", flush=True)

    t0 = time.time()
    table, labels = build_gamma_table(gamma_bits, verbose=verbose)
    if verbose:
        print(f"  built {len(table):,} entries in {time.time() - t0:.0f}s", flush=True)
        print("Sweeping (α, β)…", flush=True)

    hits, pairs = search_linear_relations(
        point_w,
        point_k,
        multipliers,
        table,
        labels,
        deep_gamma_bits=deep_gamma_bits,
        gamma_bits=gamma_bits,
        verbose=False,
    )
    elapsed = time.time() - t0

    return SearchReport(
        pairs_tested=pairs,
        gamma_table_size=len(table),
        gamma_bits=gamma_bits,
        deep_gamma_bits=deep_gamma_bits,
        grid=grid,
        multipliers=len(multipliers),
        elapsed_s=elapsed,
        hits=hits,
        structural=structural_notes(point_w, point_k),
        named_checks=named_relation_checks(point_w, point_k),
    )


def main() -> int:
    parser = argparse.ArgumentParser(description="Search for a Puzzle #160 ↔ Block 1 relation")
    parser.add_argument("--grid", type=int, default=64, help="small-integer multiplier bound")
    parser.add_argument("--gamma-bits", type=int, default=18, help="contiguous |γ| coverage (2^bits)")
    parser.add_argument(
        "--deep-gamma-bits",
        type=int,
        default=0,
        help="extend |γ| coverage to 2^bits by BSGS giant steps (slow)",
    )
    parser.add_argument("--no-structured", action="store_true", help="grid multipliers only")
    parser.add_argument("--json", default="output/relation_160_block1.json")
    parser.add_argument("--md", default="output/relation_160_block1.md")
    parser.add_argument("--quiet", action="store_true")
    args = parser.parse_args()

    report = run_search(
        grid=args.grid,
        gamma_bits=args.gamma_bits,
        deep_gamma_bits=args.deep_gamma_bits,
        structured=not args.no_structured,
        verbose=not args.quiet,
    )
    payload = build_report(report)

    print(json.dumps({"search_space": payload["search_space"], "conclusion": payload["conclusion"]}, indent=2))
    for hit in payload["hits"]:
        print(f"*** RELATION: {hit['relation']['equation']}")

    for path_str, text in (
        (args.json, json.dumps(payload, indent=2) + "\n"),
        (args.md, render_markdown(payload, args.json)),
    ):
        if not path_str:
            continue
        path = Path(path_str)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)
        print(f"Wrote {path}")

    return 0 if report.hits else 1


if __name__ == "__main__":
    raise SystemExit(main())
