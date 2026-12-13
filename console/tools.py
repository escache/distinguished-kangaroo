"""Whitelisted research command catalog for the local console."""

from dataclasses import asdict, dataclass
from typing import Any


@dataclass(frozen=True)
class Param:
    name: str
    flag: str | None = None
    type: str = "str"
    choices: tuple[Any, ...] | None = None
    default: Any = None
    required: bool = False
    help: str = ""


@dataclass(frozen=True)
class Tool:
    id: str
    group: str
    label: str
    description: str
    argv: tuple[str, ...]
    params: tuple[Param, ...] = ()


def p(name: str, flag: str | None = None, type: str = "str", *,
      choices: tuple[Any, ...] | None = None, default: Any = None,
      required: bool = False, help: str = "") -> Param:
    return Param(name, flag, type, choices, default, required, help)


CATALOG = [
    Tool("kangaroo-parse", "Kangaroo pipeline", "Parse distinguished points",
         "Parse a distinguished-point binary into research records.",
         (".venv/bin/python", "solve.py", "parse"),
         (p("input", None, required=True, help="Input binary path"),
          p("output", "-o", default="output", help="Output directory"))),
    Tool("kangaroo-crossref", "Kangaroo pipeline", "Cross-reference points",
         "Cross-reference distinguished points against all 160 puzzles.",
         (".venv/bin/python", "solve.py", "crossref"),
         (p("input", None, required=True, help="Parsed input path"),)),
    Tool("kangaroo-classify", "Kangaroo pipeline", "Classify points",
         "Classify points as tame or wild for a selected target.",
         (".venv/bin/python", "solve.py", "classify"),
         (p("input", None, required=True, help="Parsed input path"),
          p("puzzle", "--puzzle", "int", help="Bitcoin puzzle number"),
          p("block1", "--block1", "bool", default=False),
          p("range_min", "--range-min", help="Hex range start for block 1"),
          p("range_max", "--range-max", help="Hex range end for block 1"))),
    Tool("kangaroo-try-all", "Kangaroo pipeline", "Try all puzzles",
         "Exhaustively test distinguished points against all puzzles.",
         (".venv/bin/python", "solve.py", "try-all"),
         (p("input", None, required=True, help="Parsed input path"),
          p("output", "-o", default="output"))),
    Tool("kangaroo-solve", "Kangaroo pipeline", "Solve collision",
         "Attempt a collision solve for a puzzle or block-1 target.",
         (".venv/bin/python", "solve.py", "solve"),
         (p("input", None, required=True, help="Parsed input path"),
          p("puzzle", "--puzzle", "int"),
          p("block1", "--block1", "bool", default=False),
          p("all_kangaroo", "--all-kangaroo", "bool", default=False),
          p("output", "-o", default="output"))),
    Tool("kangaroo-block1", "Kangaroo pipeline", "Block 1 pipeline",
         "Run the block-1 parse, classify, solve, and export pipeline.",
         (".venv/bin/python", "solve.py", "block1"),
         (p("input", None, default="data/original_binary_input.txt"),
          p("output", "-o", default="output"),
          p("trailing_range", "--trailing-range", "bool", default=False),
          p("trailing_bits", "--trailing-bits", "int", default=66))),
    Tool("kangaroo-export", "Kangaroo pipeline", "Export Kangaroo config",
         "Write a Kangaroo solver configuration for a puzzle or block 1.",
         (".venv/bin/python", "solve.py", "export-kangaroo"),
         (p("puzzle", "--puzzle", "int", default=135),
          p("block1", "--block1", "bool", default=False),
          p("output", "-o", default="output/puzzle_kangaroo.txt"))),

    Tool("ctheory-run", "C-Theory", "Run C-Theory",
         "Generate or run the C-Theory research pipeline. Export-only is safest for setup.",
         (".venv/bin/python", "run_ctheory.py"),
         (p("tier", "--tier", choices=("minimal", "focus", "quick", "normal", "wide")),
          p("mode", "--mode", choices=("phase3", "hunt", "both"), default="both"),
          p("r2_pct", "--r2-pct", "str", default="0.03"),
          p("max_slots", "--max-slots", "int"),
          p("export_only", "--export-only", "bool", default=True),
          p("no_trailing", "--no-trailing", "bool", default=False))),
    Tool("ctheory-gpu-export", "C-Theory", "Export GPU D1 slots",
         "Export C-Theory GPU D1 slot configurations.",
         (".venv/bin/python", "export_ctheory_gpu_d1.py"),
         (p("tier", "--tier", choices=("minimal", "narrow", "focus", "lattice", "quick", "normal", "wide"), default="focus"),
          p("max_slots", "--max-slots", "int"),
          p("max_delta2", "--max-delta2", "int", default=16),
          p("d1_preset", "--d1-preset", choices=("full", "puzzle_bounded", "high_n_minmax", "two_phase_high_n"), default="full"),
          p("d1_phase", "--d1-phase", "int", choices=(1, 2), default=1),
          p("gpus", "--gpus", "int", default=4),
          p("output", "-o", default="output/ctheory_gpu_d1"))),
    Tool("ctheory-backtest", "C-Theory", "Backtest C-Theory",
         "Backtest C-Theory predictions across solved puzzle keys.",
         (".venv/bin/python", "backtest_ctheory.py"),
         (p("r2_pct", "--r2-pct", "str", default="0.01"),
          p("output", "-o", default="output/ctheory_backtest.md"))),
    Tool("ctheory-analyze-135", "C-Theory", "Analyze puzzle 135",
         "Produce the C-Theory puzzle #135 analysis report or run self-tests.",
         (".venv/bin/python", "analyze_ctheory_puzzle135.py"),
         (p("self_test", "--self-test", "bool", default=True),
          p("verify_table", "--verify-table", "bool", default=False),
          p("output", "-o", default="output/ctheory_puzzle135.md"))),
    Tool("ctheory-confidence", "C-Theory", "Validate confidence",
         "Validate C-Theory tier coverage and confidence assumptions.",
         (".venv/bin/python", "validate_ctheory_confidence.py"),
         (p("live", "--live", "int", default=0),
          p("max_steps", "--max-steps", "int", default=50000000),
          p("output", "-o", default="output/ctheory_confidence_report.md"))),

    Tool("decompose-key", "Decompose", "Decompose private key",
         "Show the full five-level decomposition of a private key.",
         (".venv/bin/python", "decompose.py", "key"),
         (p("value", None, required=True, help="Integer or 0x-prefixed key"),)),
    Tool("decompose-tier", "Decompose", "Show puzzle tier",
         "Show deterministic anchors and frontier values for a puzzle.",
         (".venv/bin/python", "decompose.py", "tier"),
         (p("n", None, "int", default=135), p("no_trailing", "--no-trailing", "bool", default=False))),
    Tool("decompose-bands", "Decompose", "List decomposition bands",
         "List gamma-3 bands and R2 ranges for a puzzle.",
         (".venv/bin/python", "decompose.py", "bands"),
         (p("n", None, "int", default=135), p("limit", "--limit", "int", default=6))),
    Tool("decompose-delta2", "Decompose", "List Delta-2 hints",
         "List strategic phase-2 Delta-2 hints for an R2/C2 slot.",
         (".venv/bin/python", "decompose.py", "delta2"),
         (p("puzzle", None, "int", default=135), p("r2", "--r2", "int", required=True),
          p("c2", "--c2", "int", required=True), p("limit", "--limit", "int"))),
    Tool("decompose-phase2", "Decompose", "Generate phase-2 candidates",
         "Generate phase-2 candidates from Delta-2 hints.",
         (".venv/bin/python", "decompose.py", "phase2"),
         (p("puzzle", None, "int", default=135), p("r2", "--r2", "int", required=True),
          p("c2", "--c2", "int", default=0), p("limit", "--limit", "int"),
          p("probe_steps", "--probe-steps", "int", default=0))),
    Tool("decompose-branch", "Decompose", "Expand decomposition branch",
         "Expand one decomposition branch toward D1.",
         (".venv/bin/python", "decompose.py", "branch"),
         (p("r2", "--r2", "int", required=True), p("c2", "--c2", "int", required=True),
          p("c1", "--c1", "int", required=True), p("delta2", "--delta2", "int"),
          p("hint_index", "--hint-index", "int", default=0), p("puzzle", "--puzzle", "int", default=135))),

    Tool("milksad-derive", "Weak-entropy / Milk Sad", "Derive Milk Sad addresses",
         "Derive addresses from a bounded weak-entropy seed range. Full-space is intentionally not exposed.",
         (".venv/bin/python", "derive_milksad_addresses.py"),
         (p("start", "--start", "str", default="0"), p("end", "--end", "str"),
          p("stride", "--stride", "int", default=1), p("anchors", "--anchors", "bool", default=False),
          p("shards", "--shards", "int", default=1), p("shard_id", "--shard-id", "int", default=0),
          p("receive_count", "--receive-count", "int", default=1),
          p("types", "--types", default="milksad,raw,cluster,php"),
          p("output", "-o", default="output/milksad_derived.csv"))),
    Tool("pwsk-demo", "PWSK", "Run PWSK demo",
         "Explore the probabilistic weak secret key model and empirical prior.",
         (".venv/bin/python", "demo_pwsk.py"),
         (p("bits", "--bits", "int", default=18), p("trials", "--trials", "int", default=6),
          p("strata", "--strata", "int", default=8), p("seed", "--seed", "int", default=0),
          p("solve_bits", "--solve-bits", "int"), p("empirical", "--empirical", "bool", default=False),
          p("show_prior", "--show-prior", "bool", default=False), p("max_bits", "--max-bits", "int", default=70))),

    Tool("shor-quantum", "Shor sim", "Quantum resource estimate",
         "Print Shor resource estimates for a bit length.",
         (".venv/bin/python", "-m", "shor_sim.cli", "quantum"),
         (p("bits", None, "int", default=16),)),
    Tool("shor-bench", "Shor sim", "Benchmark order finding",
         "Benchmark order-finding methods on a random semiprime.",
         (".venv/bin/python", "-m", "shor_sim.cli", "bench"),
         (p("bits", "--bits", "int", default=24), p("samples", "--samples", "int", default=5),
          p("seed", "--seed", "int"))),
    Tool("shor-factor", "Shor sim", "Factor integer",
         "Factor an integer with the selected simulator path.",
         (".venv/bin/python", "-m", "shor_sim.cli", "factor"),
         (p("n", None, "int", required=True), p("seed", "--seed", "int"),
          p("method", "--method", choices=("fast", "shor"), default="fast"))),
    Tool("shor-circuit", "Shor sim", "Circuit estimate",
         "Estimate a quantum Shor circuit for a Bitcoin puzzle.",
         (".venv/bin/python", "-m", "shor_sim.cli", "circuit"),
         (p("puzzle", "--puzzle", "int"), p("all", "--all", "bool", default=False),
          p("json", "--json", "bool", default=False))),
    Tool("shor-manifest", "Shor sim", "Circuit manifest",
         "Generate a 256-bit Shor factoring circuit manifest.",
         (".venv/bin/python", "-m", "shor_sim.cli", "manifest"),
         (p("puzzle", "--puzzle", "int"), p("all", "--all", "bool", default=False),
          p("out_dir", "--out-dir"), p("json", "--json", "bool", default=False))),
    Tool("shor-run", "Shor sim", "Run self-improving Shor loop",
         "Run the simulator's self-improving resource loop.",
         (".venv/bin/python", "-m", "shor_sim.cli", "run"),
         (p("initial_bits", "--initial-bits", "int", default=10),
          p("max_bits", "--max-bits", "int", default=28),
          p("max_gens", "--max-gens", "int", default=20),
          p("p_target", "--p-target", "str", default="0.92"),
          p("seed", "--seed", "int"), p("json", "--json", "bool", default=False))),
]


def catalog_json() -> list[dict[str, Any]]:
    """Return JSON-compatible catalog records."""
    return [
        {**asdict(tool), "argv": list(tool.argv),
         "params": [{**asdict(param),
                     "choices": list(param.choices) if param.choices is not None else None}
                    for param in tool.params]}
        for tool in CATALOG
    ]


BY_ID = {tool.id: tool for tool in CATALOG}
