#!/usr/bin/env python3
"""
Pollard's kangaroo solve pipeline.

Usage:
  python solve.py parse data/original_binary_input.txt
  python solve.py crossref data/original_binary_input.txt
  python solve.py classify data/original_binary_input.txt --puzzle 135
  python solve.py try-all data/original_binary_input.txt
  python solve.py solve data/original_binary_input.txt --puzzle 135
  python solve.py solve data/original_binary_input.txt --all-kangaroo
  python solve.py export-kangaroo --puzzle 135 -o output/puzzle135.txt
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

from kangaroo_solver.collision import (
    classify_point_for_puzzle,
    detect_collisions,
    find_verified_key_for_puzzle,
    try_all_collisions,
)
from kangaroo_solver.dp_parser import parse_file
from kangaroo_solver.export import export_dp_set, export_kangaroo_config, export_work_report
from kangaroo_solver.puzzle_db import get_puzzle, kangaroo_targets, load_puzzles
from kangaroo_solver.secp256k1 import N, compress_pubkey, lift_x, scalar_mul, verify_private_key


def ripemd160(data: bytes) -> bytes:
    h = hashlib.new("ripemd160")
    h.update(data)
    return h.digest()


def p2pkh_address(pub_hex: str) -> str:
    h160 = ripemd160(hashlib.sha256(bytes.fromhex(pub_hex)).digest())
    versioned = b"\x00" + h160
    checksum = hashlib.sha256(hashlib.sha256(versioned).digest()).digest()[:4]
    payload = versioned + checksum
    alphabet = "123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz"
    n = int.from_bytes(payload, "big")
    chars = []
    while n:
        n, r = divmod(n, 58)
        chars.append(alphabet[r])
    pad = sum(1 for b in payload if b == 0)
    return alphabet[0] * pad + "".join(reversed(chars))


def cmd_parse(args: argparse.Namespace) -> int:
    result = parse_file(args.input)
    out_dir = Path(args.output)
    out_dir.mkdir(parents=True, exist_ok=True)

    export_work_report(result, out_dir / "parse_report.txt")
    export_dp_set(result.points, out_dir / "dp_set.txt")

    payload = {
        "count": len(result.points),
        "notes": result.notes,
        "points": [
            {
                "index": p.index,
                "x_hex": p.x_hex,
                "distance": p.distance,
                "herd": p.herd,
                "bit_offset": p.bit_offset,
                "metadata_len": p.metadata_len,
            }
            for p in result.points
        ],
    }
    (out_dir / "parsed_points.json").write_text(json.dumps(payload, indent=2))

    print(f"Parsed {len(result.points)} distinguished points -> {out_dir}/")
    for note in result.notes:
        print(f"  {note}")
    return 0


def cmd_crossref(args: argparse.Namespace) -> int:
    result = parse_file(args.input)
    puzzles = load_puzzles()

    our_x = {p.x_hex for p in result.points}
    our_h160 = set()
    our_addr = set()
    for p in result.points:
        pt = lift_x(p.x)
        pub = compress_pubkey(pt)
        h160 = ripemd160(hashlib.sha256(bytes.fromhex(pub)).digest()).hex()
        our_h160.add(h160)
        our_addr.add(p2pkh_address(pub))

    matches = []
    for t in puzzles:
        if t.public_key and t.public_key[2:66].lower() in our_x:
            matches.append(("x/pubkey", t.number, t.address))
        if t.hash160 in our_h160:
            matches.append(("hash160", t.number, t.address))
        if t.address in our_addr:
            matches.append(("address", t.number, t.address))

    print(f"Cross-referenced {len(result.points)} DPs against {len(puzzles)} puzzles")
    if matches:
        for kind, num, addr in matches:
            print(f"  MATCH [{kind}] puzzle #{num}: {addr}")
        return 0
    print("  No matches (expected — DPs are walk intermediates, not puzzle targets)")
    return 0


def cmd_classify(args: argparse.Namespace) -> int:
    result = parse_file(args.input)
    target = get_puzzle(args.puzzle)
    if not target:
        print(f"Unknown puzzle #{args.puzzle}", file=sys.stderr)
        return 1

    print(f"Classifying {len(result.points)} DPs against puzzle #{target.number}")
    print(f"  Range: {target.range_min:#x} .. {target.range_max:#x}")
    print(f"  Target: {target.public_key or '(no pubkey)'}")
    print(f"  Address: {target.address}")
    print()

    for p in result.points:
        c = classify_point_for_puzzle(p, target)
        dist = p.distance if p.distance is not None else "?"
        print(
            f"DP{p.index:02d} x={p.x_hex[:16]}... "
            f"dist={dist} -> {c.herd} ({c.confidence}): {c.reason}"
        )
    return 0


def verify_for_puzzle(d: int, target, hash160_fn) -> bool:
    if not (target.range_min <= d <= target.range_max):
        return False
    if target.public_key:
        return verify_private_key(d, target.public_key)
    if target.hash160:
        return hash160_fn(d) == target.hash160
    return False


def cmd_try_all(args: argparse.Namespace) -> int:
    """Exhaustively test all 160 puzzles with every DP combination."""
    from kangaroo_solver.secp256k1 import recover_private_key

    result = parse_file(args.input)
    points = result.points
    puzzles = load_puzzles()
    out_dir = Path(args.output)
    out_dir.mkdir(parents=True, exist_ok=True)

    def hash160_from_d(d: int) -> str:
        pt = scalar_mul(d)
        if not pt:
            return ""
        pub = compress_pubkey(pt)
        return ripemd160(hashlib.sha256(bytes.fromhex(pub)).digest()).hex()

    distance_ops = [
        ("k1+dist", lambda k1, k2, dist: (k1 + dist) % N),
        ("k1-dist", lambda k1, k2, dist: (k1 - dist) % N),
        ("k2-dist", lambda k1, k2, dist: (k2 - dist) % N),
        ("k2+dist", lambda k1, k2, dist: (k2 + dist) % N),
        ("dist", lambda k1, k2, dist: dist % N),
    ]

    print(f"Trying all {len(puzzles)} puzzles against {len(points)} distinguished points")
    print(f"  DPs with distance: {sum(1 for p in points if p.distance is not None)}")
    print()

    hits: list[dict] = []
    our_x = {p.x_hex for p in points}
    our_h160: set[str] = set()
    for p in points:
        pub = compress_pubkey(lift_x(p.x))
        our_h160.add(ripemd160(hashlib.sha256(bytes.fromhex(pub)).digest()).hex())

    for t in puzzles:
        if t.public_key and t.public_key[2:66].lower() in our_x:
            hits.append({"puzzle": t.number, "method": "direct_x_match", "key": None})
        if t.hash160 in our_h160:
            hits.append({"puzzle": t.number, "method": "direct_hash160_match", "key": None})

    # Collision pairs (same x required for real kangaroo; also try all dist pairs)
    pts_dist = [p for p in points if p.distance is not None]
    for t in puzzles:
        for i, a in enumerate(pts_dist):
            for b in pts_dist[i + 1 :]:
                for tame, wild, label in ((a, b, "pair"), (b, a, "pair_rev")):
                    d = recover_private_key(t.range_min, tame.distance, wild.distance)
                    if verify_for_puzzle(d, t, hash160_from_d):
                        hits.append({
                            "puzzle": t.number,
                            "method": f"collision_{label}",
                            "key": f"{d:064x}",
                            "tame_dp": tame.index,
                            "wild_dp": wild.index,
                        })

        for p in pts_dist:
            for op_name, fn in distance_ops:
                d = fn(t.range_min, t.range_max, p.distance)
                if verify_for_puzzle(d, t, hash160_from_d):
                    hits.append({
                        "puzzle": t.number,
                        "method": f"heuristic_{op_name}",
                        "key": f"{d:064x}",
                        "dp": p.index,
                    })

            if p.metadata_bits:
                for width in (32, 64, 128):
                    if len(p.metadata_bits) < width:
                        continue
                    dist = int(p.metadata_bits[:width], 2)
                    for op_name, fn in distance_ops:
                        d = fn(t.range_min, t.range_max, dist)
                        if verify_for_puzzle(d, t, hash160_from_d):
                            hits.append({
                                "puzzle": t.number,
                                "method": f"meta_{op_name}_{width}b",
                                "key": f"{d:064x}",
                                "dp": p.index,
                            })

    report = {
        "puzzles_tested": len(puzzles),
        "dps": len(points),
        "hits": hits,
        "hit_count": len(hits),
    }
    (out_dir / "try_all_puzzles_report.json").write_text(json.dumps(report, indent=2))

    if hits:
        print(f"*** {len(hits)} VERIFIED HIT(S) ***")
        for h in hits:
            print(f"  Puzzle #{h['puzzle']} via {h['method']}: {h.get('key', 'n/a')}")
    else:
        print("No verified private key for any of 160 puzzles.")
        print()
        print("Checks performed per puzzle:")
        print("  - Direct x-coordinate / pubkey / hash160 match")
        print("  - Kangaroo collision pairs (all DP distance combinations)")
        print("  - Heuristic key = k1±dist, k2±dist, dist")
        print("  - Metadata field brute-force (32/64/128-bit distance candidates)")
        print()
        print(f"Report saved: {out_dir / 'try_all_puzzles_report.json'}")

    return 0 if hits else 1


def cmd_solve(args: argparse.Namespace) -> int:
    result = parse_file(args.input)
    out_dir = Path(args.output)
    out_dir.mkdir(parents=True, exist_ok=True)

    if args.all_kangaroo:
        targets = kangaroo_targets()
    elif args.puzzle:
        t = get_puzzle(args.puzzle)
        if not t:
            print(f"Unknown puzzle #{args.puzzle}", file=sys.stderr)
            return 1
        targets = [t]
    else:
        print("Specify --puzzle N or --all-kangaroo", file=sys.stderr)
        return 1

    print(f"Attempting kangaroo solve with {len(result.points)} distinguished points")
    print(f"  Points with distance metadata: {sum(1 for p in result.points if p.distance is not None)}")
    print(f"  Internal same-x collisions: {len(detect_collisions(result.points))}")
    print()

    # Points with distance but no same-x pairs cannot yield a key alone.
    if sum(1 for p in result.points if p.distance is not None) < 2:
        print("WARNING: Fewer than 2 DPs have distance metadata — cannot recover key from this file alone.")
        print("         Next step: merge with tame/wild workfiles from a GPU kangaroo run.")

    solved_any = False
    for target in targets:
        if not target.public_key:
            continue
        solution = find_verified_key_for_puzzle(result.points, target)
        if solution and solution.verified:
            solved_any = True
            print(f"*** SOLVED puzzle #{solution.puzzle} ***")
            print(f"  Private key: {solution.private_key_hex}")
            print(f"  Verified:    d*G == target pubkey")
            (out_dir / f"solution_puzzle_{solution.puzzle}.txt").write_text(
                f"puzzle={solution.puzzle}\n"
                f"private_key={solution.private_key_hex}\n"
                f"pubkey={solution.pubkey}\n"
            )
        else:
            # Report best near-miss: try brute collision pairs anyway
            candidates = try_all_collisions(
                [p for p in result.points if p.distance is not None], target.range_min
            )
            valid = [
                (c, d)
                for c, d in candidates
                if verify_private_key(d, target.public_key)
                and target.range_min <= d <= target.range_max
            ]
            if valid:
                solved_any = True
                c, d = valid[0]
                print(f"*** SOLVED puzzle #{target.number} (brute pair) ***")
                print(f"  Private key: {d:064x}")
            elif args.all_kangaroo:
                pass  # quiet for bulk scan
            else:
                print(f"Puzzle #{target.number}: no verified collision")

    if not solved_any:
        print()
        print("No key recovered. Proper solve path:")
        print("  1. Export kangaroo config:  python solve.py export-kangaroo --puzzle 135")
        print("  2. Run GPU kangaroo (JeanLucPons/Kangaroo or RCKangaroo) on that config")
        print("  3. Merge workfiles / DP batches into collision detector")
        print("  4. Re-run: python solve.py solve <workfile> --puzzle 135")
        export_kangaroo_config(targets[0], out_dir / f"puzzle_{targets[0].number}_kangaroo.txt")
        export_dp_set(result.points, out_dir / "dp_set_for_merge.txt")
        print(f"\nExported starter files to {out_dir}/")

    return 0 if solved_any else 1


def cmd_export_kangaroo(args: argparse.Namespace) -> int:
    target = get_puzzle(args.puzzle)
    if not target or not target.public_key:
        print(f"Puzzle #{args.puzzle} not kangaroo-eligible", file=sys.stderr)
        return 1
    out = Path(args.output)
    out.parent.mkdir(parents=True, exist_ok=True)
    export_kangaroo_config(target, out)
    print(f"Kangaroo config for puzzle #{args.puzzle} -> {out}")
    print(f"  Range: {target.range_min:#x}")
    print(f"         {target.range_max:#x}")
    print(f"  Pubkey: {target.public_key}")
    print(f"  Address: {target.address}")
    print()
    print("Run with JeanLucPons/Kangaroo:")
    print(f"  ./_kangaroo -gpu -d 20 -w puzzle{args.puzzle}.work {out}")
    print("Or RCKangaroo (faster, SOTA):")
    print(f"  ./rckangaroo -range {target.range_min:#x} {target.range_max:#x} -pub {target.public_key}")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Bitcoin puzzle kangaroo solve pipeline")
    sub = parser.add_subparsers(dest="command", required=True)

    p_parse = sub.add_parser("parse", help="Parse distinguished point binary")
    p_parse.add_argument("input", type=Path)
    p_parse.add_argument("-o", "--output", default="output")
    p_parse.set_defaults(func=cmd_parse)

    p_cross = sub.add_parser("crossref", help="Cross-reference DPs vs all 160 puzzles")
    p_cross.add_argument("input", type=Path)
    p_cross.set_defaults(func=cmd_crossref)

    p_class = sub.add_parser("classify", help="Classify DPs as tame/wild for a puzzle")
    p_class.add_argument("input", type=Path)
    p_class.add_argument("--puzzle", type=int, required=True)
    p_class.set_defaults(func=cmd_classify)

    p_try = sub.add_parser("try-all", help="Exhaustively test all 160 puzzles")
    p_try.add_argument("input", type=Path)
    p_try.add_argument("-o", "--output", default="output")
    p_try.set_defaults(func=cmd_try_all)

    p_solve = sub.add_parser("solve", help="Attempt collision solve")
    p_solve.add_argument("input", type=Path)
    p_solve.add_argument("--puzzle", type=int)
    p_solve.add_argument("--all-kangaroo", action="store_true")
    p_solve.add_argument("-o", "--output", default="output")
    p_solve.set_defaults(func=cmd_solve)

    p_exp = sub.add_parser("export-kangaroo", help="Export Kangaroo solver config")
    p_exp.add_argument("--puzzle", type=int, default=135)
    p_exp.add_argument("-o", "--output", default="output/puzzle_kangaroo.txt")
    p_exp.set_defaults(func=cmd_export_kangaroo)

    args = parser.parse_args()
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
