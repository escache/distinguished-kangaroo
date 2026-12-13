#!/usr/bin/env python3
"""Search bitsavers.org for C-Theory and structurally similar material.

Bitsavers asks visitors **not** to recursively wget/crawl the archive (Wget is
banned as of 2026). This agent:

1. Downloads only published ``IndexByDate.txt`` files (RSS/index sources).
2. Greps filenames for C-Theory and structural-analogue terms.
3. Optionally fetches small ``_text`` sidecars for cubic hits (not PDFs).
4. Classifies hits vs C-Theory's nested-cubic structure
   ``k = R₁³ + C₁·R₁² + D₁`` with base-3 anchor tower ``S_ℓ = ⌊2^((N-1)/3^ℓ)⌋``.

Usage:
  python3 research/scans/search_bitsavers_ctheory.py
  python3 research/scans/search_bitsavers_ctheory.py --deep
  python3 research/scans/search_bitsavers_ctheory.py --cache-only
  python3 research/scans/search_bitsavers_ctheory.py --index-dir tests/fixtures/bitsavers

Writes:
  output/bitsavers_ctheory_hits.{json,md}
  output/bitsavers_cache/<hierarchy>_IndexByDate.txt
  output/bitsavers_ctheory_docs/   (with --deep)
"""
from __future__ import annotations

import argparse
import json
import re
import time
import urllib.error
import urllib.request
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT_JSON = ROOT / "output" / "bitsavers_ctheory_hits.json"
OUT_MD = ROOT / "output" / "bitsavers_ctheory_hits.md"
DEFAULT_CACHE = ROOT / "output" / "bitsavers_cache"
DOCS_DIR = ROOT / "output" / "bitsavers_ctheory_docs"

UA = (
    "distinguished-kangaroo-research/1.0 "
    "(IndexByDate + optional small _text sidecars; no recursive crawl)"
)

BASES = [
    "https://bitsavers.org",
    "http://bitsavers.informatik.uni-stuttgart.de",
    "http://bitsavers.trailing-edge.com",
    "https://archive.decromancer.ca/bitsavers.org",
]

HIERARCHIES = ("pdf", "bits", "magazines", "communications", "components", "test_equipment")

# Query buckets: exact C-Theory first, then structural analogues, then adjacent.
QUERY_GROUPS: dict[str, list[re.Pattern[str]]] = {
    "exact_ctheory": [
        re.compile(r"(?i)(?<![A-Za-z0-9])c[-_ ]?theory(?![A-Za-z0-9])"),
        re.compile(r"(?i)(?<![A-Za-z0-9])ctheory(?![A-Za-z0-9])"),
    ],
    "cubic": [
        re.compile(r"(?i)(?<![A-Za-z0-9])cubic(?![A-Za-z0-9])"),
        re.compile(r"(?i)(?<![A-Za-z0-9])qubic(?![A-Za-z0-9])"),
    ],
    "ternary_base3": [
        re.compile(r"(?i)(?<![A-Za-z0-9])ternary(?![A-Za-z0-9])"),
        re.compile(r"(?i)base[-_ ]?3"),
        re.compile(r"(?i)radix[-_ ]?3"),
        re.compile(r"(?i)signed[-_ ]?ternary"),
    ],
    "polynomial_structure": [
        re.compile(r"(?i)polynomial[-_ ]?factor"),
        re.compile(r"(?i)(?<![A-Za-z0-9])horner(?![A-Za-z0-9])"),
        re.compile(r"(?i)number[-_ ]?systems?"),
        re.compile(r"(?i)(?<![A-Za-z0-9])cardano(?![A-Za-z0-9])"),
        re.compile(r"(?i)(?<![A-Za-z0-9])resolvent(?![A-Za-z0-9])"),
    ],
    "number_theory": [
        re.compile(r"(?i)number[-_ ]?theory"),
        re.compile(r"(?i)(?<![A-Za-z0-9])modular[-_ ]?arith"),
        re.compile(r"(?i)(?<![A-Za-z0-9])diophant"),
        re.compile(r"(?i)perfect[-_ ]?number"),
    ],
    "elliptic_dlog": [
        re.compile(r"(?i)elliptic"),
        re.compile(r"(?i)discrete[-_ ]?log"),
        re.compile(r"(?i)(?<![A-Za-z0-9])ecdlp(?![A-Za-z0-9])"),
        re.compile(r"(?i)(?<![A-Za-z0-9])mordell(?![A-Za-z0-9])"),
        re.compile(r"(?i)weierstrass"),
    ],
    "pollard_kangaroo": [
        re.compile(r"(?i)(?<![A-Za-z0-9])pollard(?![A-Za-z0-9])"),
        re.compile(r"(?i)(?<![A-Za-z0-9])kangaroo(?![A-Za-z0-9])"),
    ],
    "public_key_crypto": [
        re.compile(r"(?i)cryptograph"),
        re.compile(r"(?i)(?<![A-Za-z0-9])diffie(?![A-Za-z0-9])"),
        re.compile(r"(?i)(?<![A-Za-z0-9])hellman(?![A-Za-z0-9])"),
        re.compile(r"(?i)(?<![A-Za-z0-9])rsa(?![A-Za-z0-9])"),
        re.compile(r"(?i)public[-_ ]?key"),
    ],
    "factoring": [
        re.compile(r"(?i)(?<![A-Za-z0-9])prime[-_ ]?factor"),
        re.compile(r"(?i)(?<![A-Za-z0-9])factori[sz]"),
        re.compile(r"(?i)integer[-_ ]?factor"),
    ],
}

# Noise paths that share tokens but are not math structure.
NOISE_PATH = re.compile(
    r"(?i)("
    r"latticeSemiconductor|Lattice_MSDOS|Lattice_C|"
    r"cipher/|Cipher_Digital|Data_Ciphering|Data_Encryption_Unit|"
    r"Encryption_Set|encrypt[12]\.imd|Undocumented_Windows|"
    r"FACTOR_Manual|FACTOR_for_Sentry|FACTOR_Programming|FACTOR_Language|"
    r"ModularCircuit|Modular_Products|Modular_Power|Modular_IO|"
    r"Modular_Library|Modular_Procedures|Modular_Remote|MCT_MOD|"
    r"Cathode_Ray|picture.?tube|CRT/|crt\.JPG|PRGMCRT"
    r")"
)

INDEX_LINE_RE = re.compile(
    r"^(?P<date>\d{4}-\d{2}-\d{2})\s+(?P<time>\d{2}:\d{2}:\d{2})\s+(?P<path>\S.*\S|\S)\s*$"
)

# C-Theory reference structure (repo math), used for classification notes.
CTHEORY_STRUCTURE = {
    "identity": "k = R1^3 + C1*R1^2 + D1",
    "nested": "R1 = R2^3 + C2*R2^2 + Delta2",
    "anchors": "S_L = floor(2^((N-1)/3^L)) for L=3..8",
    "domain": "secp256k1 private-key integer decomposition / Bitcoin puzzles",
}

# Hand-curated structural verdicts for known bitsavers candidates.
KNOWN_VERDICTS: dict[str, dict[str, str]] = {
    "mit/tx-0/Daly_Thesis_Feb61_Cubic/": {
        "verdict": "naming_collision",
        "same_structure": "no",
        "note": (
            "William G. Daly Jr. M.Sc. thesis 'Computer Strategies for the Game of Qubic' "
            "(3D tic-tac-toe AI on TX-0). 'Cubic' = Qubic game, not cubic polynomials."
        ),
    },
    "MIT/tx-0/cubic/": {
        "verdict": "naming_collision",
        "same_structure": "no",
        "note": (
            "TX-0 assembler sources for Daly's Qubic program (lookahead / macros / board). "
            "_text sidecars confirm game logic ('LOOKAHEAD. Bill Daly', win/lose messages), "
            "not nested R^3 + C*R^2 + D decomposition."
        ),
    },
    "qubic": {
        "verdict": "naming_collision",
        "same_structure": "no",
        "note": (
            "Qubic = 3D tic-tac-toe game binary (e.g. DECUS PDP-8), not cubic-polynomial math."
        ),
    },
    "mit/whirlwind/M-series/M-1496_Signed_Ternary_Arithmetic_May52.pdf": {
        "verdict": "weak_analogue",
        "same_structure": "partial",
        "note": (
            "Signed ternary (base-3) arithmetic memo. Weak parallel only to C-Theory's "
            "base-3 anchor tower S_L = floor(2^((N-1)/3^L)); no nested cubic key form."
        ),
    },
    "mit/whirlwind/DCL-series/DCL-094_Polynomial_Factorization_Jul55.pdf": {
        "verdict": "weak_analogue",
        "same_structure": "partial",
        "note": (
            "Whirlwind polynomial factorization routine. Adjacent to 'polynomial structure' "
            "but not hierarchical cubic integer decomposition of a private key."
        ),
    },
    "mit/whirlwind/DCL-series/DCL-094-1_Polynomial_Factorization_Aug55.pdf": {
        "verdict": "weak_analogue",
        "same_structure": "partial",
        "note": "Aug 1955 revision of DCL-094 polynomial factorization.",
    },
    "mit/whirlwind/DCL-series/DCL-045_S_EC_Training_Course_Number_Systems_Jan55.pdf": {
        "verdict": "weak_analogue",
        "same_structure": "partial",
        "note": "Number-systems training course — radix concepts only; no C-Theory identity.",
    },
    "ibm/IBM_Journal_of_Research_and_Development/474/hellman.pdf": {
        "verdict": "domain_adjacent",
        "same_structure": "no",
        "note": "Hellman public-key crypto paper. Same broad crypto domain; different math.",
    },
    "xerox/parc/techReports/CSL-82-1_Cryptographic_Sealing": {
        "verdict": "domain_adjacent",
        "same_structure": "no",
        "note": "Xerox PARC cryptographic sealing tech report — crypto adjacent, not cubic hierarchy.",
    },
}


@dataclass
class Hit:
    hierarchy: str
    group: str
    indexed_at: str
    path: str
    url: str
    verdict: str = "unclassified"
    same_structure: str = "unknown"
    note: str = ""
    noise: bool = False


@dataclass
class DeepDoc:
    url: str
    local_path: str
    bytes: int
    excerpt: str = ""
    keywords: list[str] = field(default_factory=list)


def log(msg: str) -> None:
    print(msg, flush=True)


def fetch_bytes(url: str, timeout: int = 120) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read()


def fetch_index(hierarchy: str, cache_dir: Path, cache_only: bool, sleep_s: float) -> Path:
    cache_dir.mkdir(parents=True, exist_ok=True)
    dest = cache_dir / f"{hierarchy}_IndexByDate.txt"
    if cache_only:
        if not dest.is_file():
            raise FileNotFoundError(f"cache miss: {dest}")
        return dest
    if dest.is_file() and dest.stat().st_size > 0:
        log(f"  cache hit {dest.name} ({dest.stat().st_size} bytes)")
        return dest

    errors: list[str] = []
    for base in BASES:
        url = f"{base.rstrip('/')}/{hierarchy}/IndexByDate.txt"
        try:
            log(f"  GET {url}")
            data = fetch_bytes(url)
            head = data[:200].lstrip().lower()
            if head.startswith(b"<!doctype") or head.startswith(b"<html"):
                errors.append(f"{url}: HTML response")
                continue
            dest.write_bytes(data)
            log(f"  wrote {dest} ({len(data)} bytes)")
            time.sleep(sleep_s)
            return dest
        except (urllib.error.URLError, urllib.error.HTTPError, TimeoutError, OSError) as exc:
            errors.append(f"{url}: {exc}")
            time.sleep(sleep_s)
    raise RuntimeError(f"failed to fetch {hierarchy} IndexByDate: " + "; ".join(errors))


def parse_index_lines(text: str) -> list[tuple[str, str]]:
    rows: list[tuple[str, str]] = []
    for raw in text.splitlines():
        m = INDEX_LINE_RE.match(raw.strip())
        if not m:
            continue
        rows.append((f"{m.group('date')} {m.group('time')}", m.group("path")))
    return rows


def classify_path(path: str) -> list[str]:
    hits: list[str] = []
    for group, patterns in QUERY_GROUPS.items():
        if any(p.search(path) for p in patterns):
            hits.append(group)
    return hits


def public_url(hierarchy: str, rel_path: str, base: str = BASES[0]) -> str:
    return f"{base.rstrip('/')}/{hierarchy}/{rel_path.lstrip('/')}"


def annotate_hit(hit: Hit) -> Hit:
    if NOISE_PATH.search(hit.path):
        hit.noise = True
        hit.verdict = "noise"
        hit.same_structure = "no"
        hit.note = "Token match but vendor/hardware noise (not math structure)."
        return hit
    for prefix, meta in KNOWN_VERDICTS.items():
        if prefix in hit.path or hit.path.startswith(prefix):
            hit.verdict = meta["verdict"]
            hit.same_structure = meta["same_structure"]
            hit.note = meta["note"]
            return hit
    # Heuristic defaults by group
    defaults = {
        "exact_ctheory": ("exact_match", "yes", "Filename matches C-Theory token."),
        "cubic": (
            "needs_review",
            "unknown",
            "Cubic token — verify Qubic-game vs cubic-polynomial before treating as analogue.",
        ),
        "ternary_base3": (
            "weak_analogue",
            "partial",
            "Base-3/ternary material may relate to C-Theory anchor tower only.",
        ),
        "polynomial_structure": (
            "weak_analogue",
            "partial",
            "Polynomial / number-system material — weak structural neighbour.",
        ),
        "number_theory": ("weak_analogue", "partial", "Number-theory adjacent."),
        "elliptic_dlog": ("domain_adjacent", "no", "ECDLP/elliptic domain adjacent; not nested cubic k-form."),
        "pollard_kangaroo": ("domain_adjacent", "no", "Kangaroo/Pollard search adjacent; different structure."),
        "public_key_crypto": ("domain_adjacent", "no", "Public-key crypto adjacent."),
        "factoring": ("domain_adjacent", "no", "Factoring adjacent; not cubic hierarchy."),
    }
    verdict, same, note = defaults.get(hit.group, ("unclassified", "unknown", ""))
    hit.verdict = verdict
    hit.same_structure = same
    hit.note = note
    return hit


def search_indexes(index_paths: dict[str, Path], base_url: str = BASES[0]) -> list[Hit]:
    hits: list[Hit] = []
    seen: set[tuple[str, str, str]] = set()
    for hierarchy, path in index_paths.items():
        text = path.read_text(encoding="utf-8", errors="ignore")
        for indexed_at, rel in parse_index_lines(text):
            for group in classify_path(rel):
                key = (hierarchy, group, rel)
                if key in seen:
                    continue
                seen.add(key)
                hit = Hit(
                    hierarchy=hierarchy,
                    group=group,
                    indexed_at=indexed_at,
                    path=rel,
                    url=public_url(hierarchy, rel, base_url),
                )
                hits.append(annotate_hit(hit))
    rank = {g: i for i, g in enumerate(QUERY_GROUPS)}
    hits.sort(key=lambda h: (rank.get(h.group, 99), h.hierarchy, h.path))
    return hits


def fetch_deep_docs(sleep_s: float = 0.5) -> list[DeepDoc]:
    """Fetch small TX-0 cubic _text sidecars for structure confirmation."""
    DOCS_DIR.mkdir(parents=True, exist_ok=True)
    targets = [
        "https://bitsavers.org/bits/MIT/tx-0/cubic/_text/eng_cubicPart1.txt",
        "https://bitsavers.org/bits/MIT/tx-0/cubic/_text/eng_cubicPart2.txt",
        "https://bitsavers.org/bits/MIT/tx-0/cubic/_text/eng_cubicPart3.txt",
        "https://bitsavers.org/pdf/mit/tx-0/TX-0_history_1984.txt",
    ]
    kw_rx = re.compile(
        r"(?i)\b(qubic|cubic|lookahead|daly|win|lose|game|tic|move|"
        r"R1|R2|decompose|hierarch|ternary|polynomial)\b"
    )
    docs: list[DeepDoc] = []
    for url in targets:
        name = url.rstrip("/").split("/")[-1]
        dest = DOCS_DIR / name
        try:
            if not dest.is_file() or dest.stat().st_size == 0:
                log(f"  deep GET {url}")
                dest.write_bytes(fetch_bytes(url, timeout=60))
                time.sleep(sleep_s)
            text = dest.read_text(encoding="utf-8", errors="ignore")
            kws = sorted(set(m.group(0).lower() for m in kw_rx.finditer(text)))
            # Prefer informative excerpt
            excerpt = ""
            for line in text.splitlines():
                if re.search(r"(?i)lookahead|daly|qubic|won|lost|illegal move", line):
                    excerpt = line.strip()
                    break
            if not excerpt:
                excerpt = " ".join(text.split())[:180]
            docs.append(
                DeepDoc(
                    url=url,
                    local_path=str(dest.relative_to(ROOT)),
                    bytes=dest.stat().st_size,
                    excerpt=excerpt,
                    keywords=kws,
                )
            )
        except (urllib.error.URLError, urllib.error.HTTPError, TimeoutError, OSError) as exc:
            log(f"  deep skip {url}: {exc}")
    return docs


def structure_summary(hits: list[Hit]) -> dict:
    signal = [h for h in hits if not h.noise]
    by_verdict: dict[str, int] = {}
    same_counts = {"yes": 0, "partial": 0, "no": 0, "unknown": 0}
    for h in signal:
        by_verdict[h.verdict] = by_verdict.get(h.verdict, 0) + 1
        same_counts[h.same_structure] = same_counts.get(h.same_structure, 0) + 1
    return {
        "ctheory_structure": CTHEORY_STRUCTURE,
        "signal_hits": len(signal),
        "noise_hits": sum(1 for h in hits if h.noise),
        "by_verdict": by_verdict,
        "same_structure_counts": same_counts,
        "exact_ctheory": sum(1 for h in hits if h.group == "exact_ctheory"),
        "same_structure_yes": same_counts.get("yes", 0),
        "conclusion": (
            "No bitsavers filename implements C-Theory's nested cubic key decomposition. "
            "TX-0 'Cubic' is Qubic (3D tic-tac-toe). Closest weak analogues: Whirlwind "
            "signed ternary arithmetic and polynomial factorization memos."
        ),
    }


def render_markdown(hits: list[Hit], meta: dict, deep_docs: list[DeepDoc]) -> str:
    summary = meta["structure"]
    lines = [
        "# Bitsavers C-Theory structure search",
        "",
        f"Generated: `{meta['generated_at']}`",
        f"Mode: `{meta['mode']}`",
        f"Indexes: {', '.join(f'`{h}`' for h in meta['hierarchies'])}",
        "",
        "## Target structure (repo C-Theory)",
        "",
        f"- Identity: `{CTHEORY_STRUCTURE['identity']}`",
        f"- Nested: `{CTHEORY_STRUCTURE['nested']}`",
        f"- Anchors: `{CTHEORY_STRUCTURE['anchors']}`",
        f"- Domain: {CTHEORY_STRUCTURE['domain']}",
        "",
        "## Verdict",
        "",
        summary["conclusion"],
        "",
        "| Metric | Count |",
        "| --- | ---: |",
        f"| Exact `C-Theory` filenames | {summary['exact_ctheory']} |",
        f"| Same structure = yes | {summary['same_structure_yes']} |",
        f"| Same structure = partial | {summary['same_structure_counts'].get('partial', 0)} |",
        f"| Same structure = no | {summary['same_structure_counts'].get('no', 0)} |",
        f"| Signal hits (non-noise) | {summary['signal_hits']} |",
        f"| Noise hits | {summary['noise_hits']} |",
        "",
        "## Structural classifications",
        "",
    ]

    # Group signal hits by verdict
    order = [
        "exact_match",
        "weak_analogue",
        "domain_adjacent",
        "naming_collision",
        "needs_review",
        "unclassified",
        "noise",
    ]
    by_v: dict[str, list[Hit]] = {k: [] for k in order}
    for h in hits:
        by_v.setdefault(h.verdict, []).append(h)

    for verdict in order:
        group = by_v.get(verdict) or []
        if not group:
            continue
        lines.append(f"### `{verdict}` ({len(group)})")
        lines.append("")
        for h in group:
            if h.noise and verdict != "noise":
                continue
            lines.append(f"- **same_structure={h.same_structure}** `{h.group}` `{h.hierarchy}/{h.path}`")
            lines.append(f"  {h.url}")
            if h.note:
                lines.append(f"  _{h.note}_")
        lines.append("")

    if deep_docs:
        lines.append("## Deep follow-up (`_text` sidecars)")
        lines.append("")
        for d in deep_docs:
            lines.append(f"- `{d.local_path}` ({d.bytes} bytes) — {d.url}")
            if d.keywords:
                lines.append(f"  keywords: {', '.join(d.keywords)}")
            if d.excerpt:
                lines.append(f"  excerpt: `{d.excerpt[:160]}`")
        lines.append("")

    lines.append("## Notes")
    lines.append("")
    lines.append("- IndexByDate filename search only; scanned PDFs here often lack usable OCR text layers.")
    lines.append("- No recursive crawl / no bulk PDF mirror (bitsavers 2026 wget ban).")
    lines.append("- Prefer rsync for bulk archive access.")
    lines.append("")
    return "\n".join(lines)


def load_index_dir(index_dir: Path) -> dict[str, Path]:
    mapping: dict[str, Path] = {}
    for path in sorted(index_dir.glob("*IndexByDate*.txt")):
        hierarchy = path.name.split("_IndexByDate", 1)[0]
        if hierarchy:
            mapping[hierarchy] = path
    if not mapping:
        raise FileNotFoundError(f"no *IndexByDate*.txt under {index_dir}")
    return mapping


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache-dir", type=Path, default=DEFAULT_CACHE)
    parser.add_argument("--index-dir", type=Path, default=None)
    parser.add_argument("--cache-only", action="store_true")
    parser.add_argument("--deep", action="store_true", help="Fetch TX-0 cubic _text sidecars")
    parser.add_argument("--hierarchies", nargs="+", default=list(HIERARCHIES))
    parser.add_argument("--sleep", type=float, default=0.5)
    parser.add_argument("--out-json", type=Path, default=OUT_JSON)
    parser.add_argument("--out-md", type=Path, default=OUT_MD)
    args = parser.parse_args(argv)

    if args.index_dir is not None:
        index_paths = load_index_dir(args.index_dir)
        mode = "offline-fixture"
    else:
        index_paths = {}
        mode = "cache-only" if args.cache_only else "fetch"
        if args.deep:
            mode = f"{mode}+deep"
        for hierarchy in args.hierarchies:
            try:
                index_paths[hierarchy] = fetch_index(
                    hierarchy, args.cache_dir, args.cache_only, args.sleep
                )
            except (RuntimeError, FileNotFoundError) as exc:
                log(f"  skip {hierarchy}: {exc}")

    if not index_paths:
        log("ERROR: no indexes available")
        return 1

    hits = search_indexes(index_paths)
    deep_docs: list[DeepDoc] = []
    if args.deep and args.index_dir is None:
        deep_docs = fetch_deep_docs(args.sleep)

    structure = structure_summary(hits)
    meta = {
        "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "mode": mode,
        "hierarchies": sorted(index_paths),
        "query_groups": list(QUERY_GROUPS),
        "base_url": BASES[0],
        "policy": "IndexByDate.txt + optional small _text sidecars; no recursive crawl",
        "hit_count": len(hits),
        "exact_ctheory_count": structure["exact_ctheory"],
        "same_structure_yes": structure["same_structure_yes"],
        "structure": structure,
    }
    payload = {
        "meta": meta,
        "hits": [asdict(h) for h in hits],
        "deep_docs": [asdict(d) for d in deep_docs],
    }

    args.out_json.parent.mkdir(parents=True, exist_ok=True)
    args.out_json.write_text(json.dumps(payload, indent=2) + "\n")
    args.out_md.write_text(render_markdown(hits, meta, deep_docs))
    log(
        f"Wrote {args.out_json} ({meta['hit_count']} hits, "
        f"{meta['exact_ctheory_count']} exact, "
        f"{meta['same_structure_yes']} same-structure)"
    )
    log(f"Wrote {args.out_md}")
    log(f"Verdict: {structure['conclusion']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
