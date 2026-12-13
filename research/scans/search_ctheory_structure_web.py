#!/usr/bin/env python3
"""Internet-wide structural analogue hunt for C-Theory.

Target structure (this repo):
  k = R1^3 + C1*R1^2 + D1
  R1 = R2^3 + C2*R2^2 + Delta2
  S_L = floor(2^((N-1)/3^L))   # L = 3..8 base-3 anchor tower

This script does **not** crawl the whole web (impossible / hostile). It maintains
a curated, scored catalogue of published structures found via literature search
(arxiv, IACR ePrint, Wikipedia, ECC/Bitcoin research, OEIS) and writes a
reproducible report. Re-run after extending CATALOGUE.

Usage:
  python3 research/scans/search_ctheory_structure_web.py
  python3 research/scans/search_ctheory_structure_web.py --json-only

Writes:
  output/ctheory_structure_web_hits.{json,md}
"""
from __future__ import annotations

import argparse
import json
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT_JSON = ROOT / "output" / "ctheory_structure_web_hits.json"
OUT_MD = ROOT / "output" / "ctheory_structure_web_hits.md"

CTHEORY = {
    "identity": "k = R1^3 + C1*R1^2 + D1",
    "nested": "R1 = R2^3 + C2*R2^2 + Delta2",
    "anchors": "S_L = floor(2^((N-1)/3^L))",
    "domain": "secp256k1 / Bitcoin puzzle private-key integers",
    "empirical": "exact on 82/82 solved puzzle keys (repo backtest)",
}


@dataclass(frozen=True)
class Analogue:
    name: str
    formula: str
    same_structure: str  # yes | partial | no
    score: int  # 0-100 similarity to C-Theory nested cubic key form
    domain: str
    why: str
    urls: tuple[str, ...]
    tags: tuple[str, ...]


# Curated from multi-query web/arxiv/IACR/Bitcoin-community search (2026-07-30).
# Scores judge likeness to *nested cubic integer key decomposition*, not general usefulness.
CATALOGUE: tuple[Analogue, ...] = (
    Analogue(
        name="GLV endomorphism scalar split (secp256k1)",
        formula="k ≡ k1 + λ·k2 (mod n), λ^3≡1",
        same_structure="no",
        score=35,
        domain="ECC / Bitcoin",
        why=(
            "Strongest crypto-domain neighbour: also splits a scalar into smaller "
            "parts using a cube root of unity. Different algebra (mod n lattice / "
            "endomorphism), not integer Horner cubic k=R^3+C·R^2+D. Repo already "
            "falsifies 'GLV = C-Theory R1/R2'."
        ),
        urls=(
            "https://www.iacr.org/archive/crypto2001/21390189.pdf",
            "https://gist.github.com/paulmillr/eb670806793e84df628a7c434a873066",
            "https://eprint.iacr.org/2025/1151.pdf",
        ),
        tags=("glv", "secp256k1", "cube-root-of-unity", "scalar-split"),
    ),
    Analogue(
        name="3-dimensional GLV-style signature verification split",
        formula="0 = l0 + l1·λφ + l2·k (mod n) (ePrint 2025/1151)",
        same_structure="no",
        score=30,
        domain="ECC signatures",
        why="Extends GLV to 3D for verification speedups; still modular endomorphism split, not nested cubic integer encoding.",
        urls=("https://eprint.iacr.org/2025/1151.pdf",),
        tags=("glv", "3d-decomposition", "eprint"),
    ),
    Analogue(
        name="Horner nested polynomial form",
        formula="(((a)·x + b)·x + c)·x + d  ↔  a x^3 + b x^2 + c x + d",
        same_structure="partial",
        score=55,
        domain="numerical analysis / algebra",
        why=(
            "Syntactic nesting matches how C-Theory *writes* a cubic. Does not "
            "define a unique recursive encoding of arbitrary integers into "
            "(R,C,D) towers, nor the S_L = floor(2^((N-1)/3^L)) anchors."
        ),
        urls=(
            "https://en.wikipedia.org/wiki/Horner%27s_method",
            "https://reference.wolfram.com/legacy/v5/Add-onsLinks/StandardPackages/Algebra/Horner.html",
        ),
        tags=("horner", "nested-polynomial", "syntax"),
    ),
    Analogue(
        name="Depressed cubic / Cardano reduction",
        formula="x^3 + p x + q = 0  (via x = t - b/(3a))",
        same_structure="partial",
        score=40,
        domain="classical algebra",
        why="Canonical cubic simplification; shares cubic degree and coefficient elimination tricks, not a hierarchical private-key decomposition.",
        urls=("https://en.wikipedia.org/wiki/Cubic_equation",),
        tags=("cardano", "depressed-cubic"),
    ),
    Analogue(
        name="Decomposable polynomials (composition f = g ∘ h)",
        formula="f(x) = g(h(x)), deg≥2 factors",
        same_structure="partial",
        score=45,
        domain="arithmetic geometry / combinatorics",
        why="True hierarchical polynomial structure (arxiv 1803.08755). Composition hierarchy ≠ nested integer cubic remainder tower on puzzle keys.",
        urls=("https://ar5iv.labs.arxiv.org/html/1803.08755",),
        tags=("polynomial-composition", "arxiv"),
    ),
    Analogue(
        name="Balanced ternary (powers of 3)",
        formula="n = Σ d_i · 3^i, d_i ∈ {-1,0,1}",
        same_structure="partial",
        score=50,
        domain="numeral systems / early computing",
        why=(
            "Unique base-3 digit expansion — closest classical analogue to "
            "C-Theory's /3^L anchor tower. Digits are trits, not (R,C,Δ) cubic "
            "remainders."
        ),
        urls=(
            "https://en.wikipedia.org/wiki/Balanced_ternary",
            "https://www.americanscientist.org/article/third-base",
        ),
        tags=("ternary", "base-3", "knuth"),
    ),
    Analogue(
        name="Hybrid binary-ternary joint form (HBTNS / HBTJF)",
        formula="n as mixed sum of powers of 2 and 3 (sparse digits)",
        same_structure="partial",
        score=48,
        domain="ECC scalar multiplication",
        why="Mixed radix-2/3 recoding for faster EC scalar mul. Shares 2+3 radix theme with C-Theory anchors; not nested R^3+C R^2+D.",
        urls=("https://www.acsel-lab.com/arithmetic/arith19/papers/ARITH19_Adikari.pdf",),
        tags=("hbtns", "mixed-radix", "ecc"),
    ),
    Analogue(
        name="Denesting cubic radicals",
        formula="cbrt(a+b√p) = A + B√p under conditions",
        same_structure="no",
        score=25,
        domain="algebraic number theory",
        why="Nested cube roots / radical denesting. Algebraic nesting, not integer key hierarchy.",
        urls=("https://arxiv.org/html/2403.04776v1",),
        tags=("radicals", "denesting", "arxiv"),
    ),
    Analogue(
        name="OEIS A002813 nested cubic recurrence",
        formula="a(n)=a(n-1)^3 - 3 a(n-1)^2 + 3",
        same_structure="partial",
        score=42,
        domain="integer sequences",
        why="Recursive cubic map on a single integer sequence (Lehmer / continued cotangents). One-dimensional iteration, not multi-component (R,C,D) key encoding.",
        urls=("https://oeis.org/A002813",),
        tags=("oeis", "cubic-recurrence"),
    ),
    Analogue(
        name="secp256k1 cubic / sextic twists",
        formula="twist curves via j=0; cube/sixth-root isomorphisms",
        same_structure="no",
        score=15,
        domain="ECC attacks (dead end)",
        why="Community dead-end: twists restate the same ECDLP; no nested cubic key form (pscamillo bitcoin-puzzle-research DEAD_ENDS).",
        urls=("https://github.com/pscamillo/bitcoin-puzzle-research/blob/main/DEAD_ENDS.md",),
        tags=("twists", "dead-end", "bitcoin-puzzle"),
    ),
    Analogue(
        name="Binary cubic Diophantine equations",
        formula="a x^3 + b x^2 y + c x y^2 + d y^3 = N",
        same_structure="no",
        score=20,
        domain="number theory",
        why="Classical binary cubics / integer points on curves. Shared cubic degree only.",
        urls=(
            "https://www.cambridge.org/core/journals/mathematical-proceedings-of-the-cambridge-philosophical-society/article/how-to-solve-a-binary-cubic-equation-in-integers/3632428D7B6FD0ED55217E889583B297",
        ),
        tags=("diophantine", "binary-cubic"),
    ),
    Analogue(
        name="Cubic residues / modular cube roots",
        formula="x^3 ≡ a (mod p)",
        same_structure="no",
        score=18,
        domain="modular arithmetic / crypto primitives",
        why="Cube roots mod p; used in Tonelli-like algorithms. Not hierarchical key decomposition.",
        urls=("https://asecuritysite.com/principles_pub/q_cube",),
        tags=("cubic-residue", "modular"),
    ),
    Analogue(
        name="Pollard kangaroo / SOTA ECDLP solvers",
        formula="~K √w group ops on interval width w",
        same_structure="no",
        score=10,
        domain="Bitcoin puzzle tooling",
        why="Search algorithm C-Theory *feeds*, not a structural encoding of k. No nested cubic identity.",
        urls=(
            "https://github.com/RetiredC/Kang-1/",
            "https://github.com/bigvito19/PSCKangaroo",
        ),
        tags=("kangaroo", "ecdlp", "solver"),
    ),
    Analogue(
        name="Bitcoin puzzle community 'hidden key structure' claims",
        formula="(assorted ad-hoc formulas on Bitcointalk)",
        same_structure="no",
        score=5,
        domain="forum speculation",
        why=(
            "No published match for this repo's five-level cubic hierarchy with "
            "82-key backtest. Forum posts propose various formulas; none match "
            "k=R1^3+C1 R1^2+D1 nested with S_L anchors."
        ),
        urls=("https://bitcointalk.org/index.php?topic=1306983.0",),
        tags=("bitcointalk", "speculation"),
    ),
)


def render_md(rows: list[Analogue], generated_at: str) -> str:
    ranked = sorted(rows, key=lambda a: (-a.score, a.name))
    lines = [
        "# C-Theory structural analogues — internet literature hunt",
        "",
        f"Generated: `{generated_at}`",
        "",
        "## Target (this repository)",
        "",
        f"- `{CTHEORY['identity']}`",
        f"- `{CTHEORY['nested']}`",
        f"- `{CTHEORY['anchors']}`",
        f"- Domain: {CTHEORY['domain']}",
        f"- Empirical: {CTHEORY['empirical']}",
        "",
        "## Method note",
        "",
        "Exhaustive crawl of 'the entire internet' is not feasible (and many "
        "archives ban bulk scrapers). This report is a **curated multi-source "
        "literature search**: arXiv, IACR ePrint, Wikipedia, ECC implementation "
        "notes, OEIS, Bitcoin-puzzle GitHub/Bitcointalk, plus the bitsavers "
        "IndexByDate agent. Scores rate likeness to nested cubic *integer key* "
        "decomposition — not general crypto usefulness.",
        "",
        "## Verdict",
        "",
        "**No published structure found that is the same as C-Theory.** Closest "
        "partial analogues are Horner nesting (syntax), balanced ternary / "
        "mixed binary-ternary radices (base-3 anchors), and polynomial "
        "composition hierarchies. Closest crypto neighbour is GLV (cube root of "
        "unity scalar split) — already distinguished in-repo as different math.",
        "",
        "| same_structure | count |",
        "| --- | ---: |",
        f"| yes | {sum(1 for a in rows if a.same_structure == 'yes')} |",
        f"| partial | {sum(1 for a in rows if a.same_structure == 'partial')} |",
        f"| no | {sum(1 for a in rows if a.same_structure == 'no')} |",
        "",
        "## Ranked catalogue",
        "",
    ]
    for i, a in enumerate(ranked, 1):
        lines.append(f"### {i}. {a.name} — score {a.score}/100, same_structure=`{a.same_structure}`")
        lines.append("")
        lines.append(f"- Formula: `{a.formula}`")
        lines.append(f"- Domain: {a.domain}")
        lines.append(f"- Tags: {', '.join(a.tags)}")
        lines.append(f"- Why: {a.why}")
        for u in a.urls:
            lines.append(f"- {u}")
        lines.append("")
    lines.append("## Gaps / next places to look")
    lines.append("")
    lines.append("- Semantic Scholar / OpenAlex citation graphs around 'decomposable polynomials' + 'integer encoding'.")
    lines.append("- Historical Soviet ternary machines (Setun) manuals beyond bitsavers for radix-3 encodings.")
    lines.append("- Formalise C-Theory as a unique radix/Horner hybrid and search for 'nested Horner integer codes'.")
    lines.append("")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out-json", type=Path, default=OUT_JSON)
    parser.add_argument("--out-md", type=Path, default=OUT_MD)
    parser.add_argument("--json-only", action="store_true")
    args = parser.parse_args(argv)

    generated_at = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    rows = list(CATALOGUE)
    payload = {
        "meta": {
            "generated_at": generated_at,
            "target": CTHEORY,
            "count": len(rows),
            "same_structure_yes": sum(1 for a in rows if a.same_structure == "yes"),
            "same_structure_partial": sum(1 for a in rows if a.same_structure == "partial"),
            "same_structure_no": sum(1 for a in rows if a.same_structure == "no"),
            "best_score": max(a.score for a in rows),
            "best_name": max(rows, key=lambda a: a.score).name,
            "conclusion": (
                "No identical published structure found. Best partial: Horner nesting "
                f"(score {max(a.score for a in rows if a.same_structure == 'partial')}). "
                "Best crypto neighbour: GLV (different math)."
            ),
        },
        "analogues": [asdict(a) for a in sorted(rows, key=lambda a: (-a.score, a.name))],
    }
    # dataclasses with tuples → convert urls/tags to lists for JSON
    for item in payload["analogues"]:
        item["urls"] = list(item["urls"])
        item["tags"] = list(item["tags"])

    args.out_json.parent.mkdir(parents=True, exist_ok=True)
    args.out_json.write_text(json.dumps(payload, indent=2) + "\n")
    if not args.json_only:
        args.out_md.write_text(render_md(rows, generated_at))
    print(payload["meta"]["conclusion"])
    print(f"Wrote {args.out_json}")
    if not args.json_only:
        print(f"Wrote {args.out_md}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
