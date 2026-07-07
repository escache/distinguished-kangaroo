"""Demo modular NSV primitives + pre-built compounds defined in a definition.

    python examples/run_nsv.py

Shows: loading definitions, validating port compatibility, decomposing a
compound into its primitives, running a compound through the harness (one traced
step per primitive), and checking which NSVs can "accept" a compound's output.
"""

from __future__ import annotations

import os

from agentflow import Harness, NSVDefinitions, RunContext


def main() -> None:
    here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    defs = NSVDefinitions.load(os.path.join(here, "examples", "nsv_definitions.toml"))

    print(f"Primitives ({len(defs.primitives)}):")
    for prim in defs.primitives.values():
        print(f"  {prim.name:9s} [{prim.in_type} -> {prim.out_type}]  {prim.responsibility}")

    print(f"\nCompounds ({len(defs.compounds)}):")
    for name in sorted(defs.compounds):
        in_t, out_t = defs.ports_of(name)
        print(f"  {name:28s} [{in_t} -> {out_t}]  = {' -> '.join(defs.decompose(name))}")

    problems = defs.validate()
    print(f"\nValidation: {'OK (ports compatible)' if not problems else problems}")

    target = "BEGIN_GATEWAY_ZERO_TRANSFER"
    print(f"\nDecompose {target}: {' -> '.join(defs.decompose(target))}")

    # Run the compound through the existing harness (one step per primitive).
    spec = defs.to_spec()
    harness = Harness(spec, registry=defs.build_registry())
    report = harness.run_flow(target, RunContext())
    print(f"\n[harness] {report.summary}")
    for outcome in report.outcomes:
        print(f"  [{outcome.status}] {outcome.action}")

    # Compatibility: which NSVs accept this compound's `receipt` output?
    consumers = defs.compatible_consumers(target)
    print(f"\n'{target}' (out=receipt) is accepted by: {consumers or 'none'}")

    print(
        f"  compatible({target} -> VERIFY_ARCHIVE) = "
        f"{defs.compatible(target, 'VERIFY_ARCHIVE')}"
    )
    print(
        f"  compatible({target} -> GATEWAY_ZERO_TRANSFER) = "
        f"{defs.compatible(target, 'GATEWAY_ZERO_TRANSFER')}  (receipt != session)"
    )

    # The same definition materializes two explicit artifacts:
    ref = defs.reference_dict()
    print(
        f"\nReference (technical): {len(ref['primitives'])} primitives + "
        f"{len(ref['composites'])} composites defined explicitly."
    )
    out_dir = os.path.join(here, "generated")
    summary = defs.write_package(out_dir)
    print(
        f"Code patterns: wrote {summary['primitives']} primitive + "
        f"{summary['composites']} composite stubs to {summary['package']}"
    )


if __name__ == "__main__":
    main()
