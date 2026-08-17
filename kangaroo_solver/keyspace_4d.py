"""4D embedding of puzzle private keys, public keys, and addresses.

Every puzzle target contributes a derivation chain to a shared 4-space::

    private key  --[k*G]-->  public key  --[hash160]-->  address

Three layouts are available:

``raw``
    Coordinates are the normalized cryptographic values themselves, so the
    cloud shows how hashing destroys the curve geometry: ``x``/``y`` are the
    normalized secp256k1 point coordinates for a public key but the two halves
    of the hash160 digest for the address it derives to.

``ring``
    Each puzzle owns an angular spoke ``theta = 2*pi*(bits-1)/max_bits`` and
    each node kind owns a concentric shell (key < pubkey < address), so a
    derivation chain reads as a radial segment. ``z`` still carries the
    normalized cryptographic value of the node.

``digest``
    Same concentric shells as ``ring``, but the spoke angle comes from the
    puzzle's hash160 rather than its index. This matters for interpretation: in
    ``ring`` both ``theta`` and ``w`` are linear in the bit index, so the targets
    necessarily trace a one-turn helix — a property of the layout, not of the
    keys. Under ``digest`` that helix disappears unless the values themselves
    are structured.

In all layouts the fourth axis ``w`` is the keyspace depth (puzzle bit index),
which is what makes the animation useful: rotating in the ``xw``/``yw``/``zw``
planes sweeps the depth axis into view and shows the anchor tower as a
structure rather than a list.

The renderer is a self-contained HTML file (canvas 2D, no third-party JS): the
scene is rotated in all six 4D planes, projected 4D -> 3D -> 2D, and drawn with
painter ordering.
"""

from __future__ import annotations

import hashlib
import json
import math
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterable, Sequence

from kangaroo_solver.ctheory_arithmetic import ks_uniform
from kangaroo_solver.puzzle_db import PuzzleTarget, load_puzzles
from kangaroo_solver.secp256k1 import P, decompress_pubkey

TEMPLATE = Path(__file__).resolve().parent / "assets" / "keyspace_4d.html"

ROTATION_PLANES = ("xy", "xz", "xw", "yz", "yw", "zw")
HASH160_MODULUS = 1 << 160
LAYOUTS = ("ring", "raw", "digest")

#: Radial shell per node kind, used by the ``ring`` and ``digest`` layouts.
SHELL_RADIUS = {"key": 0.34, "pubkey": 0.68, "address": 1.0}


@dataclass(frozen=True)
class Node4D:
    """A single point of the scene."""

    id: str
    kind: str
    puzzle: int
    x: float
    y: float
    z: float
    w: float
    label: str
    detail: dict[str, str] = field(default_factory=dict)

    @property
    def coords(self) -> tuple[float, float, float, float]:
        return (self.x, self.y, self.z, self.w)


@dataclass(frozen=True)
class Edge4D:
    """A relationship between two nodes."""

    source: str
    target: str
    kind: str


@dataclass(frozen=True)
class Scene4D:
    layout: str
    max_bits: int
    nodes: list[Node4D]
    edges: list[Edge4D]
    stats: dict[str, float]

    def to_dict(self) -> dict:
        return {
            "layout": self.layout,
            "max_bits": self.max_bits,
            "nodes": [asdict(n) for n in self.nodes],
            "edges": [asdict(e) for e in self.edges],
            "stats": self.stats,
        }

    def to_json(self, indent: int | None = None) -> str:
        return json.dumps(self.to_dict(), indent=indent)


def unit(value: int, modulus: int) -> float:
    """Map ``0 <= value < modulus`` onto ``[-1, 1]``."""
    if modulus <= 0:
        raise ValueError("modulus must be positive")
    return 2.0 * (value % modulus) / modulus - 1.0


def hash160_of_pubkey(pub_hex: str) -> str:
    """RIPEMD160(SHA256(pubkey)) of a (compressed or uncompressed) public key."""
    raw = bytes.fromhex(pub_hex.strip())
    digest = hashlib.new("ripemd160", hashlib.sha256(raw).digest()).digest()
    return digest.hex()


def _depth(bits: int, max_bits: int) -> float:
    if max_bits <= 1:
        return 0.0
    return 2.0 * (bits - 1) / (max_bits - 1) - 1.0


def spoke_angle(puzzle: PuzzleTarget, max_bits: int, layout: str) -> float:
    """Angle of the puzzle's spoke.

    ``ring`` indexes the angle by bit depth, which couples it to the ``w`` axis
    and therefore *forces* a one-turn helix. ``digest`` derives it from the
    hash160 instead, so the angular order carries key material rather than the
    index.
    """
    if layout == "digest":
        return 2.0 * math.pi * (int(puzzle.hash160, 16) / HASH160_MODULUS)
    return 2.0 * math.pi * (puzzle.number - 1) / max(max_bits, 1)


def _plane(kind: str, theta: float) -> tuple[float, float]:
    """Return the ``(x, y)`` pair on the shell of ``kind`` at angle ``theta``."""
    if kind not in SHELL_RADIUS:
        raise ValueError(f"unknown node kind: {kind}")
    radius = SHELL_RADIUS[kind]
    return (radius * math.cos(theta), radius * math.sin(theta))


def _node(
    kind: str,
    puzzle: PuzzleTarget,
    max_bits: int,
    layout: str,
    raw_xy: tuple[float, float],
    z: float,
    label: str,
    detail: dict[str, str],
) -> Node4D:
    if layout == "raw":
        x, y = raw_xy
    else:
        x, y = _plane(kind, spoke_angle(puzzle, max_bits, layout))
    return Node4D(
        id=f"{kind}:{puzzle.number}",
        kind=kind,
        puzzle=puzzle.number,
        x=x,
        y=y,
        z=z,
        w=_depth(puzzle.number, max_bits),
        label=label,
        detail=detail,
    )


def embed_private_key(puzzle: PuzzleTarget, max_bits: int, layout: str = "ring") -> Node4D | None:
    """Embed the solved private key of ``puzzle``, or ``None`` if unsolved."""
    if not puzzle.private_key:
        return None
    k = int(puzzle.private_key, 16)
    span = max(puzzle.range_max - puzzle.range_min, 1)
    position = 2.0 * (k - puzzle.range_min) / span - 1.0
    density = 2.0 * bin(k).count("1") / max(puzzle.number, 1) - 1.0
    return _node(
        "key",
        puzzle,
        max_bits,
        layout,
        (position, density),
        position,
        f"#{puzzle.number} k",
        {
            "private key": puzzle.private_key.lstrip("0") or "0",
            "range position": f"{(k - puzzle.range_min) / span:.6f}",
            "set bits": f"{bin(k).count('1')}/{puzzle.number}",
        },
    )


def embed_pubkey(puzzle: PuzzleTarget, max_bits: int, layout: str = "ring") -> Node4D | None:
    """Embed the public key point of ``puzzle``, or ``None`` if it is unknown."""
    if not puzzle.has_pubkey:
        return None
    px, py = decompress_pubkey(puzzle.public_key)
    return _node(
        "pubkey",
        puzzle,
        max_bits,
        layout,
        (unit(px, P), unit(py, P)),
        unit(px, P),
        f"#{puzzle.number} P",
        {
            "public key": puzzle.public_key,
            "x": f"{px:064x}",
            "y parity": "even" if py % 2 == 0 else "odd",
        },
    )


def embed_address(puzzle: PuzzleTarget, max_bits: int, layout: str = "ring") -> Node4D:
    """Embed the address (hash160) of ``puzzle``."""
    digest = int(puzzle.hash160, 16)
    high = digest >> 80
    low = digest & ((1 << 80) - 1)
    return _node(
        "address",
        puzzle,
        max_bits,
        layout,
        (unit(high, 1 << 80), unit(low, 1 << 80)),
        unit(digest, HASH160_MODULUS),
        f"#{puzzle.number} A",
        {
            "address": puzzle.address,
            "hash160": puzzle.hash160,
            "btc range": f"2^{puzzle.number - 1} .. 2^{puzzle.number}",
        },
    )


def pearson(xs: Sequence[float], ys: Sequence[float]) -> float:
    """Pearson correlation of two equal-length samples (0.0 when degenerate)."""
    n = len(xs)
    if n != len(ys) or n < 2:
        return 0.0
    mx = sum(xs) / n
    my = sum(ys) / n
    cov = sum((a - mx) * (b - my) for a, b in zip(xs, ys))
    vx = sum((a - mx) ** 2 for a in xs)
    vy = sum((b - my) ** 2 for b in ys)
    if vx <= 0.0 or vy <= 0.0:
        return 0.0
    return cov / math.sqrt(vx * vy)


def uniformity(targets: Sequence[PuzzleTarget]) -> dict[str, float]:
    """KS test of the embedded quantities against U[0, 1).

    Answers the only interesting question the picture raises: is any visible
    structure in the values, or only in the layout? Reports the statistic and
    p-value for the private-key position inside its interval, the public-key
    ``x`` coordinate, and the hash160 digest.
    """
    key_pos = [
        (int(p.private_key, 16) - p.range_min) / max(p.range_max - p.range_min, 1)
        for p in targets
        if p.private_key
    ]
    pub_x = [decompress_pubkey(p.public_key)[0] / P for p in targets if p.has_pubkey]
    digests = [int(p.hash160, 16) / HASH160_MODULUS for p in targets]

    out: dict[str, float] = {}
    for name, sample in (("key_position", key_pos), ("pubkey_x", pub_x), ("hash160", digests)):
        d, p_value = ks_uniform(sample)
        out[f"ks_{name}_d"] = round(d, 6)
        out[f"ks_{name}_p"] = round(p_value, 6)
        out[f"ks_{name}_n"] = float(len(sample))
    return out


def build_scene(
    puzzles: Iterable[PuzzleTarget] | None = None,
    *,
    max_bits: int | None = None,
    layout: str = "ring",
    include_keys: bool = True,
) -> Scene4D:
    """Build the 4D scene for ``puzzles`` (defaults to the bundled puzzle DB)."""
    if layout not in LAYOUTS:
        raise ValueError(f"layout must be one of {LAYOUTS}")
    targets = sorted(puzzles if puzzles is not None else load_puzzles(), key=lambda p: p.number)
    if max_bits is not None:
        targets = [p for p in targets if p.number <= max_bits]
    if not targets:
        raise ValueError("no puzzle targets to embed")
    depth = max(p.number for p in targets)

    nodes: list[Node4D] = []
    edges: list[Edge4D] = []
    pub_z: list[float] = []
    addr_z: list[float] = []
    prev_pub: str | None = None

    for puzzle in targets:
        address = embed_address(puzzle, depth, layout)
        pubkey = embed_pubkey(puzzle, depth, layout)
        key = embed_private_key(puzzle, depth, layout) if include_keys else None
        nodes.append(address)
        if pubkey is not None:
            nodes.append(pubkey)
            edges.append(Edge4D(pubkey.id, address.id, "hash160"))
            pub_z.append(pubkey.z)
            addr_z.append(address.z)
            if prev_pub is not None:
                edges.append(Edge4D(prev_pub, pubkey.id, "tower"))
            prev_pub = pubkey.id
        if key is not None:
            nodes.append(key)
            edges.append(Edge4D(key.id, (pubkey or address).id, "scalar-mul"))

    stats = {
        "puzzles": float(len(targets)),
        "nodes": float(len(nodes)),
        "edges": float(len(edges)),
        "known_pubkeys": float(sum(1 for p in targets if p.has_pubkey)),
        "solved": float(sum(1 for p in targets if p.solved)),
        "pubkey_address_corr": round(pearson(pub_z, addr_z), 6),
        **uniformity(targets),
    }
    return Scene4D(layout=layout, max_bits=depth, nodes=nodes, edges=edges, stats=stats)


def rotate4(
    point: Sequence[float], angles: dict[str, float]
) -> tuple[float, float, float, float]:
    """Rotate a 4-vector through the six coordinate planes, in ``ROTATION_PLANES`` order."""
    coords = {"x": point[0], "y": point[1], "z": point[2], "w": point[3]}
    for plane in ROTATION_PLANES:
        theta = angles.get(plane, 0.0)
        if not theta:
            continue
        a, b = plane[0], plane[1]
        ca, sa = math.cos(theta), math.sin(theta)
        u, v = coords[a], coords[b]
        coords[a] = u * ca - v * sa
        coords[b] = u * sa + v * ca
    return (coords["x"], coords["y"], coords["z"], coords["w"])


def project(
    point: Sequence[float], *, w_distance: float = 2.6, z_distance: float = 3.4
) -> tuple[float, float, float]:
    """Project 4D -> 3D -> 2D, returning ``(x, y, scale)``.

    ``scale`` is the combined perspective factor and doubles as the painter
    ordering key: larger means nearer to the viewer.
    """
    x, y, z, w = point[0], point[1], point[2], point[3]
    if w_distance <= 1.0 or z_distance <= 1.0:
        raise ValueError("viewer distances must exceed the unit hypercube radius")
    s4 = w_distance / (w_distance - w)
    x, y, z = x * s4, y * s4, z * s4
    s3 = z_distance / (z_distance - z)
    return (x * s3, y * s3, s4 * s3)


def render_html(scene: Scene4D, *, title: str = "Puzzle keyspace — 4D animation") -> str:
    """Inline ``scene`` into the standalone animation template."""
    template = TEMPLATE.read_text()
    generated = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    return (
        template.replace("__TITLE__", title)
        .replace("__GENERATED_AT__", generated)
        .replace("__SCENE_JSON__", scene.to_json())
    )


def write_html(scene: Scene4D, path: Path | str, *, title: str | None = None) -> Path:
    """Write the standalone animation for ``scene`` to ``path``."""
    out = Path(path)
    out.parent.mkdir(parents=True, exist_ok=True)
    html = render_html(scene, title=title) if title else render_html(scene)
    out.write_text(html)
    return out
