#!/usr/bin/env python3
"""Internet search agent for signed Bitcoin messages.

Searches public web sources for Bitcoin signed-message blocks, parses them,
recovers/derives the signer's address, and reports verified hits. Designed
as an OSINT/advisory-only agent for the distinguished-kangaroo research
pipeline.

Usage:
  python3 research/scans/search_signed_bitcoin_messages.py
  python3 research/scans/search_signed_bitcoin_messages.py --self-test
  python3 research/scans/search_signed_bitcoin_messages.py --backend gh --loop
  python3 research/scans/search_signed_bitcoin_messages.py --urls "https://example.com/page"

Writes:
  output/signed_bitcoin_message_hits.{json,md}
  output/signed_btc_checkpoint.json (with --loop / --checkpoint)
"""

from __future__ import annotations

import argparse
import base64
import hashlib
import html
import json
import os
import re
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from abc import ABC, abstractmethod
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterable

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from coincurve import PublicKey

# --------------------------------------------------------------------------- #
# secp256k1 / Bitcoin address primitives
# --------------------------------------------------------------------------- #

P = 0xFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFEFFFFFC2F
N = 0xFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFEBAAEDCE6AF48A03BBFD25E8CD0364141

ALPHABET58 = "123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz"
BECH32_CHARSET = "qpzry9x8gf2vvd0g3sjnmeckwmywln8nhg8qxnv"


def sha256(data: bytes) -> bytes:
    return hashlib.sha256(data).digest()


def hash256(data: bytes) -> bytes:
    return sha256(sha256(data))


def hash160(data: bytes) -> bytes:
    return hashlib.new("ripemd160", sha256(data)).digest()


def compact_size(n: int) -> bytes:
    if n < 0xFD:
        return bytes([n])
    if n <= 0xFFFF:
        return b"\xfd" + n.to_bytes(2, "little")
    if n <= 0xFFFFFFFF:
        return b"\xfe" + n.to_bytes(4, "little")
    return b"\xff" + n.to_bytes(8, "little")


def bitcoin_message_hash(message: str) -> bytes:
    payload = b"\x18Bitcoin Signed Message:\n" + compact_size(len(message)) + message.encode("utf-8")
    return hash256(payload)


def b58encode(payload: bytes) -> str:
    n = int.from_bytes(payload, "big")
    chars: list[str] = []
    while n:
        n, r = divmod(n, 58)
        chars.append(ALPHABET58[r])
    pad = 0
    for b in payload:
        if b == 0:
            pad += 1
        else:
            break
    return ALPHABET58[0] * pad + "".join(reversed(chars))


def b58check(version: int, payload: bytes) -> str:
    body = bytes([version]) + payload
    return b58encode(body + hash256(body)[:4])


def _bech32_polymod(values: Iterable[int]) -> int:
    generators = [0x3B6A57B2, 0x26508E6D, 0x1EA119FA, 0x3D4233DD, 0x2A1462B3]
    chk = 1
    for v in values:
        b = chk >> 25
        chk = ((chk & 0x1FFFFFF) << 5) ^ v
        for i in range(5):
            if (b >> i) & 1:
                chk ^= generators[i]
    return chk


def _bech32_hrp_expand(hrp: str) -> list[int]:
    return [ord(x) >> 5 for x in hrp] + [0] + [ord(x) & 31 for x in hrp]


def _convertbits(data: Iterable[int], frombits: int, tobits: int, pad: bool = True) -> list[int]:
    acc = 0
    bits = 0
    ret: list[int] = []
    maxv = (1 << tobits) - 1
    for value in data:
        if value < 0 or value >> frombits:
            raise ValueError("invalid convertbits input")
        acc = (acc << frombits) | value
        bits += frombits
        while bits >= tobits:
            bits -= tobits
            ret.append((acc >> bits) & maxv)
    if pad:
        if bits:
            ret.append((acc << (tobits - bits)) & maxv)
    elif bits >= frombits or ((acc << (tobits - bits)) & maxv):
        raise ValueError("invalid convertbits padding")
    return ret


def bech32_encode(hrp: str, witver: int, witprog: bytes) -> str:
    data = [witver] + _convertbits(witprog, 8, 5)
    combined = _bech32_hrp_expand(hrp) + data
    polymod = _bech32_polymod(combined + [0, 0, 0, 0, 0, 0]) ^ 1
    checksum = [(polymod >> 5 * (5 - i)) & 31 for i in range(6)]
    return hrp + "1" + "".join(BECH32_CHARSET[d] for d in data + checksum)


NETWORKS = {
    "mainnet": {"p2pkh": 0x00, "p2sh": 0x05, "bech32_hrp": "bc"},
    "testnet": {"p2pkh": 0x6F, "p2sh": 0xC4, "bech32_hrp": "tb"},
}


def address_from_pubkey(pub_bytes: bytes, addr_type: str, network: str = "mainnet") -> str:
    net = NETWORKS[network]
    if addr_type == "p2pkh_uncompressed":
        if len(pub_bytes) != 65:
            raise ValueError("uncompressed P2PKH derivation requires a 65-byte public key")
        return b58check(net["p2pkh"], hash160(pub_bytes))
    h160 = hash160(pub_bytes)
    if addr_type == "p2pkh_compressed":
        return b58check(net["p2pkh"], h160)
    if addr_type == "p2sh_p2wpkh":
        redeem = b"\x00\x14" + h160
        return b58check(net["p2sh"], hash160(redeem))
    if addr_type == "bech32_p2wpkh":
        return bech32_encode(net["bech32_hrp"], 0, h160)
    raise ValueError(f"unknown address type {addr_type}")


# BIP137 header -> (address_type, key_format)
BIP137_HEADERS: dict[int, tuple[str, str]] = {
    27: ("p2pkh_uncompressed", "uncompressed"),
    31: ("p2pkh_compressed", "compressed"),
    35: ("p2sh_p2wpkh", "compressed"),
    39: ("bech32_p2wpkh", "compressed"),
}


def network_for_address(address: str) -> str:
    if address.startswith(("1", "3", "bc1")):
        return "mainnet"
    if address.startswith(("m", "n", "2", "tb1")):
        return "testnet"
    raise ValueError(f"cannot determine network for address {address!r}")


def looks_like_address(text: str) -> bool:
    return bool(
        re.fullmatch(r"[13mn2][a-km-zA-HJ-NP-Z1-9]{25,34}", text)
        or re.fullmatch(r"(?:bc1|tb1)[a-zA-HJ-NP-Z0-9]{11,71}", text)
    )


def coincurve_recoverable_signature(sig_body: bytes, recid: int) -> bytes:
    """Build coincurve's 65-byte recoverable sig: r||s (64 bytes) + recid."""
    return sig_body + bytes([recid])


def verify_bitcoin_message(address: str, message: str, signature_b64: str) -> tuple[bool, list[str]]:
    """Return (verified, candidate_addresses_for_debug)."""
    address = address.strip()
    candidates: list[str] = []
    network = network_for_address(address)
    try:
        sig_bytes = base64.b64decode(signature_b64.strip(), validate=True)
    except Exception:
        return False, candidates
    if len(sig_bytes) != 65:
        return False, candidates

    header = sig_bytes[0]
    sig_body = sig_bytes[1:]  # 64-byte compact r||s
    msg_hash = bitcoin_message_hash(message)

    # Header can be a raw recid (0-3) or BIP137 (27/31/35/39 + recid).
    bases_to_try = list(BIP137_HEADERS.items())
    if 0 <= header <= 3:
        bases_to_try.insert(0, (0, ("p2pkh_compressed", "compressed")))

    for base, (addr_type, key_fmt) in bases_to_try:
        recid = header - base
        if not 0 <= recid <= 3:
            continue
        rec_sig = coincurve_recoverable_signature(sig_body, recid)
        try:
            pub = PublicKey.from_signature_and_message(rec_sig, msg_hash, hasher=None)
        except Exception:
            continue
        pub_bytes = pub.format(compressed=(key_fmt == "compressed"))
        try:
            derived = address_from_pubkey(pub_bytes, addr_type, network=network)
        except Exception:
            continue
        candidates.append(derived)
        if derived.lower() == address.lower():
            return True, candidates

    return False, candidates


# --------------------------------------------------------------------------- #
# Web helpers
# --------------------------------------------------------------------------- #

UA = "distinguished-kangaroo-osint/1.0 (+https://github.com/escache/distinguished-kangaroo)"
DEFAULT_TIMEOUT = 20.0
DEFAULT_DELAY = 0.8


def raw_content_url(url: str) -> str:
    """Convert GitHub blob URLs to raw.githubusercontent.com for direct content."""
    m = re.match(r"https://github\.com/([^/]+/[^/]+)/blob/(.+)", url)
    if m:
        return f"https://raw.githubusercontent.com/{m.group(1)}/{m.group(2)}"
    return url


def fetch_text(url: str, timeout: float = DEFAULT_TIMEOUT) -> str:
    url = raw_content_url(url)
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        data = resp.read()
    return data.decode("utf-8", errors="replace")


def fetch_bytes(url: str, max_bytes: int = 2_000_000, timeout: float = DEFAULT_TIMEOUT) -> bytes:
    url = raw_content_url(url)
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read(max_bytes)


def unescape_redirect(redirect_url: str) -> str:
    """DuckDuckGo result links are redirects; extract uddg target."""
    parsed = urllib.parse.urlparse(redirect_url)
    qs = urllib.parse.parse_qs(parsed.query)
    if "uddg" in qs:
        return urllib.parse.unquote(qs["uddg"][0])
    if "rut" in qs:
        return urllib.parse.unquote(qs["rut"][0])
    return redirect_url


def fetch_github_issue_text(url: str) -> str | None:
    """Return body + comments for a GitHub issue/PR, or None if not applicable."""
    m = re.match(r"https://github\.com/([^/]+)/([^/]+)/(?:issues|pull)/(\d+)", url)
    if not m:
        return None
    owner, repo, number = m.groups()
    parts: list[str] = []

    def api_json(path: str):
        out = subprocess.run(
            ["gh", "api", path],
            capture_output=True,
            text=True,
            timeout=60,
            check=True,
        ).stdout
        return json.loads(out or "null")

    try:
        body = api_json(f"repos/{owner}/{repo}/issues/{number}").get("body")
        if body:
            parts.append(body)
    except Exception:
        pass
    try:
        for comment in api_json(f"repos/{owner}/{repo}/issues/{number}/comments"):
            if isinstance(comment, dict) and comment.get("body"):
                parts.append(comment["body"])
    except Exception:
        pass
    return "\n\n".join(parts) if parts else None


# --------------------------------------------------------------------------- #
# Search backends
# --------------------------------------------------------------------------- #

class SearchBackend(ABC):
    @abstractmethod
    def search(self, query: str, max_results: int = 20) -> list[tuple[str, str]]:
        """Return [(title, url), ...]."""


class DDGSearch(SearchBackend):
    base = "https://html.duckduckgo.com/html/"

    def __init__(self, max_pages: int = 2, delay: float = DEFAULT_DELAY):
        self.max_pages = max_pages
        self.delay = delay

    def search(self, query: str, max_results: int = 20) -> list[tuple[str, str]]:
        results: list[tuple[str, str]] = []
        seen: set[str] = set()
        for page in range(self.max_pages):
            params = {"q": query}
            if page > 0:
                params["s"] = str(page * 30)
                params["dc"] = str(page * 30 + 1)
            url = self.base + "?" + urllib.parse.urlencode(params)
            try:
                text = fetch_text(url, timeout=DEFAULT_TIMEOUT)
            except urllib.error.HTTPError as exc:
                raise RuntimeError(f"DDG HTML returned {exc.code}: {exc.reason}") from exc
            except (urllib.error.URLError, TimeoutError, OSError) as exc:
                raise RuntimeError(f"DDG search failed: {exc}") from exc

            for result in re.split(r'<div class="result[^"]*"[^>]*>', text):
                title_match = re.search(
                    r'<a[^>]*class="result__a"[^>]*href="([^"]+)"[^>]*>(.*?)</a>',
                    result,
                    re.S,
                )
                if not title_match:
                    continue
                href, title_html = title_match.group(1), title_match.group(2)
                target = unescape_redirect(html.unescape(href))
                title = re.sub(r"<[^>]+>", "", title_html)
                title = html.unescape(title).strip()
                if target in seen or target.startswith(("https://duckduckgo.com", "http://duckduckgo.com")):
                    continue
                seen.add(target)
                results.append((title, target))
                if len(results) >= max_results:
                    return results
            time.sleep(self.delay)
        return results[:max_results]


class GitHubCodeSearch(SearchBackend):
    def __init__(self, token: str | None = None, per_page: int = 30, max_pages: int = 3):
        self.token = token
        self.per_page = per_page
        self.max_pages = max_pages

    def search(self, query: str, max_results: int = 20) -> list[tuple[str, str]]:
        results: list[tuple[str, str]] = []
        seen: set[str] = set()
        for page in range(1, self.max_pages + 1):
            params = {
                "q": query,
                "per_page": min(self.per_page, max_results),
                "page": str(page),
            }
            url = "https://api.github.com/search/code?" + urllib.parse.urlencode(params)
            req = urllib.request.Request(
                url,
                headers={
                    "User-Agent": UA,
                    "Accept": "application/vnd.github+json",
                },
            )
            if self.token:
                req.add_header("Authorization", f"Bearer {self.token}")
            try:
                with urllib.request.urlopen(req, timeout=DEFAULT_TIMEOUT) as resp:
                    data = json.loads(resp.read())
            except urllib.error.HTTPError as exc:
                body = exc.read().decode("utf-8", errors="replace")[:500]
                raise RuntimeError(f"GitHub API {exc.code}: {exc.reason} ({body})") from exc
            except (urllib.error.URLError, TimeoutError, OSError) as exc:
                raise RuntimeError(f"GitHub search failed: {exc}") from exc

            for item in data.get("items", []):
                html_url = item.get("html_url")
                name = item.get("name", "")
                if html_url and html_url not in seen:
                    seen.add(html_url)
                    results.append((name, html_url))
                    if len(results) >= max_results:
                        return results
            if not data.get("items") or len(data.get("items", [])) < self.per_page:
                break
        return results[:max_results]


class GHCliCodeSearch(SearchBackend):
    """GitHub code search via the authenticated `gh` CLI.

    This is the most reliable search path in environments that have `gh`
    installed and authenticated (as is the case in the Devin-managed git proxy).
    """

    def __init__(self, max_results: int = 50):
        self.max_results = max_results

    @staticmethod
    def available() -> bool:
        return shutil.which("gh") is not None

    def search(self, query: str, max_results: int = 50) -> list[tuple[str, str]]:
        if not self.available():
            raise RuntimeError("gh CLI not found on PATH")
        limit = max(1, max_results)
        cmd = ["gh", "search", "code", query, "--limit", str(limit), "--json", "url,path,repository"]
        try:
            completed = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=120,
                check=True,
            )
        except subprocess.CalledProcessError as exc:
            raise RuntimeError(f"gh search failed: {exc.stderr.strip() or exc.returncode}") from exc
        except (subprocess.TimeoutExpired, FileNotFoundError) as exc:
            raise RuntimeError(f"gh search failed: {exc}") from exc

        data = json.loads(completed.stdout or "[]")
        results: list[tuple[str, str]] = []
        for item in data:
            url = item.get("url")
            path = item.get("path", "")
            if url:
                results.append((path, url))
        return results[:max_results]


class GHCliAllSearch(SearchBackend):
    """ gh code/issues/prs combined search via the authenticated `gh` CLI. """

    _FIELDS = {"code": "url,path", "issues": "url,title", "prs": "url,title"}

    def __init__(
        self,
        max_results: int = 50,
        scopes: tuple[str, ...] = ("code", "issues", "prs"),
    ):
        self.max_results = max_results
        self.scopes = scopes

    @staticmethod
    def available() -> bool:
        return shutil.which("gh") is not None

    def _search_scope(self, scope: str, query: str, limit: int) -> list[tuple[str, str]]:
        if not self.available():
            raise RuntimeError("gh CLI not found on PATH")
        fields = self._FIELDS.get(scope, "url")
        cmd = ["gh", "search", scope, query, "--limit", str(limit), "--json", fields]
        try:
            completed = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=120,
                check=True,
            )
        except subprocess.CalledProcessError as exc:
            raise RuntimeError(
                f"gh {scope} search failed: {exc.stderr.strip() or exc.returncode}"
            ) from exc
        except (subprocess.TimeoutExpired, FileNotFoundError) as exc:
            raise RuntimeError(f"gh {scope} search failed: {exc}") from exc

        data = json.loads(completed.stdout or "[]")
        results: list[tuple[str, str]] = []
        for item in data:
            url = item.get("url")
            title = item.get("path") if scope == "code" else item.get("title", "")
            if url:
                results.append((title, url))
        return results

    def search(self, query: str, max_results: int = 50) -> list[tuple[str, str]]:
        if not self.available():
            raise RuntimeError("gh CLI not found on PATH")
        limit = max(1, max_results)
        by_scope: list[list[tuple[str, str]]] = []
        for scope in self.scopes:
            try:
                by_scope.append(self._search_scope(scope, query, limit))
            except Exception as exc:
                print(f"[gh search {scope}] {exc}", file=sys.stderr)
                by_scope.append([])

        merged: list[tuple[str, str]] = []
        seen: set[str] = set()
        pointers = [0] * len(by_scope)
        while len(merged) < max_results:
            added = False
            for i, scope_list in enumerate(by_scope):
                while pointers[i] < len(scope_list):
                    title, url = scope_list[pointers[i]]
                    pointers[i] += 1
                    if url not in seen:
                        seen.add(url)
                        merged.append((title, url))
                        added = True
                        break
            if not added:
                break
        return merged[:max_results]


class CompositeSearch(SearchBackend):
    def __init__(self, backends: list[SearchBackend]):
        self.backends = backends

    def search(self, query: str, max_results: int = 20) -> list[tuple[str, str]]:
        results: list[tuple[str, str]] = []
        seen: set[str] = set()
        for backend in self.backends:
            try:
                for title, url in backend.search(query, max_results=max_results):
                    if url not in seen:
                        seen.add(url)
                        results.append((title, url))
                    if len(results) >= max_results:
                        return results
            except Exception as exc:
                print(f"[search backend {type(backend).__name__}] {exc}", file=sys.stderr)
        return results


# --------------------------------------------------------------------------- #
# Signed message extraction
# --------------------------------------------------------------------------- #

SIGNED_MESSAGE_RE = re.compile(
    r"-{3,}\s*BEGIN\s+BITCOIN\s+SIGNED\s+MESSAGE\s*-{3,}\s*"
    r"(?P<message>.*?)"
    r"-{3,}\s*BEGIN\s+(?:BITCOIN\s+)?SIGNATURE\s*-{3,}\s*"
    r"(?P<meta>.*?)"
    r"-{3,}\s*END\s+(?:BITCOIN\s+)?(?:SIGNED\s+MESSAGE|SIGNATURE)\s*-{3,}",
    re.S | re.I,
)

ADDRESS_PATTERN = (
    r"(?:[13mn2][a-km-zA-HJ-NP-Z1-9]{25,34})"
    r"|(?:bc1|tb1)[a-zA-HJ-NP-Z0-9]{11,71}"
)

# Loose single-line block: address + base64 signature on separate lines.
LOOSE_SIG_RE = re.compile(
    rf"(?P<address>\b{ADDRESS_PATTERN}\b)\s*\n"
    r"(?P<sig>[A-Za-z0-9+/=]{80,90})\s*\n?",
)


def parse_signed_message_blocks(text: str, source_url: str) -> list[dict]:
    blocks: list[dict] = []
    for m in SIGNED_MESSAGE_RE.finditer(text):
        message = m.group("message").strip()
        meta = m.group("meta").strip()
        lines = [ln.strip() for ln in meta.splitlines() if ln.strip()]
        address = lines[0] if lines else None
        sig = lines[1] if len(lines) > 1 else None
        if not address or not sig or not looks_like_address(address):
            continue
        blocks.append(
            {
                "source": source_url,
                "format": "armored",
                "address": address,
                "message": message,
                "signature": sig,
                "verified": False,
            }
        )
    return blocks


def extract_loose_candidates(
    text: str, source_url: str, message_context: int = 2
) -> list[dict]:
    """Address + base64 line pairs without a BEGIN block."""
    candidates: list[dict] = []
    lines = text.splitlines()
    for i, line in enumerate(lines):
        m = LOOSE_SIG_RE.match(line + "\n")
        if not m:
            continue
        addr = m.group("address")
        sig = m.group("sig")
        msg_lines = lines[max(0, i - message_context) : i]
        message = " ".join(ln.strip() for ln in msg_lines).strip()
        candidates.append(
            {
                "source": source_url,
                "format": "loose",
                "address": addr,
                "message": message or "(context missing)",
                "signature": sig,
                "verified": False,
            }
        )
    return candidates


MAX_PAGE_BYTES = 2_000_000  # 2 MiB


def fetch_and_extract(url: str) -> list[dict]:
    if re.search(r"github\.com/[^/]+/[^/]+/(?:issues|pull)/\d+", url):
        issue_text = fetch_github_issue_text(url)
        if issue_text is None:
            return [{"source": url, "error": "could not fetch issue/PR body"}]
        text = issue_text
    else:
        try:
            data = fetch_bytes(url, max_bytes=MAX_PAGE_BYTES, timeout=DEFAULT_TIMEOUT)
        except Exception as exc:
            return [{"source": url, "error": str(exc)}]
        text = data.decode("utf-8", errors="replace")
    blocks = parse_signed_message_blocks(text, url)
    if not blocks:
        blocks = extract_loose_candidates(text, url)
    return blocks


# --------------------------------------------------------------------------- #
# Reporting / checkpoint
# --------------------------------------------------------------------------- #

@dataclass
class Hit:
    source: str
    address: str
    message: str
    signature: str
    format: str
    verified: bool = False
    candidates: list[str] = field(default_factory=list)
    note: str = ""


def write_outputs(hits: list[Hit], errors: list[str], out_dir: Path, args: argparse.Namespace) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    json_path = out_dir / "signed_bitcoin_message_hits.json"
    md_path = out_dir / "signed_bitcoin_message_hits.md"

    records = [asdict(h) for h in hits]
    payload = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "cycle": getattr(args, "cycle", 0),
        "queries": args.queries,
        "seed_urls": args.urls or [],
        "backend": args.backend,
        "hits": records,
        "errors": errors,
        "verified_count": sum(1 for h in hits if h.verified),
        "total_count": len(hits),
    }
    json_path.write_text(json.dumps(payload, indent=2, ensure_ascii=False))

    md: list[str] = [
        "# Signed Bitcoin Message Search Report",
        "",
        f"- Generated: {payload['generated_at']}",
        f"- Cycle: {payload['cycle']}",
        f"- Backend: {payload['backend']}",
        f"- Verified hits: {payload['verified_count']} / {payload['total_count']}",
        "",
        "## Queries",
    ]
    for q in args.queries:
        md.append(f"- `{q}`")
    if args.urls:
        md.append("")
        md.append("## Seed URLs")
        for u in args.urls:
            md.append(f"- {u}")

    md.append("")
    md.append("## Verified hits")
    verified = [h for h in hits if h.verified]
    if not verified:
        md.append("_None._")
    for h in verified:
        md.append("")
        md.append(f"- **{h.address}** ({h.format})")
        md.append(f"  - Source: {h.source}")
        md.append(f"  - Message: `{h.message.replace(chr(10), ' ')[:200]}`")
        md.append(f"  - Signature: `{h.signature[:40]}...`")

    md.append("")
    md.append("## Unverified / candidate hits")
    unverified = [h for h in hits if not h.verified]
    if not unverified:
        md.append("_None._")
    for h in unverified:
        md.append("")
        md.append(f"- **{h.address}** ({h.format})")
        md.append(f"  - Source: {h.source}")
        md.append(f"  - Message: `{h.message.replace(chr(10), ' ')[:200]}`")
        md.append(f"  - Candidates: {', '.join(h.candidates[:4]) or 'none'}")
        if h.note:
            md.append(f"  - Note: {h.note}")

    if errors:
        md.append("")
        md.append("## Errors")
        for e in errors:
            md.append(f"- {e}")

    md_path.write_text("\n".join(md) + "\n")
    print(f"Wrote {json_path}")
    print(f"Wrote {md_path}")


def load_checkpoint(path: Path) -> dict:
    if path.exists():
        return json.loads(path.read_text())
    return {"urls_seen": [], "hits": [], "cycle": 0, "queries": []}


def save_checkpoint(path: Path, seen: set[str], hits: list[Hit], cycle: int, queries: list[str]) -> None:
    payload = {
        "cycle": cycle,
        "queries": queries,
        "urls_seen": sorted(seen),
        "hits": [asdict(h) for h in hits],
        "updated_at": datetime.now(timezone.utc).isoformat(),
    }
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=False))
    print(f"Wrote checkpoint {path}")


def dedup_hits(hits: list[Hit]) -> list[Hit]:
    seen: set[tuple[str, str, str, str]] = set()
    uniq: list[Hit] = []
    for h in hits:
        key = (h.source, h.address, h.message, h.signature)
        if key not in seen:
            seen.add(key)
            uniq.append(h)
    return uniq


# --------------------------------------------------------------------------- #
# Self-test: generate and verify a known signed message locally
# --------------------------------------------------------------------------- #


def self_test() -> dict:
    from coincurve import PrivateKey

    priv = PrivateKey.from_int(0xDEADBEEFCAFE1234567890ABCDEF0123456789)
    message = "distinguished-kangaroo OSINT self-test message"
    pub_c = priv.public_key.format(compressed=True)
    expected_address = address_from_pubkey(pub_c, "p2pkh_compressed", network="mainnet")

    msg_hash = bitcoin_message_hash(message)
    rec_sig = priv.sign_recoverable(msg_hash, hasher=None)
    # coincurve returns r||s (64 bytes) + recid; prepend BIP137 header for compressed P2PKH.
    sig_body, recid = rec_sig[:64], rec_sig[64]
    header = 31 + recid
    signature_b64 = base64.b64encode(bytes([header]) + sig_body).decode("ascii")

    ok, candidates = verify_bitcoin_message(expected_address, message, signature_b64)
    return {
        "address": expected_address,
        "message": message,
        "signature": signature_b64,
        "verified": ok,
        "candidates": candidates,
    }


# --------------------------------------------------------------------------- #
# CLI
# --------------------------------------------------------------------------- #

DEFAULT_QUERIES_DDG = [
    '"BEGIN BITCOIN SIGNED MESSAGE"',
    '"Bitcoin Signed Message" "BEGIN BITCOIN SIGNATURE"',
    'site:bitcointalk.org "Bitcoin Signed Message"',
    'site:reddit.com/r/Bitcoin "signed message"',
    'site:github.com "BEGIN BITCOIN SIGNED MESSAGE"',
]

DEFAULT_QUERIES_GH = [
    "BEGIN BITCOIN SIGNED MESSAGE",
    "BEGIN BITCOIN SIGNATURE",
    "BEGIN SIGNATURE",
    "Bitcoin Signed Message",
    "Bitcoin signmessage",
    "bitcoin-cli signmessage",
    "BEGIN BITCOIN SIGNED MESSAGE extension:txt",
    "BEGIN BITCOIN SIGNED MESSAGE extension:md",
    "BEGIN BITCOIN SIGNED MESSAGE extension:sig",
    "BEGIN BITCOIN SIGNED MESSAGE extension:json",
    "BEGIN BITCOIN SIGNED MESSAGE filename:signed",
    "BEGIN BITCOIN SIGNED MESSAGE filename:signature",
]


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="Internet search agent for signed Bitcoin messages")
    p.add_argument("--query", action="append", dest="queries", default=[], help="add a search query")
    p.add_argument("--urls", nargs="+", default=[], help="directly scan these pages")
    p.add_argument(
        "--backend",
        choices=["gh", "github", "ddg", "composite", "none"],
        default="gh",
        help="search backend (default: gh; authenticated gh CLI: code/issues/prs)",
    )
    p.add_argument(
        "--gh-scope",
        nargs="+",
        default=["code", "issues", "prs"],
        choices=["code", "issues", "prs", "all"],
        help="gh search scopes to use (default: code issues prs)",
    )
    p.add_argument(
        "--github-token",
        default=os.environ.get("GITHUB_TOKEN"),
        help="GitHub token for code search (also reads GITHUB_TOKEN env var)",
    )
    p.add_argument(
        "--max-search-results",
        type=int,
        default=50,
        help="max result URLs to fetch from each search query (default 50)",
    )
    p.add_argument(
        "--max-search-pages",
        type=int,
        default=2,
        help="search result pages to traverse for the API/DDG backends (default 2)",
    )
    p.add_argument("--delay", type=float, default=DEFAULT_DELAY, help="seconds between HTTP requests")
    p.add_argument("--self-test", action="store_true", help="verify local synthetic signed message")
    p.add_argument("--no-search", action="store_true", help="skip search (use --urls only)")
    p.add_argument("--loop", action="store_true", help="run continuously, pausing between cycles")
    p.add_argument("--loop-delay", type=float, default=60.0, help="seconds between cycles when looping")
    p.add_argument("--max-cycles", type=int, default=0, help="max search cycles, 0 = infinite")
    p.add_argument(
        "--checkpoint",
        default="output/signed_btc_checkpoint.json",
        help="state file for loop resume / deduplication",
    )
    p.add_argument("-o", "--out-dir", default="output", help="output directory")
    return p


def create_backend(args: argparse.Namespace) -> SearchBackend | None:
    if args.backend == "ddg":
        return DDGSearch(max_pages=args.max_search_pages, delay=args.delay)
    if args.backend == "github":
        return GitHubCodeSearch(token=args.github_token, max_pages=args.max_search_pages)
    if args.backend == "gh":
        scopes = [s for s in args.gh_scope if s != "all"]
        if not scopes:
            scopes = ["code", "issues", "prs"]
        return GHCliAllSearch(max_results=args.max_search_results, scopes=tuple(scopes))
    if args.backend == "composite":
        return CompositeSearch(
            [
                GHCliCodeSearch(max_results=args.max_search_results),
                GitHubCodeSearch(token=args.github_token, max_pages=args.max_search_pages),
                DDGSearch(max_pages=args.max_search_pages, delay=args.delay),
            ]
        )
    return None


def handle_blocks_for_url(
    url: str,
    raw_blocks: list[dict],
    hits: list[Hit],
    errors: list[str],
) -> None:
    for block in raw_blocks:
        if "error" in block:
            errors.append(f"{url}: {block['error']}")
            continue
        try:
            ok, candidates = verify_bitcoin_message(
                block["address"], block["message"], block["signature"]
            )
            note = "" if ok else "signature did not recover to stated address"
        except Exception as exc:
            errors.append(f"{url}: verify failed: {exc}")
            continue
        hits.append(
            Hit(
                source=block["source"],
                address=block["address"],
                message=block["message"],
                signature=block["signature"],
                format=block["format"],
                verified=ok,
                candidates=candidates,
                note=note,
            )
        )
        status = "VERIFIED" if ok else "unverified"
        print(f"  [{status}] {block['address']} from {url}")


def main() -> int:
    args = build_parser().parse_args()

    if args.self_test:
        result = self_test()
        print(json.dumps(result, indent=2))
        return 0 if result["verified"] else 1

    if not args.queries:
        args.queries = DEFAULT_QUERIES_GH if args.backend in ("gh", "composite", "github") else DEFAULT_QUERIES_DDG

    backend = create_backend(args) if not args.no_search else None

    out_dir = Path(args.out_dir)
    checkpoint_path = Path(args.checkpoint)
    state = load_checkpoint(checkpoint_path)
    seen: set[str] = set(state.get("urls_seen", []))
    hits: list[Hit] = [Hit(**h) for h in state.get("hits", [])]
    cycle = state.get("cycle", 0)

    # Seed URLs are processed once, then checkpoint preserves progress.
    for url in args.urls:
        if url in seen:
            continue
        seen.add(url)
        time.sleep(args.delay)
        handle_blocks_for_url(url, fetch_and_extract(url), hits, [])

    while True:
        cycle += 1
        args.cycle = cycle
        cycle_errors: list[str] = []
        print(f"\n=== Cycle {cycle} ===")

        if backend:
            for query in args.queries:
                print(f"Searching: {query}")
                try:
                    results = backend.search(query, max_results=args.max_search_results)
                except Exception as exc:
                    cycle_errors.append(f"search failed for {query!r}: {exc}")
                    continue
                print(f"  {len(results)} result(s)")
                for title, url in results:
                    if url in seen:
                        continue
                    seen.add(url)
                    time.sleep(args.delay)
                    handle_blocks_for_url(url, fetch_and_extract(url), hits, cycle_errors)

        hits = dedup_hits(hits)
        write_outputs(hits, cycle_errors, out_dir, args)
        save_checkpoint(checkpoint_path, seen, hits, cycle, args.queries)

        print(
            f"Cycle {cycle} done: {sum(1 for h in hits if h.verified)} verified, "
            f"{len(hits)} total, {len(seen)} URLs seen"
        )

        if not args.loop or (args.max_cycles > 0 and cycle >= args.max_cycles):
            break

        print(f"Sleeping {args.loop_delay}s before next cycle...")
        try:
            time.sleep(args.loop_delay)
        except KeyboardInterrupt:
            print("Interrupted by user")
            break

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
