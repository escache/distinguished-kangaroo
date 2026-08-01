"""Round-robin / sharded Esplora API client with failover across public mirrors."""

from __future__ import annotations

import hashlib
import json
import threading
import time
import urllib.error
import urllib.request
from typing import Any

# Esplora-compatible public mirrors (verified reachable from cloud agents).
DEFAULT_BASES: tuple[str, ...] = (
    "https://mempool.space/api",
    "https://blockstream.info/api",
    "https://mempool.emzy.de/api",
    "https://mempool.ninja/api",
    "https://mempool.bitaroo.net/api",
)

DEFAULT_RETRIES = 4
DEFAULT_TIMEOUT = 90.0
COOLDOWN_SEC = 30.0


class MultiEsplora:
    """Spread blockchain reads across multiple Esplora mirrors."""

    def __init__(
        self,
        bases: tuple[str, ...] | list[str] | None = None,
        *,
        timeout: float = DEFAULT_TIMEOUT,
        retries: int = DEFAULT_RETRIES,
        min_delay: float = 0.04,
    ) -> None:
        self.bases = tuple(bases or DEFAULT_BASES)
        if not self.bases:
            raise ValueError("at least one API base required")
        self.timeout = timeout
        self.retries = retries
        self.min_delay = min_delay
        self._lock = threading.Lock()
        self._rr = 0
        self._cooldown_until: dict[str, float] = {b: 0.0 for b in self.bases}
        self.stats: dict[str, dict[str, int]] = {
            b: {"ok": 0, "fail": 0, "failover_from": 0} for b in self.bases
        }
        self.total_requests = 0
        self.total_failovers = 0

    def _active_bases(self) -> list[str]:
        now = time.monotonic()
        active = [b for b in self.bases if self._cooldown_until.get(b, 0) <= now]
        return active or list(self.bases)

    def _shard_index(self, key: str) -> int:
        digest = hashlib.sha256(key.encode()).digest()
        return int.from_bytes(digest[:4], "big") % len(self.bases)

    def _order_bases(self, key: str) -> list[str]:
        active = self._active_bases()
        if not key:
            with self._lock:
                start = self._rr % len(active)
                self._rr += 1
            return [active[(start + i) % len(active)] for i in range(len(active))]
        preferred = self.bases[self._shard_index(key)]
        if preferred in active:
            rest = [b for b in active if b != preferred]
            return [preferred] + rest
        return active

    def _request(self, base: str, path: str) -> bytes:
        path = path if path.startswith("/") else f"/{path}"
        url = f"{base}{path}"
        req = urllib.request.Request(url, headers={"User-Agent": "multi-esplora/1.0"})
        with urllib.request.urlopen(req, timeout=self.timeout) as resp:
            return resp.read()

    def _cooldown(self, base: str) -> None:
        self._cooldown_until[base] = time.monotonic() + COOLDOWN_SEC

    def fetch_bytes(self, path: str, *, key: str = "") -> bytes:
        last_err: Exception | None = None
        bases = self._order_bases(key)
        for attempt in range(self.retries):
            for base in bases:
                try:
                    if self.min_delay:
                        time.sleep(self.min_delay)
                    data = self._request(base, path)
                    with self._lock:
                        self.stats[base]["ok"] += 1
                        self.total_requests += 1
                    return data
                except urllib.error.HTTPError as e:
                    last_err = e
                    with self._lock:
                        self.stats[base]["fail"] += 1
                        self.total_failovers += 1
                    if e.code in (429, 502, 503, 504):
                        self._cooldown(base)
                except Exception as e:
                    last_err = e
                    with self._lock:
                        self.stats[base]["fail"] += 1
                        self.total_failovers += 1
                    self._cooldown(base)
            time.sleep(2**attempt * 0.5)
        raise RuntimeError(f"all Esplora mirrors failed for {path}: {last_err}")

    def fetch_text(self, path: str, *, key: str = "") -> str:
        return self.fetch_bytes(path, key=key).decode().strip()

    def get_json(self, path: str, *, key: str = "") -> Any:
        return json.loads(self.fetch_bytes(path, key=key))

    # --- Convenience wrappers (shard key = resource id) -----------------------

    def block_height_hash(self, height: int, cache: dict[int, str]) -> str:
        if height not in cache:
            cache[height] = self.fetch_text(f"/block-height/{height}", key=f"height:{height}")
        return cache[height]

    def tx(self, txid: str, cache: dict[str, dict]) -> dict:
        if txid not in cache:
            cache[txid] = self.get_json(f"/tx/{txid}", key=f"tx:{txid}")
        return cache[txid]

    def block_txs(self, height: int, bh_cache: dict[int, str], tx_cache: dict[int, list]) -> list[dict]:
        if height in tx_cache:
            return tx_cache[height]
        bh = self.block_height_hash(height, bh_cache)
        start = 0
        txs: list[dict] = []
        while True:
            batch = self.get_json(f"/block/{bh}/txs/{start}", key=f"block:{bh}")
            if not batch:
                break
            txs.extend(batch)
            start += len(batch)
            if len(batch) < 25:
                break
        tx_cache[height] = txs
        return txs

    def address_txs(self, address: str, max_txs: int = 25) -> list[dict]:
        txs: list[dict] = []
        path: str | None = f"/address/{address}/txs"
        while path and len(txs) < max_txs:
            batch = self.get_json(path, key=f"addr:{address}")
            if not batch:
                break
            txs.extend(batch)
            if len(batch) < 25:
                break
            last = batch[-1]["txid"]
            path = f"/address/{address}/txs/chain/{last}"
        return txs[:max_txs]

    def tip_height(self) -> int:
        return int(self.fetch_text("/blocks/tip/height", key="tip"))

    def stats_summary(self) -> dict:
        return {
            "mirrors": list(self.bases),
            "total_requests": self.total_requests,
            "total_failovers": self.total_failovers,
            "per_mirror": self.stats,
        }
