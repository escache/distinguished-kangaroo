"""Standard node lifecycle events — every transition is recorded."""

from __future__ import annotations

NODE_EVENT_KINDS: tuple[str, ...] = (
    "node_started",
    "node_validated",
    "node_executing",
    "node_checkpoint",
    "node_verified",
    "node_completed",
    "node_failed",
    "node_recovered",
    "node_rolled_back",
    "node_skipped",
    "node_timed_out",
    "node_consensus_reached",
    "relay_stage",
    "policy_checked",
    "edge_satisfied",
)

# Human-readable labels for dashboards and audit export.
EVENT_LABELS: dict[str, str] = {
    "node_started": "Started",
    "node_validated": "Validated",
    "node_executing": "Executing",
    "node_checkpoint": "Checkpoint",
    "node_verified": "Verified",
    "node_completed": "Completed",
    "node_failed": "Failed",
    "node_recovered": "Recovered",
    "node_rolled_back": "RolledBack",
    "node_skipped": "Skipped",
    "node_timed_out": "TimedOut",
    "node_consensus_reached": "ConsensusReached",
    "relay_stage": "RelayStage",
    "policy_checked": "PolicyChecked",
    "edge_satisfied": "EdgeSatisfied",
}
