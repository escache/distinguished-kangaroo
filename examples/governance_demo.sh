#!/usr/bin/env bash
# Governance demo — deploy, intentional failure, ledger verify, evidence export
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"
export AGENTFLOW_STORE="${AGENTFLOW_STORE:-/tmp/agentflow-governance-demo.db}"
rm -f "$AGENTFLOW_STORE"

echo "== 1. Governed deploy (pass) =="
python3 -m agentflow harness examples/deploy.af --no-persist
python3 -m agentflow harness examples/deploy.af

RUN_ID="$(sqlite3 "$AGENTFLOW_STORE" "SELECT id FROM runs ORDER BY started_at DESC LIMIT 1;")"
echo "  run_id=$RUN_ID"

echo "== 2. Typecheck =="
python3 -m agentflow typecheck examples/deploy.af

echo "== 3. Intentional gate failure =="
python3 -m agentflow harness examples/deploy_fail.af --no-persist || true

echo "== 4. Verify hash chain =="
python3 -m agentflow runs --id "$RUN_ID" --verify

echo "== 5. Anchor chain head =="
ANCHOR="/tmp/agentflow-anchor-${RUN_ID}.json"
python3 -m agentflow anchor "$RUN_ID" "$ANCHOR"
test -f "$ANCHOR"

echo "== 6. Evidence bundle =="
EVIDENCE="/tmp/agentflow-evidence-${RUN_ID}.zip"
python3 -m agentflow runs --id "$RUN_ID" --export "$EVIDENCE" --bundle
test -f "$EVIDENCE"

echo "== 7. Emit + repair =="
python3 -m agentflow emit --goal "smoke test" --stage prepare --stage verify -o /tmp/emitted.af
python3 -m agentflow typecheck /tmp/emitted.af

echo ""
echo "Governance demo complete."
echo "  store:    $AGENTFLOW_STORE"
echo "  anchor:   $ANCHOR"
echo "  evidence: $EVIDENCE"
