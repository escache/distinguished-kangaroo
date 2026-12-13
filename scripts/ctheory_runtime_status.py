#!/usr/bin/env python3
"""Show / enforce the ctheory-kangaroo architecture.

  python3 scripts/ctheory_runtime_status.py
  python3 scripts/ctheory_runtime_status.py --require-rust
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from kangaroo_solver.runtime import get_registry, require_rust_base, rust_base_available


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--require-rust", action="store_true")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()

    if args.require_rust:
        info = require_rust_base(allow_python_fallback=False)
        print(f"base_ok {info.name}: {info.speedup_note}")

    status = get_registry().status()
    status["rust_base_available"] = rust_base_available()
    if args.json:
        print(json.dumps(status, indent=2))
    else:
        print("Architecture:")
        for line in status["architecture"]:
            print(f"  {line}")
        print(f"Base: {status['base']}")
        print("Modules:")
        for m in status["modules"]:
            print(
                f"  {m['id']:18} rust={m['rust']:6} cuda={m['cuda']:6} "
                f"active={m['active']}  {m['cuda_path']}"
            )
    return 0 if rust_base_available() or not args.require_rust else 2


if __name__ == "__main__":
    raise SystemExit(main())
