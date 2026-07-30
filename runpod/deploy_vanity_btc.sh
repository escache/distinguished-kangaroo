#!/usr/bin/env bash
# Deploy vanity-btc across RunPod GPU pods.
#
#   export RUNPOD_API_KEY=rpa_...
#   export VANITY_PREFIX=1Love
#   bash runpod/deploy_vanity_btc.sh --add 1          # create 1 pod and run
#   bash runpod/deploy_vanity_btc.sh --status         # check pods + throughput
#   bash runpod/deploy_vanity_btc.sh --destroy        # terminate all vanity-btc pods
#
set -euo pipefail

REPO="${REPO:-$(cd "$(dirname "$0")/.." && pwd)}"
REST="https://rest.runpod.io/v1"
GRAPHQL="https://api.runpod.io/graphql"
SSH_KEY="${SSH_KEY:-/tmp/runpod_vanity_key}"
POD_PREFIX="${POD_PREFIX:-vanity-btc}"
VANITY_PREFIX="${VANITY_PREFIX:-1Test}"
VANITY_BLOCKS="${VANITY_BLOCKS:-2048}"
VANITY_ITERS="${VANITY_ITERS:-1024}"
REPO_URL="${REPO_URL:-https://github.com/escache/distinguished-kangaroo.git}"
REPO_BRANCH="${REPO_BRANCH:-cursor/cuda-vanity-multi-gpu-5058}"
IMAGE="${RUNPOD_IMAGE:-runpod/pytorch:1.0.2-cu1281-torch280-ubuntu2404}"
GPU_PREFERENCE=(
  "NVIDIA GeForce RTX 4090"
  "NVIDIA GeForce RTX 5090"
  "NVIDIA RTX 6000 Ada Generation"
  "NVIDIA L40S"
  "NVIDIA A40"
)

log() { echo "[$(date +%H:%M:%S)] $*"; }
need() { command -v "$1" &>/dev/null || { echo "Install $1" >&2; exit 1; }; }
auth() { [[ -n "${RUNPOD_API_KEY:-}" ]] || { echo "Set RUNPOD_API_KEY (https://www.runpod.io/console/user/settings)" >&2; exit 1; }; }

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
    ssh-keygen -t ed25519 -f "$SSH_KEY" -N '' -C 'vanity-btc-orchestrator' -q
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
  local gpu=$1 name=$2
  local pub start_cmd
  pub=$(tr -d '\n' < "$SSH_KEY.pub")
  start_cmd='mkdir -p ~/.ssh && echo "$PUBLIC_KEY" >> ~/.ssh/authorized_keys && chmod 700 ~/.ssh && chmod 600 ~/.ssh/authorized_keys && apt-get update -qq && DEBIAN_FRONTEND=noninteractive apt-get install -y -qq openssh-server git build-essential && mkdir -p /run/sshd && /usr/sbin/sshd -D'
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

list_vanity_pods() {
  rest GET /pods | jq -r --arg p "$POD_PREFIX" '.[] | select(.name|startswith($p)) | [.id,.name,.publicIp,(.portMappings["22"]//"")] | @tsv'
}

build_tarball() {
  log "Building repo tarball from $REPO ..."
  tar -czf /tmp/dk_vanity.tar.gz \
    -C "$REPO" \
    --exclude=.git --exclude=data --exclude=node_modules \
    --exclude='*.tgz' --exclude=vendor \
    cuda/vanity cuda/secp256k1_gpu.cuh runpod/vanity_bootstrap.sh
}

deploy_to_pod() {
  local id=$1 name=$2 ip=$3 port=$4 pod_idx=$5 pod_total=$6
  log "Deploy $name ($id) pod $pod_idx/$pod_total → $ip:$port prefix=$VANITY_PREFIX"
  ssh -o StrictHostKeyChecking=no -o ConnectTimeout=30 -i "$SSH_KEY" -p "$port" "root@$ip" \
    "mkdir -p /workspace/vanity /workspace/dk"
  scp -o StrictHostKeyChecking=no -i "$SSH_KEY" -P "$port" \
    /tmp/dk_vanity.tar.gz "root@$ip:/workspace/vanity/dk.tar.gz"
  scp -o StrictHostKeyChecking=no -i "$SSH_KEY" -P "$port" \
    "$REPO/runpod/vanity_bootstrap.sh" "root@$ip:/workspace/vanity/bootstrap.sh"
  ssh -o StrictHostKeyChecking=no -i "$SSH_KEY" -p "$port" "root@$ip" bash -s <<REMOTE
set -euo pipefail
tar -xzf /workspace/vanity/dk.tar.gz -C /workspace/dk 2>/dev/null || {
  mkdir -p /workspace/dk
  tar -xzf /workspace/vanity/dk.tar.gz -C /workspace/dk
}
chmod +x /workspace/vanity/bootstrap.sh
export VANITY_PREFIX="$VANITY_PREFIX"
export VANITY_BLOCKS="$VANITY_BLOCKS"
export VANITY_ITERS="$VANITY_ITERS"
export POD_ID="$pod_idx"
export POD_COUNT="$pod_total"
export REPO=/workspace/dk
nohup /workspace/vanity/bootstrap.sh > /workspace/vanity/nohup.out 2>&1 &
echo "vanity-btc launched pid=\$!"
REMOTE
  log "  launched on $name — logs: ssh -p $port root@$ip tail -f /workspace/vanity/run.log"
}

scale_pods() {
  local target=$1
  local gpu
  gpu=$(pick_gpu)
  log "Scaling to $target ${POD_PREFIX} pods (GPU: $gpu)"
  local existing
  existing=$(rest GET /pods | jq -r --arg p "$POD_PREFIX" '[.[]|select(.name|startswith($p))]|length')
  local i name id
  for ((i=existing; i<target; i++)); do
    name="${POD_PREFIX}-$((i+1))"
    log "Creating $name..."
    id=$(create_pod "$gpu" "$name")
    log "Created $id — waiting for SSH..."
    read -r _ _ < <(wait_ssh "$id") || log "WARN: SSH not ready for $id yet"
  done
}

main_deploy() {
  need jq; need ssh; need tar
  auth
  ensure_ssh_key
  build_tarball

  local -a rows=()
  while IFS=$'\t' read -r id name ip port; do
    rows+=("$id|$name|$ip|$port")
  done < <(rest GET /pods | jq -r --arg p "$POD_PREFIX" \
    '.[] | select(.desiredStatus=="RUNNING" and (.name|startswith($p))) | [.id,.name,.publicIp,(.portMappings["22"]//"")] | @tsv')

  local n=${#rows[@]}
  [[ "$n" -gt 0 ]] || { echo "No RUNNING ${POD_PREFIX} pods. Use: $0 --add 1" >&2; exit 1; }
  log "Deploying to $n pod(s), prefix=$VANITY_PREFIX"

  local idx=0 row id name ip port
  for row in "${rows[@]}"; do
    IFS='|' read -r id name ip port <<<"$row"
    read -r ip port < <(wait_ssh "$id") || { log "SKIP $name — SSH unavailable"; continue; }
    deploy_to_pod "$id" "$name" "$ip" "$port" "$idx" "$n" &
    idx=$((idx + 1))
  done
  wait
  log "Done. Monitor: bash $0 --status"
}

status() {
  auth
  ensure_ssh_key
  rest GET /pods | jq -r --arg p "$POD_PREFIX" \
    '.[] | select(.name|startswith($p)) | [.name,.id,.desiredStatus,.publicIp,(.portMappings["22"]//""),.costPerHr] | @tsv' \
    | while IFS=$'\t' read -r name id st ip port cost; do
    echo "=== $name ($id) $st \$${cost}/hr $ip:$port ==="
    if [[ "$st" != "RUNNING" || -z "$ip" || -z "$port" ]]; then
      echo "(not ready)"
      continue
    fi
    ssh -o StrictHostKeyChecking=no -o ConnectTimeout=8 -i "$SSH_KEY" -p "$port" "root@$ip" \
      'echo "--- nvidia-smi ---"; nvidia-smi --query-gpu=name,utilization.gpu,memory.used --format=csv,noheader 2>/dev/null; echo "--- process ---"; ps aux | grep vanity-btc | grep -v grep | head -2; echo "--- log tail ---"; tail -5 /workspace/vanity/run.log 2>/dev/null || tail -5 /workspace/vanity/nohup.out 2>/dev/null || echo "(no log yet)"' \
      2>/dev/null || echo "(ssh unreachable)"
  done
}

destroy_all() {
  auth
  local ids
  ids=$(rest GET /pods | jq -r --arg p "$POD_PREFIX" '.[] | select(.name|startswith($p)) | .id')
  if [[ -z "$ids" ]]; then
    log "No ${POD_PREFIX} pods to destroy"
    return
  fi
  while read -r id; do
    [[ -z "$id" ]] && continue
    log "Terminating $id..."
    rest DELETE "/pods/$id" >/dev/null || true
  done <<<"$ids"
  log "All ${POD_PREFIX} pods terminated"
}

case "${1:-}" in
  --status)  status ;;
  --destroy) destroy_all ;;
  --add)
    ADD="${2:?count}"
    auth; ensure_ssh_key
    existing=$(rest GET /pods | jq -r --arg p "$POD_PREFIX" '[.[]|select(.name|startswith($p))]|length')
    scale_pods "$((existing + ADD))"
    main_deploy
    ;;
  --help|-h)
    sed -n '2,12p' "$0"
    ;;
  "")
    main_deploy
    ;;
  *)
    echo "Usage: $0 [--add N | --status | --destroy]" >&2
    exit 1
    ;;
esac
