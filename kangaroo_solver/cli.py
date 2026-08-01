"""CLI for kangaroo_solver utilities."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from .external_schema import validate_external_dataset


def cmd_validate_external(path: Path) -> int:
    results = validate_external_dataset(path)
    passed = sum(1 for r in results if r.ok)
    failed = len(results) - passed
    for r in results:
        print(r.message())
    print(f"\nSummary: {passed}/{len(results)} passed, {failed} failed")
    return 0 if failed == 0 else 1


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="kangaroo_solver")
    sub = parser.add_subparsers(dest="command", required=True)

    validate = sub.add_parser(
        "validate_external",
        help="Validate external oracle-slot JSON against decompose_full()",
    )
    validate.add_argument("path", type=Path, help="Path to JSON dataset")
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.command == "validate_external":
        return cmd_validate_external(args.path)
    parser.error(f"unknown command {args.command}")
    return 2


if __name__ == "__main__":
    sys.exit(main())
