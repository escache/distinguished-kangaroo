#!/usr/bin/env python3
"""Thin launcher: characterize files with governed semantics headers.

Usage::

    python3 examples/characterize_files.py analyze_set_bits.py --dry-run
    python3 examples/characterize_files.py "analyze_*.py" --write
    python3 examples/characterize_files.py agentflow/file_semantics.py --json
"""

from __future__ import annotations

import sys

from agentflow.characterization import run_characterization_cli


def main(argv: list[str] | None = None) -> int:
    args = argv if argv is not None else sys.argv[1:]
    if not args or args[0] in {"-h", "--help"}:
        print(__doc__.strip())
        return 0

    write = "--write" in args
    json_out = "--json" in args
    dry_run = "--dry-run" in args
    if dry_run and write:
        print("Use only one of --dry-run or --write", file=sys.stderr)
        return 1

    flags = {"--write", "--json", "--dry-run", "--policy", "--registry", "--transcript"}
    paths: list[str] = []
    policy = None
    registry = None
    transcript = None
    i = 0
    while i < len(args):
        arg = args[i]
        if arg in ("--policy", "--registry", "--transcript"):
            if i + 1 >= len(args):
                print(f"Missing value for {arg}", file=sys.stderr)
                return 1
            if arg == "--policy":
                policy = args[i + 1]
            elif arg == "--registry":
                registry = args[i + 1]
            else:
                transcript = args[i + 1]
            i += 2
            continue
        if arg not in flags:
            paths.append(arg)
        i += 1

    if not paths:
        print("Provide at least one path or glob", file=sys.stderr)
        return 1

    return run_characterization_cli(
        paths,
        write=write,
        json_output=json_out,
        policy_path=policy,
        registry_path=registry,
        transcript_path=transcript,
    )


if __name__ == "__main__":
    raise SystemExit(main())
