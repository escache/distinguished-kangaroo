#!/usr/bin/env bash
# Deploy Profanity offset-grind across RunPod GPUs for a target vanity address.
#
#   export RUNPOD_API_KEY=rpa_...
#   bash runpod/deploy_profanity_offset.sh
#   bash runpod/deploy_profanity_offset.sh --add 4
#   bash runpod/deploy_profanity_offset.sh --status
#
# Environment:
#   TARGET_ADDR      default 1Prestige1zSYorBdz94KA2UbJW3hYLTn4
#   OFFSET_WINDOW    default 65535 (Profanity grind offsets 0..65535)
#   POD_PREFIX       default prestige-profanity
#   GPU_ARCH         optional nvcc arch override (auto-detected on pod)
#
set -euo pipefail

REPO="${REPO:-$(cd "$(dirname "$0")/.." && pwd)}"
REST="https://rest.runpod.io/v1"
GRAPHQL="https://api.runpod.io/graphql"
SSH_KEY="${SSH_KEY:-/tmp/runpod_profanity_key}"
POD_PREFIX="${POD_PREFIX:-prestige-profanity}"
TARGET_ADDR="${TARGET_ADDR:-1Prestige1zSYorBdz94KA2UbJW3hYLTn4}"
OFFSET_WINDOW="${OFFSET_WINDOW:-65535}"
IMAGE="${RUNPOD_IMAGE:-runpod/pytorch:1.0.2-cu1281-torch280-ubuntu2404}"
GPU_PREFERENCE=(
  "NVIDIA GeForce RTX 5090"
  "NVIDIA GeForce RTX 4090"
  "NVIDIA RTX 6000 Ada Generation"
  "NVIDIA L40S"
)

log() { echo "[$(date +%H:%M:%S)] $*" >&2; }
need() { command -v "$1" &>/dev/null || { echo "Install $1" >&2; exit 1; }; }
auth() { [[ -n "${RUNPOD_API_KEY:-}" ]] || { echo "Set RUNPOD_API_KEY" >&2; exit 1; }; }

rest() {
  local method=$1 path=$2
  shift 2
  curl -fsS -X "$method" "$REST$path" \
    -H "Authorization: Bearer $RUNPOD_API_KEY" \
    -H "Content-Type: application/json" "$@"
}

gpu_types() {
  curl -fsS "$GRAPHQL" -H "Authorization: Bearer $RUNPOD_API_KEY" \
    -H "Content-Type: application/json" \
    --data '{"query":"query{gpuTypes{id lowestPrice(input:{gpuCount:1}){uninterruptablePrice}}}"}'
}

pick_gpu() {
  if [[ -n "${GPU_TYPE_ID:-}" ]]; then echo "$GPU_TYPE_ID"; return; fi
  local available want
  available=$(gpu_types | jq -r '.data.gpuTypes[] | select(.lowestPrice.uninterruptablePrice != null) | .id')
  for want in "${GPU_PREFERENCE[@]}"; do
    if grep -Fxq "$want" <<<"$available"; then echo "$want"; return; fi
  done
  echo "$available" | head -1
}

ensure_ssh_key() {
  if [[ ! -f "$SSH_KEY" ]]; then
    ssh-keygen -t ed25519 -f "$SSH_KEY" -N '' -C 'profanity-offset-orchestrator' -q
  fi
}

wait_ssh() {
  local id=$1 ip port i detail
  for i in $(seq 1 90); do
    sleep 10
    detail=$(rest GET "/pods/$id")
    ip=$(jq -r '.publicIp // empty' <<<"$detail")
    port=$(jq -r '.portMappings["22"] // empty' <<<"$detail")
    if [[ -n "$ip" && -n "$port" ]] && \
       ssh -o StrictHostKeyChecking=no -o ConnectTimeout=8 -o BatchMode=yes \
         -i "$SSH_KEY" -p "$port" "root@$ip" true 2>/dev/null; then
      echo "$ip $port"
      return 0
    fi
    log "  [$id] waiting SSH ($i) ip=${ip:-?} port=${port:-?}"
  done
  return 1
}

create_pod() {
  local gpu=$1 name=$2 pub
  pub=$(tr -d '\n' < "$SSH_KEY.pub")
  local start_cmd='mkdir -p ~/.ssh && echo "$PUBLIC_KEY" >> ~/.ssh/authorized_keys && chmod 700 ~/.ssh && chmod 600 ~/.ssh/authorized_keys && apt-get update -qq && DEBIAN_FRONTEND=noninteractive apt-get install -y -qq openssh-server git cmake build-essential python3 curl jq rsync && mkdir -p /run/sshd && /usr/sbin/sshd -D'
  jq -n \
    --arg name "$name" --arg image "$IMAGE" --arg gpu "$gpu" \
    --arg pub "$pub" --arg cmd "$start_cmd" \
    '{
      name: $name,
      imageName: $image,
      gpuTypeIds: [$gpu],
      gpuCount: 1,
      cloudType: "SECURE",
      computeType: "GPU",
      containerDiskInGb: 80,
      volumeInGb: 20,
      volumeMountPath: "/workspace",
      ports: ["22/tcp"],
      supportPublicIp: true,
      env: { PUBLIC_KEY: $pub },
      dockerStartCmd: ["bash", "-lc", $cmd]
    }' | rest POST /pods --data @- | jq -r '.id'
}

build_tarball() {
  log "Building repo tarball..."
  tar -czf /tmp/dk_profanity.tar.gz \
    -C "$REPO" \
    --exclude=.git --exclude=data --exclude=node_modules \
    --exclude='*.tgz' --exclude=vendor \
    rust/profanity_scan build_loyce_index.py scripts/build_target_index.py
}

deploy_worker() {
  local id=$1 name=$2 ip=$3 port=$4 start=$5 count=$6 wid=$7 order=$8
  log "Deploy $name ($id) worker=$wid seeds $start +$count order=$order → $ip:$port"
  ssh -o StrictHostKeyChecking=no -o ConnectTimeout=30 -i "$SSH_KEY" -p "$port" "root@$ip" \
    "mkdir -p /workspace/profanity /workspace/dk"
  scp -o StrictHostKeyChecking=no -i "$SSH_KEY" -P "$port" \
    /tmp/dk_profanity.tar.gz "root@$ip:/workspace/profanity/dk.tar.gz"
  ssh -o StrictHostKeyChecking=no -i "$SSH_KEY" -p "$port" "root@$ip" \
    "tar --no-same-owner -xzf /workspace/profanity/dk.tar.gz -C /workspace/dk"
  scp -o StrictHostKeyChecking=no -i "$SSH_KEY" -P "$port" \
    "$REPO/runpod/profanity_worker_bootstrap.sh" "root@$ip:/workspace/profanity/bootstrap.sh"
  ssh -o StrictHostKeyChecking=no -o ConnectTimeout=30 -i "$SSH_KEY" -p "$port" "root@$ip" \
    "chmod +x /workspace/profanity/bootstrap.sh && TARGET_ADDR='$TARGET_ADDR' OFFSET_WINDOW='$OFFSET_WINDOW' nohup /workspace/profanity/bootstrap.sh $start $count $wid $order $OFFSET_WINDOW >> /workspace/profanity/nohup-${wid}-${order}.out 2>&1 &"
  log "  launched worker $wid ($order) on $name"
}

scale_pods() {
  local target=$1 gpu
  gpu=$(pick_gpu)
  log "Scaling to $target ${POD_PREFIX} pods (GPU: $gpu)"
  local existing
  existing=$(rest GET /pods | jq -r --arg p "$POD_PREFIX" '[.[]|select(.name|startswith($p))]|length')
  local i name id
  for ((i=existing; i<target; i++)); do
    name="${POD_PREFIX}-$((i+1))"
    log "Creating $name..."
    id=$(create_pod "$gpu" "$name")
    log "Created $id"
  done
}

collect_pods() {
  local -n _out=$1
  _out=()
  while IFS=$'\t' read -r id name ip port; do
    _out+=("$id|$name|$ip|$port")
  done < <(rest GET /pods | jq -r --arg p "$POD_PREFIX" '.[] | select(.desiredStatus=="RUNNING" and (.name|startswith($p))) | [.id,.name,.publicIp,(.portMappings["22"]//"")] | @tsv')
  log "Found ${#_out[@]} RUNNING ${POD_PREFIX} pods"
}

main_deploy() {
  need jq; need ssh
  auth
  ensure_ssh_key
  build_tarball

  local -a rows=()
  collect_pods rows
  local n_workers=${#rows[@]}
  [[ "$n_workers" -gt 0 ]] || { echo "No pods available — run with --add N first" >&2; exit 1; }

  local total=$((1 << 32))
  local seeds_per=$(( (total + n_workers - 1) / n_workers ))
  log "Target $TARGET_ADDR offset_window=$OFFSET_WINDOW across $n_workers workers (~$seeds_per seeds each, both word orders per pod)"

  local idx=0 wid=0 row id name ip port start count
  for row in "${rows[@]}"; do
    IFS='|' read -r id name ip port <<<"$row"
    read -r ip port < <(wait_ssh "$id") || { log "SKIP $name — SSH unavailable"; continue; }
    start=$idx
    count=$seeds_per
    if (( start + count > total )); then count=$((total - start)); fi
    deploy_worker "$id" "$name" "$ip" "$port" "$start" "$count" "$wid" "both" &
    wid=$(( wid + 1 ))
    idx=$(( idx + count ))
    [[ $idx -ge $total ]] && break
  done
  wait
  log "All workers launched. Monitor: bash $0 --status"
}

status() {
  auth
  ensure_ssh_key
  rest GET /pods | jq -r --arg p "$POD_PREFIX" '.[] | select(.desiredStatus=="RUNNING" and (.name|startswith($p))) | [.name,.id,.publicIp,(.portMappings["22"]//""),.costPerHr] | @tsv' | while IFS=$'\t' read -r name id ip port cost; do
    echo "=== $name ($id) \$${cost}/hr $ip:$port ==="
    ssh -o StrictHostKeyChecking=no -o ConnectTimeout=8 -i "$SSH_KEY" -p "$port" "root@$ip" \
      'echo "--- progress ---"; tail -20 /workspace/profanity/worker-*.log 2>/dev/null | tail -20; echo "--- closest ---"; tail -3 /workspace/profanity/closest-*.jsonl 2>/dev/null | tail -3 || echo "(none yet)"; echo "--- hits ---"; wc -l /workspace/profanity/hits-*.jsonl 2>/dev/null || true; ps aux | grep profanity_cuda | grep -v grep | head -2; nvidia-smi --query-gpu=utilization.gpu,memory.used --format=csv,noheader 2>/dev/null || echo "(no gpu)"' \
      2>/dev/null || echo "(ssh unreachable)"
  done
}

case "${1:-}" in
  --status) status ;;
  --add)
    ADD="${2:?count}"
    auth; ensure_ssh_key
    existing=$(rest GET /pods | jq -r --arg p "$POD_PREFIX" '[.[]|select(.name|startswith($p))]|length')
    scale_pods "$((existing + ADD))"
    main_deploy
    ;;
  --scale)
    SCALE="${2:?count}"
    auth; ensure_ssh_key
    scale_pods "$SCALE"
    main_deploy
    ;;
  "") main_deploy ;;
  *) echo "Usage: $0 [--status | --add N | --scale N]" >&2; exit 1 ;;
esac
