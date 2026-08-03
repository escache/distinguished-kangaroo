#!/usr/bin/env python3
"""Generate root-level launcher scripts for moved research modules."""

from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RESEARCH = ROOT / "research"

LAUNCHER_TEMPLATE = '''\
#!/usr/bin/env python3
"""Launcher — implementation lives in `{rel_target}`."""
from __future__ import annotations

import runpy
import sys
from pathlib import Path

_TARGET = Path(__file__).resolve().parent / "{rel_target}"
sys.argv[0] = str(_TARGET)
runpy.run_path(str(_TARGET), run_name="__main__")
'''

MOVES: list[tuple[str, str]] = [
    # (root_name, path_under_research_or_benchmarks)
    ("analyze_ctheory_decompose.py", "research/ctheory/analyze_ctheory_decompose.py"),
    ("analyze_ctheory_puzzle135.py", "research/ctheory/analyze_ctheory_puzzle135.py"),
    ("analyze_ctheory_puzzle71.py", "research/ctheory/analyze_ctheory_puzzle71.py"),
    ("analyze_ctheory_sequence.py", "research/ctheory/analyze_ctheory_sequence.py"),
    ("analyze_puzzle135_sidebyside.py", "research/ctheory/analyze_puzzle135_sidebyside.py"),
    ("backtest_ctheory.py", "research/ctheory/backtest_ctheory.py"),
    ("backtest_hunt_pipeline.py", "research/ctheory/backtest_hunt_pipeline.py"),
    ("ctheory_phase_solver.py", "research/ctheory/ctheory_phase_solver.py"),
    ("diagnose_ctheory135.py", "research/ctheory/diagnose_ctheory135.py"),
    ("export_ctheory_gpu_d1.py", "research/ctheory/export_ctheory_gpu_d1.py"),
    ("export_ctheory_phase3.py", "research/ctheory/export_ctheory_phase3.py"),
    ("export_ctheory_wrapped.py", "research/ctheory/export_ctheory_wrapped.py"),
    ("hunt_ctheory_puzzle135.py", "research/ctheory/hunt_ctheory_puzzle135.py"),
    ("run_forward.py", "research/ctheory/run_forward.py"),
    ("solve_puzzle135.py", "research/ctheory/solve_puzzle135.py"),
    ("validate_ctheory_confidence.py", "research/ctheory/validate_ctheory_confidence.py"),
    ("hunt_block1.py", "research/puzzles/hunt_block1.py"),
    ("hunt_puzzle135.py", "research/puzzles/hunt_puzzle135.py"),
    ("hunt_puzzle71.py", "research/puzzles/hunt_puzzle71.py"),
    ("hunt_signer.py", "research/puzzles/hunt_signer.py"),
    ("synthesis_puzzle71_solver.py", "research/puzzles/synthesis_puzzle71_solver.py"),
    ("try_all_puzzle_keys.py", "research/puzzles/try_all_puzzle_keys.py"),
    ("continue_traces.py", "research/chain/continue_traces.py"),
    ("map_chain_relationships.py", "research/chain/map_chain_relationships.py"),
    ("puzzle_unlock_relationships.py", "research/chain/puzzle_unlock_relationships.py"),
    ("trace_sender.py", "research/chain/trace_sender.py"),
    ("uncover_relations.py", "research/chain/uncover_relations.py"),
    ("fanout_puzzle135.py", "research/chain/fanout_puzzle135.py"),
    ("harvest_early_coinbase_descendants.py", "research/harvest/harvest_early_coinbase_descendants.py"),
    ("harvest_early_coinbase_graph.py", "research/harvest/harvest_early_coinbase_graph.py"),
    ("harvest_early_coinbase_sigs.py", "research/harvest/harvest_early_coinbase_sigs.py"),
    ("scan_btcorg_address.py", "research/scans/scan_btcorg_address.py"),
    ("scan_early_50btc_spent.py", "research/scans/scan_early_50btc_spent.py"),
    ("scan_hub_address.py", "research/scans/scan_hub_address.py"),
    ("scan_puzzle160_messages.py", "research/scans/scan_puzzle160_messages.py"),
    ("scan_recoverable_bitcoin.py", "research/scans/scan_recoverable_bitcoin.py"),
    ("scan_segwit_aranyn_r.py", "research/scans/scan_segwit_aranyn_r.py"),
    ("scan_sender_extra_data.py", "research/scans/scan_sender_extra_data.py"),
    ("scan_testnet_aranyn.py", "research/scans/scan_testnet_aranyn.py"),
    ("analyze_ec_decompose.py", "research/analysis/analyze_ec_decompose.py"),
    ("analyze_spent_block_encoding.py", "research/analysis/analyze_spent_block_encoding.py"),
    ("check_range_applicability.py", "research/analysis/check_range_applicability.py"),
    ("ecdlp_reduction_research.py", "research/analysis/ecdlp_reduction_research.py"),
    ("schnorr_ecdsa_aranyn_compare.py", "research/analysis/schnorr_ecdsa_aranyn_compare.py"),
    ("search_160_block1_relation.py", "research/analysis/search_160_block1_relation.py"),
    ("scan_block1_keygen_seeds.py", "research/scans/scan_block1_keygen_seeds.py"),
    ("search_early_key_relations.py", "research/analysis/search_early_key_relations.py"),
    ("unified_keyspace_framework_algorithm.py", "research/frameworks/unified_keyspace_framework_algorithm.py"),
    ("benchmark_cpu_ec.py", "benchmarks/benchmark_cpu_ec.py"),
]


def main() -> None:
    for root_name, rel_target in MOVES:
        target = ROOT / rel_target
        if not target.is_file():
            raise SystemExit(f"missing target: {target}")
        launcher = ROOT / root_name
        launcher.write_text(LAUNCHER_TEMPLATE.format(rel_target=rel_target))
        launcher.chmod(0o755)
        print(f"wrote {launcher.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
