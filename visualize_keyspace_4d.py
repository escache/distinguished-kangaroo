#!/usr/bin/env python3
"""Render an animated 4D visualization of puzzle key -> pubkey -> address relations.

Examples::

    python visualize_keyspace_4d.py                        # all targets, ring layout
    python visualize_keyspace_4d.py --layout digest         # spoke angle from hash160
    python visualize_keyspace_4d.py --layout raw --max-bits 80
    python visualize_keyspace_4d.py --json output/keyspace_4d.json
"""

from __future__ import annotations

import argparse
from pathlib import Path

from kangaroo_solver.keyspace_4d import LAYOUTS, build_scene, write_html

DEFAULT_HTML = Path("output") / "keyspace_4d.html"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--layout", choices=LAYOUTS, default="ring",
                        help="ring: spokes indexed by bit depth; digest: spokes from hash160; "
                             "raw: normalized cryptographic values")
    parser.add_argument("--max-bits", type=int, default=None,
                        help="only embed puzzles up to this bit index")
    parser.add_argument("--no-keys", action="store_true",
                        help="omit solved private-key nodes")
    parser.add_argument("--out", type=Path, default=DEFAULT_HTML,
                        help=f"HTML output path (default: {DEFAULT_HTML})")
    parser.add_argument("--json", type=Path, default=None,
                        help="also write the raw scene as JSON")
    parser.add_argument("--title", default=None, help="page title")
    args = parser.parse_args(argv)

    scene = build_scene(max_bits=args.max_bits, layout=args.layout,
                        include_keys=not args.no_keys)
    html = write_html(scene, args.out, title=args.title)
    print(f"scene: {int(scene.stats['puzzles'])} puzzles, {len(scene.nodes)} nodes, "
          f"{len(scene.edges)} edges, layout={scene.layout}")
    print(f"corr(pubkey.x, address hash160) = {scene.stats['pubkey_address_corr']}")
    for name in ("key_position", "pubkey_x", "hash160"):
        print(f"KS {name:<13} D={scene.stats[f'ks_{name}_d']:.4f} "
              f"p={scene.stats[f'ks_{name}_p']:.4f} n={int(scene.stats[f'ks_{name}_n'])}")
    print(f"html:  {html}")
    if args.json:
        args.json.parent.mkdir(parents=True, exist_ok=True)
        args.json.write_text(scene.to_json(indent=2))
        print(f"json:  {args.json}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
