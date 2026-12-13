#!/usr/bin/env bash
# Deploy puzzle #135 C-Theory focus-tier D1 kangaroo across all RunPod GPUs.
#
#   export RUNPOD_API_KEY=rpa_...
#   bash runpod/deploy_p135_max_gpu.sh              # use existing pods
#   bash runpod/deploy_p135_max_gpu.sh --add 8        # create 8 new p135-hunt pods, then deploy
#   bash runpod/deploy_p135_max_gpu.sh --status       # poll worker logs
#
set -euo pipefail

REPO="${REPO:-$(cd "$(dirname "$0")/.." && pwd)}"
REST="https://rest.runpod.io/v1"
GRAPHQL="https://api.runpod.io/graphql"
SSH_KEY="${SSH_KEY:-/tmp/runpod_p135_key}"
POD_PREFIX="${POD_PREFIX:-p135-hunt}"
TIER="${TIER:-focus}"
SOLVER="${SOLVER:-rckangaroo}"
REPO_URL="${REPO_URL:-https://github.com/escache/distinguished-kangaroo.git}"
REPO_BRANCH="${REPO_BRANCH:-main}"
IMAGE="${RUNPOD_IMAGE:-runpod/pytorch:1.0.2-cu1281-torch280-ubuntu2404}"
GPU_PREFERENCE=(
  "NVIDIA GeForce RTX 4090"
  "NVIDIA GeForce RTX 5090"
  "NVIDIA RTX 6000 Ada Generation"
  "NVIDIA L40S"
)

log() { echo "[$(date +%H:%M:%S)] $*"; }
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
    ssh-keygen -t ed25519 -f "$SSH_KEY" -N '' -C 'p135-hunt-orchestrator' -q
  fi
}

patch_pod_key() {
  local id=$1
  local pub current
  pub=$(tr -d '\n' < "$SSH_KEY.pub")
  current=$(rest GET "/pods/$id" | jq -r '.env.PUBLIC_KEY // ""')
  [[ "$current" == "$pub" ]] && return 0
  log "Updating SSH key on $id (will need restart before SSH works)"
  jq -n --arg pub "$pub" '{env:{PUBLIC_KEY:$pub}}' | \
    rest PATCH "/pods/$id" --data @- >/dev/null
  rest POST "/pods/$id/restart" >/dev/null
  wait_ssh "$id" >/dev/null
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
  local start_cmd='mkdir -p ~/.ssh && echo "$PUBLIC_KEY" >> ~/.ssh/authorized_keys && chmod 700 ~/.ssh && chmod 600 ~/.ssh/authorized_keys && apt-get update -qq && DEBIAN_FRONTEND=noninteractive apt-get install -y -qq openssh-server git cmake build-essential python3-pip python3-venv jq rsync && mkdir -p /run/sshd && /usr/sbin/sshd -D'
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

list_hunt_pods() {
  rest GET /pods | jq -r --arg p "$POD_PREFIX" '.[] | select(.name|startswith($p)) | [.id,.name,.publicIp,(.portMappings["22"]//"")] | @tsv'
}

export_configs() {
  log "Exporting tier=$TIER GPU D1 configs..."
  python3 "$REPO/export_ctheory_gpu_d1.py" --tier "$TIER" --gpus "${NUM_WORKERS:-6}" -o "$REPO/output/ctheory_gpu_d1"
  local n
  n=$(find "$REPO/output/ctheory_gpu_d1" -name 'p135_d1_*.txt' | wc -l)
  log "Exported $n configs"
}

build_tarball() {
  log "Building repo tarball..."
  tar -czf /tmp/dk_p135.tar.gz \
    -C "$REPO" \
    --exclude=.git --exclude=data --exclude=node_modules \
    --exclude='*.tgz' --exclude=vendor \
    .
}

deploy_worker() {
  local id=$1 name=$2 ip=$3 port=$4 start=$5 end=$6
  local wid=$7
  log "Deploy $name ($id) worker=$wid configs $start-$end → $ip:$port"
  ssh -o StrictHostKeyChecking=no -o ConnectTimeout=30 -i "$SSH_KEY" -p "$port" "root@$ip" \
    "mkdir -p /workspace/p135 /workspace/dk"
  scp -o StrictHostKeyChecking=no -i "$SSH_KEY" -P "$port" \
    /tmp/dk_p135.tar.gz "root@$ip:/workspace/p135/dk.tar.gz"
  ssh -o StrictHostKeyChecking=no -i "$SSH_KEY" -p "$port" "root@$ip" \
    "tar --no-same-owner -xzf /workspace/p135/dk.tar.gz -C /workspace/dk"
  scp -o StrictHostKeyChecking=no -i "$SSH_KEY" -P "$port" \
    "$REPO/runpod/worker_bootstrap.sh" "root@$ip:/workspace/p135/bootstrap.sh"
  ssh -o StrictHostKeyChecking=no -o ConnectTimeout=30 -i "$SSH_KEY" -p "$port" "root@$ip" \
    "chmod +x /workspace/p135/bootstrap.sh && nohup /workspace/p135/bootstrap.sh $start $end $wid >> /workspace/p135/nohup-${wid}.out 2>&1 &"
  log "  launched worker $wid on $name"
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
  need jq; need ssh; need python3
  auth
  ensure_ssh_key
  export_configs
  build_tarball

  local -a rows=()
  collect_pods rows

  local n_workers=${#rows[@]}
  [[ "$n_workers" -gt 0 ]] || { echo "No pods available" >&2; exit 1; }

  export NUM_WORKERS="$n_workers"

  local total n
  total=$(find "$REPO/output/ctheory_gpu_d1" -name 'p135_d1_*.txt' | wc -l)
  n=$(( (total + n_workers - 1) / n_workers ))
  log "Distributing $total configs across $n_workers workers (~$n each)"

  local idx=0 wid=0 row id name ip port start end
  for row in "${rows[@]}"; do
    IFS='|' read -r id name ip port <<<"$row"
    read -r ip port < <(wait_ssh "$id") || { log "SKIP $name — SSH unavailable"; continue; }
    start=$idx
    end=$(( idx + n - 1 ))
    [[ $end -ge $((total-1)) ]] && end=$((total-1))
    deploy_worker "$id" "$name" "$ip" "$port" "$start" "$end" "$wid" &
    idx=$(( end + 1 ))
    wid=$(( wid + 1 ))
    [[ $idx -ge $total ]] && break
  done
  wait
  log "All workers launched. Monitor: bash $0 --status"
}

status() {
  auth
  ensure_ssh_key
  rest GET /pods | jq -r '.[] | select(.desiredStatus=="RUNNING") | [.name,.id,.publicIp,(.portMappings["22"]//""),.costPerHr] | @tsv' | while IFS=$'\t' read -r name id ip port cost; do
    echo "=== $name ($id) \$${cost}/hr $ip:$port ==="
    ssh -o StrictHostKeyChecking=no -o ConnectTimeout=8 -i "$SSH_KEY" -p "$port" "root@$ip" \
      'tail -8 /workspace/p135/worker-*.log 2>/dev/null | tail -8; ps aux | grep -E "rckangaroo|bootstrap" | grep -v grep | head -3; nvidia-smi --query-gpu=utilization.gpu,memory.used --format=csv,noheader 2>/dev/null || echo "(no gpu)"' \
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
