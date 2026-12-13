#!/usr/bin/env python3
"""Unified-hunt gate: Tier discipline + slot contract + optional deny-list dump.

Examples
--------
  python3 scripts/gate_unified_hunt.py --deny-list
  python3 scripts/gate_unified_hunt.py --methods d1_kangaroo high_n_minmax
  python3 scripts/gate_unified_hunt.py --manifest output/ctheory_gpu_d1/manifest.json
  python3 scripts/gate_unified_hunt.py --seal-manifest output/ctheory_gpu_d1/manifest.json
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from kangaroo_solver.miss_ladder import ladder_to_dict, plan_miss_ladder, write_ladder_plan
from kangaroo_solver.slot_contract import (
    SLOT_CONTRACT_VERSION,
    contract_banner,
    seal_manifest_for_gpu,
)
from kangaroo_solver.tier_discipline import (
    deny_list_markdown,
    load_and_validate_manifest,
    validate_plan_methods,
)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--deny-list", action="store_true", help="Print Tier-III deny list")
    ap.add_argument("--banner", action="store_true", help="Print frozen slot-contract banner")
    ap.add_argument("--methods", nargs="*", default=None, help="Gate declared hunt methods")
    ap.add_argument("--manifest", type=Path, help="Validate an exported GPU manifest")
    ap.add_argument(
        "--seal-manifest",
        type=Path,
        help="Stamp slot_contract + finalize BEC digest in-place (or -o)",
    )
    ap.add_argument("-o", type=Path, help="Output path for sealed manifest / ladder plan")
    ap.add_argument(
        "--miss-ladder",
        action="store_true",
        help="Emit next miss-ladder step JSON",
    )
    ap.add_argument(
        "--completed",
        nargs="*",
        default=[],
        help="Completed miss-ladder steps",
    )
    ap.add_argument(
        "--propose-retry",
        default=None,
        help="Optional method someone wants to retry (will be blocked if Tier III)",
    )
    ap.add_argument("--puzzle", type=int, default=135)
    args = ap.parse_args()

    if args.deny_list:
        print(deny_list_markdown())
        return 0

    if args.banner:
        print(contract_banner())
        print(f"version={SLOT_CONTRACT_VERSION}")
        return 0

    if args.miss_ladder:
        state = plan_miss_ladder(
            completed=args.completed,
            proposed_retry=args.propose_retry,
            puzzle=args.puzzle,
        )
        payload = ladder_to_dict(state)
        text = json.dumps(payload, indent=2, default=str)
        if args.o:
            write_ladder_plan(args.o, state)
            print(f"Wrote miss-ladder plan → {args.o}")
        else:
            print(text)
        return 1 if state.blocked else 0

    if args.methods is not None:
        report = validate_plan_methods(args.methods, target=str(args.puzzle))
        print(json.dumps(report.to_dict(), indent=2))
        return 0 if report.ok else 2

    if args.seal_manifest:
        manifest = json.loads(args.seal_manifest.read_text())
        sealed = seal_manifest_for_gpu(manifest, puzzle=args.puzzle)
        out = args.o or args.seal_manifest
        out.write_text(json.dumps(sealed, indent=2))
        print(f"Sealed manifest → {out}")
        print(f"  slot_contract={sealed['slot_contract']['version']}")
        print(f"  bec.sha256={sealed.get('bec', {}).get('manifest_sha256', '')[:16]}…")
        print(f"  gate_ok={sealed['tier_discipline']['ok']}")
        return 0

    if args.manifest:
        report = load_and_validate_manifest(args.manifest, puzzle=args.puzzle)
        print(json.dumps(report.to_dict(), indent=2))
        return 0 if report.ok else 2

    ap.print_help()
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
