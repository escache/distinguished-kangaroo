#!/usr/bin/env bash
# Rent a RunPod GPU, benchmark the solvers on it, optionally hunt, then destroy it.
#
#   export RUNPOD_API_KEY=...
#   bash runpod/deploy_gpu_bench.sh --list-only        # GPU types + $/hr, no spend
#   bash runpod/deploy_gpu_bench.sh                    # 5090 (or 4090) -> benchmark -> destroy
#   HUNT=1 KEEP=1 bash runpod/deploy_gpu_bench.sh      # also run the anchor hunt, keep the pod
#   bash runpod/deploy_gpu_bench.sh --destroy POD_ID
#
# Why RunPod and not Vultr: RCKangaroo's turbo kernels exist only for compute cap
# 8.9 (4090) and 12.0 (5090), and Vultr sells neither card. See vultr/GPU_PLAYBOOK.md.
set -euo pipefail

REPO="${REPO:-$(cd "$(dirname "$0")/.." && pwd)}"
REST="https://rest.runpod.io/v1"
GRAPHQL="https://api.runpod.io/graphql"

# Ordered by preference: turbo kernel first, then raw throughput.
GPU_PREFERENCE=(
  "NVIDIA GeForce RTX 5090"
  "NVIDIA GeForce RTX 4090"
  "NVIDIA RTX 4000 Ada Generation"
  "NVIDIA L40S"
)
IMAGE="${RUNPOD_IMAGE:-nvidia/cuda:12.6.3-devel-ubuntu22.04}"
POD_NAME="${RUNPOD_POD_NAME:-p135-bench}"
GPU_COUNT="${GPU_COUNT:-1}"
SSH_KEY="${SSH_KEY:-$HOME/.ssh/id_ed25519}"
BENCH_SECS="${BENCH_SECS:-120}"
SOLVERS="${SOLVERS:-rckangaroo}"
REPO_URL="${REPO_URL:-https://github.com/escache/distinguished-kangaroo.git}"
REPO_BRANCH="${REPO_BRANCH:-main}"
HUNT="${HUNT:-0}"
KEEP="${KEEP:-0}"

# stderr: wait_for_ssh's return value is read from stdout, so progress must not land there.
log() { echo "[$(date +%H:%M:%S)] $*" >&2; }
need() { command -v "$1" &>/dev/null || { echo "Install $1" >&2; exit 1; }; }
auth() { [[ -n "${RUNPOD_API_KEY:-}" ]] || { echo "Set RUNPOD_API_KEY (https://console.runpod.io/user/settings)" >&2; exit 1; }; }

# --fail-with-body, not -f: RunPod puts the actionable reason ("account balance
# is too low", quota, capacity) in the body of a 4xx/5xx.
rest() {
  local method=$1 path=$2
  shift 2
  curl --fail-with-body -sS -X "$method" "$REST$path" \
    -H "Authorization: Bearer $RUNPOD_API_KEY" \
    -H "Content-Type: application/json" "$@"
}

# GPU inventory/pricing is GraphQL-only; the REST v1 API has no /gputypes.
gpu_types() {
  curl -fsS "$GRAPHQL" -H "Authorization: Bearer $RUNPOD_API_KEY" \
    -H "Content-Type: application/json" \
    --data '{"query":"query{gpuTypes{id displayName memoryInGb secureCloud communityCloud lowestPrice(input:{gpuCount:1}){minimumBidPrice uninterruptablePrice}}}"}'
}

list_gpu_types() {
  gpu_types | jq -r '
    .data.gpuTypes[]
    | select(.lowestPrice.uninterruptablePrice != null)
    | "\(.id)\t$\(.lowestPrice.uninterruptablePrice)/hr on-demand\t$\(.lowestPrice.minimumBidPrice // "n/a")/hr spot\t\(.memoryInGb)GB"'
}

pick_gpu() {
  if [[ -n "${GPU_TYPE_ID:-}" ]]; then echo "$GPU_TYPE_ID"; return; fi
  local available
  available=$(gpu_types | jq -r '.data.gpuTypes[] | select(.lowestPrice.uninterruptablePrice != null) | .id')
  local want
  for want in "${GPU_PREFERENCE[@]}"; do
    if grep -Fxq "$want" <<<"$available"; then echo "$want"; return; fi
  done
  echo "None of the preferred GPUs are available; set GPU_TYPE_ID from --list-only" >&2
  exit 1
}

destroy_pod() {
  local id=$1
  log "Deleting pod $id ..."
  rest DELETE "/pods/$id" >/dev/null
  log "Deleted."
}

# The pod is billed per second, so never leave one running on an error path.
cleanup() {
  local code=$?
  if [[ -n "${POD_ID:-}" && "$KEEP" != "1" ]]; then
    destroy_pod "$POD_ID" || echo "MANUAL CLEANUP NEEDED: pod $POD_ID" >&2
  elif [[ -n "${POD_ID:-}" ]]; then
    log "KEEP=1 — pod $POD_ID left running, destroy with: bash $0 --destroy $POD_ID"
  fi
  exit $code
}

create_pod() {
  local gpu=$1 pub
  pub=$(tr -d '\n' < "$SSH_KEY.pub")
  # nvidia/cuda has no sshd; RunPod's convention is to install it in the start
  # command and take the key from $PUBLIC_KEY.
  local start_cmd='mkdir -p ~/.ssh && echo "$PUBLIC_KEY" >> ~/.ssh/authorized_keys && chmod 700 ~/.ssh && chmod 600 ~/.ssh/authorized_keys && apt-get update -qq && apt-get install -y -qq openssh-server git cmake build-essential python3-pip jq && mkdir -p /run/sshd && /usr/sbin/sshd -D'
  jq -n \
    --arg name "$POD_NAME" --arg image "$IMAGE" --arg gpu "$gpu" \
    --arg pub "$pub" --arg cmd "$start_cmd" --argjson gpus "$GPU_COUNT" \
    '{
      name: $name,
      imageName: $image,
      gpuTypeIds: [$gpu],
      gpuCount: $gpus,
      cloudType: "SECURE",
      computeType: "GPU",
      containerDiskInGb: 60,
      volumeInGb: 0,
      ports: ["22/tcp"],
      supportPublicIp: true,
      env: { PUBLIC_KEY: $pub },
      dockerStartCmd: ["bash", "-lc", $cmd]
    }' | rest POST /pods --data @-
}

wait_for_ssh() {
  local id=$1 i detail ip port
  for i in $(seq 1 60); do
    sleep 10
    detail=$(rest GET "/pods/$id")
    ip=$(jq -r '.publicIp // empty' <<<"$detail")
    port=$(jq -r '.portMappings["22"] // empty' <<<"$detail")
    log "  [$i] status=$(jq -r '.desiredStatus' <<<"$detail") ip=${ip:-pending} port=${port:-pending}"
    if [[ -n "$ip" && -n "$port" ]] && ssh -o StrictHostKeyChecking=no -o ConnectTimeout=8 \
         -i "$SSH_KEY" -p "$port" "root@$ip" true 2>/dev/null; then
      echo "$ip $port"
      return 0
    fi
  done
  echo "Pod never became reachable over SSH" >&2
  return 1
}

remote() {
  ssh -o StrictHostKeyChecking=no -o ConnectTimeout=15 -i "$SSH_KEY" -p "$PORT" "root@$IP" "$@"
}

main() {
  need jq; need ssh; auth
  [[ -f "$SSH_KEY.pub" ]] || { echo "No SSH key at $SSH_KEY.pub (ssh-keygen -t ed25519)" >&2; exit 1; }

  local gpu
  gpu=$(pick_gpu)
  local price
  price=$(gpu_types | jq -r --arg g "$gpu" '.data.gpuTypes[] | select(.id==$g) | .lowestPrice.uninterruptablePrice')
  log "Renting $GPU_COUNT x $gpu at \$$price/hr each"

  trap cleanup EXIT INT TERM
  local created
  created=$(create_pod "$gpu") || { echo "Pod creation failed (see error above)" >&2; exit 1; }
  POD_ID=$(jq -r '.id // empty' <<<"$created")
  [[ -n "$POD_ID" ]] || { echo "Pod creation returned no id: $created" >&2; exit 1; }
  log "Pod $POD_ID created; waiting for SSH..."
  read -r IP PORT < <(wait_for_ssh "$POD_ID")
  log "SSH up at $IP:$PORT"

  remote "set -eux
    nvidia-smi
    git clone --depth 1 -b '$REPO_BRANCH' '$REPO_URL' /root/dk
    pip3 install -q coincurve
    cd /root/dk && BENCH_SECS=$BENCH_SECS SOLVERS='$SOLVERS' bash vultr/benchmark_gpu.sh"

  mkdir -p "$REPO/output"
  scp -o StrictHostKeyChecking=no -i "$SSH_KEY" -P "$PORT" \
    "root@$IP:/root/dk/output/gpu_benchmark.json" "$REPO/output/gpu_benchmark.json"
  log "Benchmark saved to output/gpu_benchmark.json"

  if [[ "$HUNT" == "1" ]]; then
    log "Running anchor hunt..."
    remote "cd /root/dk && bash vultr/run_anchor_hunt.sh" || log "anchor miss"
    scp -o StrictHostKeyChecking=no -i "$SSH_KEY" -P "$PORT" \
      "root@$IP:/root/dk/output/SOLVED.txt" "$REPO/output/SOLVED.txt" 2>/dev/null || true
  fi
}

case "${1:-}" in
  --list-only) need jq; auth; list_gpu_types ;;
  --destroy) need jq; auth; destroy_pod "${2:?pod id required}" ;;
  "") main ;;
  *) echo "Unknown argument: $1" >&2; exit 1 ;;
esac
