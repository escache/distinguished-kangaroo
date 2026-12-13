#!/usr/bin/env python3
"""Print the paper's 256-bit resource estimate without project dependencies."""

from shor_sim.quantum import estimate_quantum_resources

e = estimate_quantum_resources(256)
sc = e.platforms["superconducting"]
print(f"logical_qubits={e.logical_qubits}")
print(f"total_gates={e.total_gates}")
print(f"depth={e.circuit_depth_toffoli}")
print(f"code_distance={e.code_distance}")
print(f"physical_qubits_data_only={e.physical_qubits}")
print(f"cycle_limited_seconds={sc.time_depth_s:.7f}")
print(f"single_factory_seconds={sc.time_sequential_s:.4f}")
