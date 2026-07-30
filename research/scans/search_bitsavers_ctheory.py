#!/usr/bin/env python3
"""Search bitsavers.org IndexByDate files for C-Theory and related material.

Bitsavers asks visitors **not** to recursively wget/crawl the archive (Wget is
banned as of 2026). This agent only downloads the small number of published
``IndexByDate.txt`` files that bitsavers itself maintains for RSS/indexing,
caches them locally, and greps filenames. It does **not** download PDFs.

Usage:
  python3 research/scans/search_bitsavers_ctheory.py
  python3 research/scans/search_bitsavers_ctheory.py --cache-only
  python3 research/scans/search_bitsavers_ctheory.py --index-dir tests/fixtures/bitsavers

Writes:
  output/bitsavers_ctheory_hits.{json,md}
  output/bitsavers_cache/<hierarchy>_IndexByDate.txt  (when fetching)
"""
from __future__ import annotations

import argparse
import json
import re
import time
import urllib.error
import urllib.request
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT_JSON = ROOT / "output" / "bitsavers_ctheory_hits.json"
OUT_MD = ROOT / "output" / "bitsavers_ctheory_hits.md"
DEFAULT_CACHE = ROOT / "output" / "bitsavers_cache"

UA = (
    "distinguished-kangaroo-research/1.0 "
    "(IndexByDate.txt only; no recursive crawl; no PDF fetch)"
)

# Primary + mirrors (prefer https when available).
BASES = [
    "https://bitsavers.org",
    "http://bitsavers.informatik.uni-stuttgart.de",
    "http://bitsavers.trailing-edge.com",
    "https://archive.decromancer.ca/bitsavers.org",
]

# Hierarchies that publish IndexByDate.txt (magazines path is /magazines/).
HIERARCHIES = ("pdf", "bits", "magazines", "communications", "components", "test_equipment")

# Query buckets: exact C-Theory first, then related historic CS/crypto terms.
QUERY_GROUPS: dict[str, list[re.Pattern[str]]] = {
    "exact_ctheory": [
        re.compile(r"(?i)(?<![A-Za-z0-9])c[-_ ]?theory(?![A-Za-z0-9])"),
        re.compile(r"(?i)(?<![A-Za-z0-9])ctheory(?![A-Za-z0-9])"),
    ],
    "cubic": [
        re.compile(r"(?i)(?<![A-Za-z0-9])cubic(?![A-Za-z0-9])"),
    ],
    "number_theory": [
        re.compile(r"(?i)number[-_ ]?theory"),
        re.compile(r"(?i)(?<![A-Za-z0-9])modular[-_ ]?arith"),
    ],
    "elliptic_dlog": [
        re.compile(r"(?i)elliptic"),
        re.compile(r"(?i)discrete[-_ ]?log"),
        re.compile(r"(?i)(?<![A-Za-z0-9])ecdlp(?![A-Za-z0-9])"),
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
        # Prefer math/crypto factoring; still noisy (FACTOR language, etc.)
        re.compile(r"(?i)(?<![A-Za-z0-9])prime[-_ ]?factor"),
        re.compile(r"(?i)(?<![A-Za-z0-9])factori[sz]"),
        re.compile(r"(?i)integer[-_ ]?factor"),
    ],
}

INDEX_LINE_RE = re.compile(
    r"^(?P<date>\d{4}-\d{2}-\d{2})\s+(?P<time>\d{2}:\d{2}:\d{2})\s+(?P<path>\S.*\S|\S)\s*$"
)


@dataclass
class Hit:
    hierarchy: str
    group: str
    indexed_at: str
    path: str
    url: str


def log(msg: str) -> None:
    print(msg, flush=True)


def fetch_bytes(url: str, timeout: int = 120) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read()


def fetch_index(hierarchy: str, cache_dir: Path, cache_only: bool, sleep_s: float) -> Path:
    """Return local path to IndexByDate text for *hierarchy*."""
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
            # Reject HTML error pages masquerading as indexes.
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
    """Return list of (indexed_at, relative_path)."""
    rows: list[tuple[str, str]] = []
    for raw in text.splitlines():
        m = INDEX_LINE_RE.match(raw.strip())
        if not m:
            continue
        indexed = f"{m.group('date')} {m.group('time')}"
        rows.append((indexed, m.group("path")))
    return rows


def classify_path(path: str) -> list[str]:
    """Return matching query group names for a relative archive path."""
    hits: list[str] = []
    for group, patterns in QUERY_GROUPS.items():
        if any(p.search(path) for p in patterns):
            hits.append(group)
    return hits


def public_url(hierarchy: str, rel_path: str, base: str = BASES[0]) -> str:
    return f"{base.rstrip('/')}/{hierarchy}/{rel_path.lstrip('/')}"


def search_indexes(
    index_paths: dict[str, Path],
    base_url: str = BASES[0],
) -> list[Hit]:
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
                hits.append(
                    Hit(
                        hierarchy=hierarchy,
                        group=group,
                        indexed_at=indexed_at,
                        path=rel,
                        url=public_url(hierarchy, rel, base_url),
                    )
                )
    # exact_ctheory first, then other groups alphabetically, then path
    rank = {g: i for i, g in enumerate(QUERY_GROUPS)}
    hits.sort(key=lambda h: (rank.get(h.group, 99), h.hierarchy, h.path))
    return hits


def render_markdown(hits: list[Hit], meta: dict) -> str:
    lines = [
        "# Bitsavers C-Theory search report",
        "",
        f"Generated: `{meta['generated_at']}`",
        f"Mode: `{meta['mode']}`",
        f"Indexes scanned: {', '.join(f'`{h}`' for h in meta['hierarchies'])}",
        "",
        "This agent only reads bitsavers `IndexByDate.txt` files (no recursive",
        "crawl, no PDF downloads), per bitsavers' 2026 anti-wget policy.",
        "",
        "## Summary",
        "",
    ]
    by_group: dict[str, int] = {g: 0 for g in QUERY_GROUPS}
    for h in hits:
        by_group[h.group] = by_group.get(h.group, 0) + 1
    lines.append("| Group | Hits |")
    lines.append("| --- | ---: |")
    for group, count in by_group.items():
        lines.append(f"| `{group}` | {count} |")
    lines.append(f"| **total** | **{len(hits)}** |")
    lines.append("")

    exact = [h for h in hits if h.group == "exact_ctheory"]
    lines.append("## Exact C-Theory")
    lines.append("")
    if not exact:
        lines.append(
            "No filename matched `C-Theory` / `CTheory` / `C_Theory` in the "
            "scanned IndexByDate files. Related historic CS/crypto material "
            "(if any) is listed below."
        )
        lines.append("")
    else:
        for h in exact:
            lines.append(f"- `{h.hierarchy}/` `{h.path}`  ")
            lines.append(f"  indexed `{h.indexed_at}` — {h.url}")
        lines.append("")

    lines.append("## Related hits")
    lines.append("")
    related = [h for h in hits if h.group != "exact_ctheory"]
    if not related:
        lines.append("_No related-term hits._")
        lines.append("")
    else:
        current = None
        for h in related:
            if h.group != current:
                current = h.group
                lines.append(f"### `{current}`")
                lines.append("")
            lines.append(f"- `{h.hierarchy}/` `{h.path}`  ")
            lines.append(f"  indexed `{h.indexed_at}` — {h.url}")
        lines.append("")

    lines.append("## Notes")
    lines.append("")
    lines.append(
        "- Filename search only: OCR text inside PDFs is not queried."
    )
    lines.append(
        "- Prefer rsync/mirrors for bulk archive access; do not recursive-wget bitsavers.org."
    )
    lines.append(
        "- Repo C-Theory (cubic key decomposition) is unrelated to the cultural-theory "
        "journal *CTheory*; this search targets filename tokens useful to the crypto hunt."
    )
    lines.append("")
    return "\n".join(lines)


def load_index_dir(index_dir: Path) -> dict[str, Path]:
    """Map hierarchy -> file from a directory of `*_IndexByDate*.txt` fixtures."""
    mapping: dict[str, Path] = {}
    for path in sorted(index_dir.glob("*IndexByDate*.txt")):
        name = path.name
        # pdf_IndexByDate_sample.txt / pdf_IndexByDate.txt
        hierarchy = name.split("_IndexByDate", 1)[0]
        if hierarchy:
            mapping[hierarchy] = path
    if not mapping:
        raise FileNotFoundError(f"no *IndexByDate*.txt under {index_dir}")
    return mapping


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--cache-dir",
        type=Path,
        default=DEFAULT_CACHE,
        help="Directory for cached IndexByDate.txt files",
    )
    parser.add_argument(
        "--index-dir",
        type=Path,
        default=None,
        help="Use local IndexByDate fixtures instead of fetching (offline)",
    )
    parser.add_argument(
        "--cache-only",
        action="store_true",
        help="Do not fetch; require files already in --cache-dir",
    )
    parser.add_argument(
        "--hierarchies",
        nargs="+",
        default=list(HIERARCHIES),
        help="bitsavers hierarchies to scan",
    )
    parser.add_argument(
        "--sleep",
        type=float,
        default=0.5,
        help="Pause between remote GETs (seconds)",
    )
    parser.add_argument(
        "--out-json",
        type=Path,
        default=OUT_JSON,
    )
    parser.add_argument(
        "--out-md",
        type=Path,
        default=OUT_MD,
    )
    args = parser.parse_args(argv)

    if args.index_dir is not None:
        index_paths = load_index_dir(args.index_dir)
        mode = "offline-fixture"
    else:
        index_paths = {}
        mode = "cache-only" if args.cache_only else "fetch"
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
    meta = {
        "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "mode": mode,
        "hierarchies": sorted(index_paths),
        "query_groups": list(QUERY_GROUPS),
        "base_url": BASES[0],
        "policy": "IndexByDate.txt only; no recursive crawl; no PDF fetch",
        "hit_count": len(hits),
        "exact_ctheory_count": sum(1 for h in hits if h.group == "exact_ctheory"),
    }
    payload = {"meta": meta, "hits": [asdict(h) for h in hits]}

    args.out_json.parent.mkdir(parents=True, exist_ok=True)
    args.out_json.write_text(json.dumps(payload, indent=2) + "\n")
    args.out_md.write_text(render_markdown(hits, meta))
    log(f"Wrote {args.out_json} ({meta['hit_count']} hits, "
        f"{meta['exact_ctheory_count']} exact C-Theory)")
    log(f"Wrote {args.out_md}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
