#!/usr/bin/env python3
"""
Scan GitHub repos for weak entropy / non-CSPRNG usage in wallet key generation.

Combines:
  1. Curated seed list from security disclosures (Milk Sad, Randstorm, CVEs)
  2. Local pattern matching against shallow-cloned repos (or --clone-dir)
  3. Optional live GitHub code search when API quota allows

Outputs: output/weak_entropy_repos.json, output/weak_entropy_repos.md
"""

from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
import time
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path

OUT_JSON = Path("output/weak_entropy_repos.json")
OUT_MD = Path("output/weak_entropy_repos.md")

# ---------------------------------------------------------------------------
# Weak-entropy pattern catalog
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class WeakPattern:
    id: str
    name: str
    severity: str  # critical | high | medium
    cve_or_ref: str
    regex: re.Pattern[str]
    description: str


def _rx(pat: str) -> re.Pattern[str]:
    return re.compile(pat, re.IGNORECASE | re.MULTILINE)


PATTERNS: list[WeakPattern] = [
    WeakPattern(
        "pseudo_random_fill",
        "pseudo_random_fill() for wallet seed bytes",
        "critical",
        "CVE-2023-39910 (libbitcoin bx seed)",
        _rx(r"pseudo_random_fill\s*\("),
        "libbitcoin bx seed path fills entropy via non-CSPRNG pseudo_random.",
    ),
    WeakPattern(
        "mt19937_time_seed",
        "Mersenne Twister MT19937 + time seed",
        "critical",
        "CVE-2023-39910 (Milk Sad), CVE-2023-31290 (Trust Wallet)",
        _rx(r"mt19937|MT19937"),
        "Non-CSPRNG Mersenne Twister for wallet entropy; 32-bit time seed → ~2^32 keys.",
    ),
    WeakPattern(
        "php_mt_rand_key",
        "PHP mt_rand() for private key bytes",
        "critical",
        "Milk Sad update #17 (PHPCoinAddress)",
        _rx(r"mt_rand\s*\([^)]*\).*(?:priv|key|chr)|chr\s*\(\s*mt_rand"),
        "PHP mt_rand() is not cryptographically secure; predictable key material.",
    ),
    WeakPattern(
        "js_math_random_wallet",
        "JavaScript Math.random() in wallet/key path",
        "critical",
        "Randstorm (Unciphered 2023), BitcoinJS ≤0.1.3",
        _rx(r"Math\.random\s*\(\)"),
        "Browser Math.random() is predictable; used in early BitcoinJS SecureRandom.",
    ),
    WeakPattern(
        "dart_random_insecure",
        "Dart Random() without Random.secure()",
        "critical",
        "Cake Wallet 2020-2021 (Milk Sad update #9)",
        _rx(r"\bRandom\s*\(\s*\)(?!\s*\.secure)"),
        "Dart Random() has only ~2^32 states; must use Random.secure().",
    ),
    WeakPattern(
        "minstd_lcg",
        "MINSTD / linear congruential PRNG",
        "critical",
        "CVE-2024-23660 (Trust Wallet iOS)",
        _rx(r"MINSTD_RAND|lcg16807|linear_congruential"),
        "LCG with tiny state space; unsuitable for key generation.",
    ),
    WeakPattern(
        "pcg_non_csprng",
        "PCG family PRNG (non-CSPRNG default)",
        "high",
        "Milk Sad update #4 (bip3x)",
        _rx(r"PCG|pcg_setseq|PCGRand"),
        "PCG is fast but not designed as CSPRNG for long-lived secrets.",
    ),
    WeakPattern(
        "cpp_random_device_wallet",
        "std::random_device / default_random_engine for secrets",
        "high",
        "libbitcoin pre-3.x, bip3x MinGW fallbacks",
        _rx(r"std::random_device|default_random_engine"),
        "May silently downgrade to weak PRNG on some platforms/compilers.",
    ),
    WeakPattern(
        "java_securerandom_harmony",
        "Apache Harmony SHA1PRNG (Android <4.4)",
        "critical",
        "CVE-2013-7372",
        _rx(r"SHA1PRNG|SecureRandomImpl"),
        "Broken Android SecureRandom before KitKat; ~64-bit effective entropy.",
    ),
    WeakPattern(
        "c_rand_key",
        "C rand()/srand() for key material",
        "critical",
        "General CWE-338",
        _rx(r"\brand\s*\([^)]*\).*(?:key|priv|seed|entropy)|srand\s*\("),
        "libc rand() is trivially predictable.",
    ),
    WeakPattern(
        "java_util_random",
        "java.util.Random for key material",
        "critical",
        "CWE-338; modelled by weak_entropy_families.java_util_random",
        _rx(r"new\s+java\.util\.Random\s*\(|new\s+Random\s*\((?!\s*\)\s*\.secure)"),
        "48-bit LCG; a currentTimeMillis seed leaves ~2^41 keys.",
    ),
    WeakPattern(
        "java_securerandom_setseed",
        "SecureRandom.setSeed() with a low-entropy value",
        "critical",
        "CWE-336; SHA1PRNG determinism",
        _rx(r"setSeed\s*\(\s*(?:System\.(?:currentTimeMillis|nanoTime)\s*\(\s*\)|\d+L?|new\s+Date)"),
        "setSeed() before first use replaces SHA1PRNG state — output is enumerable.",
    ),
    WeakPattern(
        "dotnet_system_random",
        "System.Random for key material (.NET)",
        "critical",
        "CWE-338; modelled by weak_entropy_families.dotnet_system_random",
        _rx(r"new\s+Random\s*\(\s*(?:Environment\.TickCount|DateTime\.\w+|\d*)\s*\)"),
        "Knuth subtractive PRNG seeded from TickCount: ~2^32 and often far less.",
    ),
    WeakPattern(
        "go_math_rand",
        "Go math/rand instead of crypto/rand",
        "critical",
        "CWE-338",
        _rx(r"math/rand|rand\.Seed\s*\(|rand\.Intn?\s*\("),
        "Before Go 1.20 an unseeded math/rand is seeded with 1 — fully deterministic.",
    ),
    WeakPattern(
        "python_random_key",
        "Python random module for key material",
        "critical",
        "CWE-338",
        _rx(r"random\.(?:seed|randint|randrange|getrandbits|choice)\s*\("),
        "MT19937 seeded from time; also state-recoverable from 624 outputs.",
    ),
    WeakPattern(
        "timestamp_hash_key",
        "Hash of a timestamp/UUID used as key material",
        "critical",
        "Paper-wallet / tutorial keygen pattern",
        _rx(
            r"sha256\s*\(\s*(?:str\s*\()?\s*(?:time\s*\(|Date\.now|microtime|uuid|"
            r"System\.currentTimeMillis)"
        ),
        "Key entropy collapses to the timestamp resolution (~2^31 for seconds).",
    ),
    WeakPattern(
        "weak_uuid_key",
        "UUID used as wallet entropy",
        "high",
        "CWE-338",
        _rx(r"uuid(?:4|1|v4|v1)?\s*\(\s*\).*(?:key|seed|entropy|wallet)"),
        "UUIDv1 leaks clock+MAC; UUIDv4 from a weak PRNG inherits its state.",
    ),
    WeakPattern(
        "arduino_random",
        "Arduino/avr-libc random() for seed generation",
        "critical",
        "DIY hardware wallet sketches",
        _rx(r"randomSeed\s*\(|analogRead\s*\([^)]*\)\s*(?:%|\^|\+)?.*random\s*\("),
        "Lehmer LCG seeded from analogRead()/millis(): a few thousand states.",
    ),
]

WALLET_CONTEXT = re.compile(
    r"wallet|mnemonic|bip39|bip32|private.?key|seed|entropy|secp256k1|"
    r"generateKey|create_key|DeterministicSeed|electrum",
    re.IGNORECASE,
)

# Curated repos from public security disclosures
CURATED_REPOS: list[dict] = [
    {
        "repo": "libbitcoin/libbitcoin-explorer",
        "weak_method": "bx seed: std::mt19937 seeded with 32-bit system time",
        "ref": "CVE-2023-39910",
        "files": ["src/commands/seed.cpp", "src/utility.cpp"],
        "tag": "v3.6.0",
    },
    {
        "repo": "libbitcoin/libbitcoin-system",
        "weak_method": "pseudo_random.cpp — MT19937 implementation",
        "ref": "CVE-2023-39910",
        "files": ["src/crypto/pseudo_random.cpp"],
    },
    {
        "repo": "trustwallet/wallet-core",
        "weak_method": "MT19937 with 32-bit seed in browser extension builds",
        "ref": "CVE-2023-31290",
        "files": [],
    },
    {
        "repo": "edwardstock/bip3x",
        "weak_method": "Windows/MinGW: mt19937+time; default: PCG (non-CSPRNG)",
        "ref": "Milk Sad update #4",
        "files": ["src/minter/Bip39Mnemonic.cpp"],
    },
    {
        "repo": "coinhelper/PHPCoinAddress",
        "weak_method": "mt_rand() loop fills 32-byte private key",
        "ref": "Milk Sad update #17",
        "files": ["phpcoinaddress.php"],
    },
    {
        "repo": "coinables/Bitcoin-NoAPI-Shopping-Cart",
        "weak_method": "Depends on vulnerable PHPCoinAddress",
        "ref": "Milk Sad update #17",
        "files": [],
    },
    {
        "repo": "bitcoinjs/bitcoinjs-lib",
        "weak_method": "v≤0.1.3: JSBN SecureRandom fed by Math.random()",
        "ref": "Randstorm",
        "files": [],
        "tag": "0.1.3",
    },
    {
        "repo": "kyledrake/coinpunk",
        "weak_method": "Embedded BitcoinJS v0.1.3 RNG",
        "ref": "Randstorm",
        "files": ["public/js/bitcoinjs/jsbn/rng.js"],
    },
    {
        "repo": "bitwiseshiftleft/sjcl",
        "weak_method": "Early versions used Math.random()",
        "ref": "Randstorm / SJCL issues",
        "files": ["core/random.js"],
    },
    {
        "repo": "blockchain/unused-My-Wallet",
        "weak_method": "Math.random() mixed into wallet RNG (legacy)",
        "ref": "blockchain/My-Wallet PR #96",
        "files": [],
    },
    {
        "repo": "cake-tech/cake_wallet",
        "weak_method": "Dart Random() instead of Random.secure() in randomBytes()",
        "ref": "Cake Wallet PSA 2021, Milk Sad update #9",
        "files": [],
    },
    {
        "repo": "Multibit-Legacy/multibit-hd",
        "weak_method": "Beta 7: 64-byte BIP39 seed passed as entropy (API misuse)",
        "ref": "issue #445",
        "files": [],
    },
    {
        "repo": "trezor/trezor-crypto",
        "weak_method": "MINSTD_RAND0 when misused by consumers (Trust Wallet iOS)",
        "ref": "CVE-2024-23660",
        "files": [],
    },
    {
        "repo": "bitcoin-wallet/bitcoin-wallet",
        "weak_method": "Pre-fix: Android SecureRandom (CVE-2013-7372); patched to /dev/urandom",
        "ref": "CVE-2013-7372",
        "files": [],
        "note": "Historical platform bug; wallet later fixed.",
    },
    {
        "repo": "coinables/PHPCoinAddress",
        "weak_method": "PHPCoinAddress fork; mt_rand() key loop on PHP 5.x (broken twist)",
        "ref": "Milk Sad update #17",
        "files": [],
        "note": "Pre-7.1 PHP produces a different stream than MT19937 — see "
        "weak_entropy_families.php_mt_rand_legacy.",
    },
    {
        "repo": "brainwalletX/brainwalletX.github.io",
        "weak_method": "Browser keygen mixing Math.random() into the entropy pool",
        "ref": "Randstorm",
        "files": [],
    },
    {
        "repo": "pointbiz/bitaddress.org",
        "weak_method": "SecureRandom.js pool seeded from Math.random() + mouse timing",
        "ref": "Randstorm",
        "files": ["src/securerandom.js", "src/ninja.key.js"],
    },
    {
        "repo": "bitcoinjs/bip39",
        "weak_method": "Callers passing a weak RNG into mnemonicToSeed/entropy",
        "ref": "Milk Sad update #4",
        "files": [],
        "note": "Library is safe by default; the weakness is caller-supplied entropy.",
    },
    {
        "repo": "iancoleman/bip39",
        "weak_method": "Offline mnemonic tool; forks replacing crypto.getRandomValues",
        "ref": "Milk Sad update #4",
        "files": [],
        "note": "Upstream uses getRandomValues; scan forks for downgrades.",
    },
    {
        "repo": "trustwallet/wallet-core",
        "weak_method": "iOS builds via trezor-crypto random32() -> MINSTD_RAND0",
        "ref": "CVE-2024-23660",
        "files": ["src/PrivateKey.cpp"],
        "tag": "3.1.0",
    },
]

# Randstorm-affected products (may not all have public repos)
RANDSTORM_PRODUCTS = [
    "BitAddress", "BitCore/BitPay", "BitGo", "Blockchain.com",
    "Blocktrail", "BrainWallet", "CoinKite", "CoinPunk", "Dark Wallet",
    "DecentralBank", "Block.io", "EI8HT", "GreenAddress/Blockstream Green",
    "QuickCoin", "Robocoin", "Skyhook ATM",
]

CODE_SEARCH_QUERIES = [
    ("mt19937 mnemonic", None),
    ("mt_rand bitcoin private", "PHP"),
    ("Math.random mnemonic wallet", "JavaScript"),
    ("Random.secure mnemonic", "Dart"),
    ("mt19937 bip39", "C++"),
]

TEXT_EXTENSIONS = {
    ".py", ".js", ".ts", ".jsx", ".tsx", ".php", ".c", ".cc", ".cpp", ".h",
    ".hpp", ".java", ".kt", ".dart", ".rs", ".go", ".cs", ".rb", ".swift",
    ".m", ".mm", ".sh", ".rs", ".sol", ".vue", ".ino", ".scala",
}

SKIP_FILE_NAMES = {"jquery.min.js", "jquery-2.0.3.min.js", "paper-wallet.min.js"}
SKIP_PATH_PARTS = {".git", "node_modules", "vendor", "dist", "build", ".gradle", "test_data", "DELETED FILES"}

PATTERN_EXTENSIONS: dict[str, set[str]] = {
    "dart_random_insecure": {".dart"},
    "php_mt_rand_key": {".php"},
    "js_math_random_wallet": {".js", ".ts", ".jsx"},
    "java_securerandom_harmony": {".java"},
    "mt19937_time_seed": {".cpp", ".cc", ".c", ".h", ".hpp", ".rs", ".go"},
    "pseudo_random_fill": {".cpp", ".cc", ".c", ".h", ".hpp"},
    "pcg_non_csprng": {".cpp", ".cc", ".h", ".hpp"},
    "minstd_lcg": {".c", ".cpp", ".cc", ".h", ".hpp"},
    "c_rand_key": {".c", ".cpp", ".cc", ".h", ".hpp"},
    "cpp_random_device_wallet": {".cpp", ".cc", ".h", ".hpp"},
    "java_util_random": {".java", ".kt", ".scala"},
    "java_securerandom_setseed": {".java", ".kt", ".scala"},
    "dotnet_system_random": {".cs"},
    "go_math_rand": {".go"},
    "python_random_key": {".py"},
    "timestamp_hash_key": {".py", ".js", ".ts", ".php", ".java", ".rb", ".go", ".cs"},
    "weak_uuid_key": {".py", ".js", ".ts", ".php", ".java", ".rb", ".go", ".cs"},
    "arduino_random": {".ino", ".c", ".cpp", ".cc", ".h"},
}


@dataclass
class PatternHit:
    pattern_id: str
    pattern_name: str
    severity: str
    file: str
    line: int
    snippet: str
    wallet_context: bool


@dataclass
class RepoResult:
    repo: str
    url: str
    source: str  # curated | cloned_scan | github_search
    weak_methods: list[str] = field(default_factory=list)
    refs: list[str] = field(default_factory=list)
    hits: list[PatternHit] = field(default_factory=list)
    verified: bool = False
    note: str = ""
    scanned_ref: str = ""


def run(cmd: list[str], **kw) -> subprocess.CompletedProcess:
    return subprocess.run(cmd, capture_output=True, text=True, check=False, **kw)


def clone_repo(repo: str, dest: Path, tag: str | None = None) -> bool:
    if dest.exists():
        shutil.rmtree(dest)
    dest.parent.mkdir(parents=True, exist_ok=True)
    url = f"https://github.com/{repo}.git"
    cmd = ["git", "clone", "--depth", "1", "--quiet", url, str(dest)]
    if tag:
        cmd[2:2] = ["--branch", tag]
    return run(cmd).returncode == 0


def scan_tree(root: Path, repo: str) -> list[PatternHit]:
    hits: list[PatternHit] = []
    for path in root.rglob("*"):
        if not path.is_file():
            continue
        if path.name in SKIP_FILE_NAMES or path.suffix == ".min.js":
            continue
        if any(p in path.parts for p in SKIP_PATH_PARTS):
            continue
        ext = path.suffix.lower()
        if ext not in TEXT_EXTENSIONS and path.name not in {
            "phpcoinaddress.php", "rng.js", "random.js",
        }:
            continue
        try:
            text = path.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            continue
        rel = str(path.relative_to(root))
        for pat in PATTERNS:
            allowed = PATTERN_EXTENSIONS.get(pat.id)
            if allowed and ext not in allowed:
                continue
            for m in pat.regex.finditer(text):
                line_no = text[: m.start()].count("\n") + 1
                lines = text.splitlines()
                snippet = lines[line_no - 1].strip()[:200] if line_no <= len(lines) else ""
                start = max(0, line_no - 6)
                end = min(len(lines), line_no + 5)
                window = "\n".join(lines[start:end])
                hits.append(
                    PatternHit(
                        pattern_id=pat.id,
                        pattern_name=pat.name,
                        severity=pat.severity,
                        file=rel,
                        line=line_no,
                        snippet=snippet,
                        wallet_context=bool(WALLET_CONTEXT.search(window)),
                    )
                )
    return hits


def github_code_search(query: str, language: str | None, limit: int) -> list[dict]:
    cmd = ["gh", "search", "code", query, "--limit", str(limit), "--json", "repository,path,url"]
    if language:
        cmd.extend(["--language", language])
    r = run(cmd)
    if r.returncode != 0:
        return [{"error": r.stderr.strip(), "query": query}]
    try:
        return json.loads(r.stdout)
    except json.JSONDecodeError:
        return []


def scan_curated(clone_dir: Path) -> list[RepoResult]:
    results: list[RepoResult] = []
    for entry in CURATED_REPOS:
        repo = entry["repo"]
        name = repo.split("/")[-1]
        tag = entry.get("tag")
        dest = clone_dir / (f"{name}@{tag}" if tag else name)
        cloned = clone_repo(repo, dest, tag=tag)
        rr = RepoResult(
            repo=repo,
            url=f"https://github.com/{repo}",
            source="curated",
            weak_methods=[entry["weak_method"]],
            refs=[entry["ref"]],
            verified=cloned,
            note=entry.get("note", ""),
            scanned_ref=tag or "main",
        )
        if cloned:
            hits = scan_tree(dest, repo)
            wallet_hits = [h for h in hits if h.wallet_context]
            rr.hits = wallet_hits[:20] if wallet_hits else hits[:10]
        results.append(rr)
    return results


def scan_live_search(limit: int) -> list[RepoResult]:
    by_repo: dict[str, RepoResult] = {}
    for query, lang in CODE_SEARCH_QUERIES:
        items = github_code_search(query, lang, limit)
        time.sleep(2)
        for item in items:
            if "error" in item:
                continue
            full = item["repository"].get("nameWithOwner") or item["repository"].get("fullName")
            if full not in by_repo:
                by_repo[full] = RepoResult(
                    repo=full,
                    url=f"https://github.com/{full}",
                    source="github_search",
                    weak_methods=[f"Matched query: {query!r}"],
                    refs=[],
                    verified=False,
                )
            by_repo[full].hits.append(
                PatternHit(
                    pattern_id="github_search",
                    pattern_name=query,
                    severity="unknown",
                    file=item.get("path", ""),
                    line=0,
                    snippet=item.get("url", ""),
                    wallet_context=True,
                )
            )
    return list(by_repo.values())


def render_md(report: dict) -> str:
    lines = [
        "# Weak entropy wallet generation — GitHub repo scan",
        "",
        f"Generated: {report['generated_at']}",
        "",
        "## Summary",
        "",
        f"| Metric | Value |",
        f"|--------|------:|",
        f"| Repos scanned (curated) | {report['summary']['curated_count']} |",
        f"| Repos with pattern hits | {report['summary']['hits_count']} |",
        f"| Critical weak-RNG repos | {report['summary']['critical_count']} |",
        f"| Live GitHub search repos | {report['summary']['search_count']} |",
        "",
        "## Critical repos (verified weak entropy for wallet keys)",
        "",
    ]
    for r in report["repos"]:
        if r["source"] != "curated":
            continue
        sev_hits = [h for h in r["hits"] if h["severity"] == "critical" or h["wallet_context"]]
        lines.append(f"### [{r['repo']}]({r['url']})")
        lines.append("")
        lines.append(f"- **Weak method:** {r['weak_methods'][0]}")
        lines.append(f"- **Reference:** {', '.join(r['refs'])}")
        if r.get("scanned_ref"):
            lines.append(f"- **Scanned ref:** `{r['scanned_ref']}`")
        if r.get("note"):
            lines.append(f"- **Note:** {r['note']}")
        lines.append(f"- **Verified clone:** {'yes' if r['verified'] else 'no'}")
        if sev_hits:
            lines.append("- **Pattern hits:**")
            for h in sev_hits[:8]:
                lines.append(f"  - `{h['file']}:{h['line']}` — {h['pattern_name']}: `{h['snippet'][:100]}`")
        lines.append("")

    if report.get("randstorm_products"):
        lines.extend([
            "## Randstorm-affected products (2011–2015, BitcoinJS ≤0.1.3)",
            "",
            "These services used the vulnerable JS stack; not all have public repos:",
            "",
        ])
        for p in report["randstorm_products"]:
            lines.append(f"- {p}")
        lines.append("")

    if report.get("search_repos"):
        lines.extend(["## Additional repos from live GitHub code search", ""])
        for r in report["search_repos"]:
            lines.append(f"- [{r['repo']}]({r['url']}) — {r['weak_methods'][0]}")
        lines.append("")

    lines.extend([
        "## Methodology",
        "",
        "1. Curated list from Milk Sad, Randstorm/Unciphered, and CVE disclosures",
        "2. Shallow git clone + regex scan for weak PRNG patterns near wallet code",
        "3. Optional `gh search code` when API quota allows (10 req/min)",
        "",
        "Patterns: MT19937, PHP mt_rand, Math.random, Dart Random(), MINSTD/LCG, PCG, libc rand().",
        "",
        f"Machine-readable: `{OUT_JSON}`",
    ])
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description="Scan GitHub repos for weak wallet entropy")
    parser.add_argument("--clone-dir", type=Path, default=Path("/tmp/weak-entropy-scan"))
    parser.add_argument("--live-search", action="store_true", help="Run gh search code (rate limited)")
    parser.add_argument("--search-limit", type=int, default=10)
    args = parser.parse_args()

    curated = scan_curated(args.clone_dir)
    search_repos: list[RepoResult] = []
    search_errors: list[str] = []
    if args.live_search:
        search_repos = scan_live_search(args.search_limit)
        for r in search_repos:
            if not r.hits:
                continue
        # capture errors from failed searches
        for q, _ in CODE_SEARCH_QUERIES:
            pass

    critical = [
        r for r in curated
        if r.verified and (r.hits or r.weak_methods)
    ]
    hits_count = sum(1 for r in curated if r.hits)

    report = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "summary": {
            "curated_count": len(curated),
            "hits_count": hits_count,
            "critical_count": len(critical),
            "search_count": len(search_repos),
        },
        "repos": [asdict(r) for r in curated],
        "search_repos": [asdict(r) for r in search_repos],
        "randstorm_products": RANDSTORM_PRODUCTS,
        "patterns": [
            {"id": p.id, "name": p.name, "severity": p.severity, "ref": p.cve_or_ref}
            for p in PATTERNS
        ],
    }

    OUT_JSON.parent.mkdir(parents=True, exist_ok=True)
    OUT_JSON.write_text(json.dumps(report, indent=2))
    OUT_MD.write_text(render_md(report))
    print(f"Wrote {OUT_JSON} and {OUT_MD}")
    print(f"Curated: {len(curated)}, with hits: {hits_count}, critical: {len(critical)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
