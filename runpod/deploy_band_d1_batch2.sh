#!/usr/bin/env bash
# Deploy the #140 CPU band-D1 batch-2 hunt (top-96 R2, gap5est+ratios,
# 2688 slots) across RunPod RTX 4090 pods.
#
# The blind-priority slot list is disjoint-sharded over every vCPU of every
# pod (one bsgs-band process per core); each shard writes its own
# run.log / run_summary.json / SOLVED.json under the pod's /workspace volume.
#
#   export RUNPOD_API_KEY=rpa_...
#   bash runpod/deploy_band_d1_batch2.sh                # create 4 pods, launch all shards
#   bash runpod/deploy_band_d1_batch2.sh --status       # poll shard progress / SOLVED.json
#   bash runpod/deploy_band_d1_batch2.sh --delete       # stop + delete the pods
#
# Tunables: NPOTS (4), REPO, RUNPOD_IMAGE, GPU_TYPE_ID, POD_PREFIX.
#
set -euo pipefail

REPO="${REPO:-$(cd "$(dirname "$0")/.." && pwd)}"
REST="https://rest.runpod.io/v1"
GRAPHQL="https://api.runpod.io/graphql"
SSH_KEY="${SSH_KEY:-/tmp/runpod_p140_key}"
POD_PREFIX="${POD_PREFIX:-band140-b2}"
NPOTS="${NPOTS:-4}"
IMAGE="${RUNPOD_IMAGE:-runpod/pytorch:1.0.2-cu1281-torch280-ubuntu2404}"
BAND_DIR="/workspace/band"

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

ensure_ssh_key() {
  if [[ ! -f "$SSH_KEY" ]]; then
    ssh-keygen -t ed25519 -f "$SSH_KEY" -N '' -C 'band140-b2-orchestrator' -q
  fi
}

SSH_OPTS=(-o StrictHostKeyChecking=no -o UserKnownHostsFile=/dev/null -o LogLevel=ERROR)

ssh_pod() { # ip port cmd  (-n so ssh cannot steal the collector's stdin)
  ssh "${SSH_OPTS[@]}" -n -o ConnectTimeout=30 -i "$SSH_KEY" -p "$2" "root@$1" "$3"
}

scp_pod() { # local_path remote_path ip port
  scp "${SSH_OPTS[@]}" -i "$SSH_KEY" -P "$4" "$1" "root@$3:$2"
}

wait_ssh() {
  local id=$1 ip port i
  for i in $(seq 1 90); do
    sleep 10
    ip=$(rest GET "/pods/$id" | jq -r '.publicIp // empty')
    port=$(rest GET "/pods/$id" | jq -r '.portMappings["22"] // empty')
    if [[ -n "$ip" && -n "$port" ]] && \
       ssh "${SSH_OPTS[@]}" -n -o ConnectTimeout=8 -o BatchMode=yes \
         -i "$SSH_KEY" -p "$port" "root@$ip" true 2>/dev/null; then
      echo "$ip $port"
      return 0
    fi
    log "  [$id] waiting SSH ($i/90) ip=${ip:-?} port=${port:-?}"
  done
  return 1
}

create_pod() {
  local name=$1 pub resp id code tmp
  pub=$(tr -d '\n' < "$SSH_KEY.pub")
  local start_cmd='mkdir -p ~/.ssh && echo "$PUBLIC_KEY" >> ~/.ssh/authorized_keys && chmod 700 ~/.ssh && chmod 600 ~/.ssh/authorized_keys && apt-get update -qq && DEBIAN_FRONTEND=noninteractive apt-get install -y -qq openssh-server git python3 jq rsync && mkdir -p /run/sshd && /usr/sbin/sshd -D'
  tmp=$(mktemp)
  jq -n \
    --arg name "$name" --arg image "$IMAGE" \
    --arg gpu "${GPU_TYPE_ID:-NVIDIA GeForce RTX 4090}" \
    --arg pub "$pub" --arg cmd "$start_cmd" \
    --arg cloud "${CLOUD_TYPE:-SECURE}" \
    '{
      name: $name,
      imageName: $image,
      gpuTypeIds: [$gpu],
      gpuCount: 1,
      cloudType: $cloud,
      computeType: "GPU",
      containerDiskInGb: 80,
      volumeInGb: 20,
      volumeMountPath: "/workspace",
      ports: ["22/tcp"],
      supportPublicIp: true,
      env: { PUBLIC_KEY: $pub },
      dockerStartCmd: ["bash", "-lc", $cmd]
    }' | curl -sS -o "$tmp" -w '%{http_code}' -X POST "$REST/pods" \
      -H "Authorization: Bearer $RUNPOD_API_KEY" \
      -H "Content-Type: application/json" --data @- >"${tmp}.code"
  code=$(cat "${tmp}.code")
  resp=$(cat "$tmp")
  rm -f "$tmp" "${tmp}.code"
  id=$(jq -r '.id // empty' <<<"$resp")
  if [[ "$code" != 2* || -z "$id" ]]; then
    log "create_pod $name failed HTTP $code: $resp" >&2
    return 1
  fi
  echo "$id"
}

total_slots() {
  python3 - "$REPO" <<'EOF'
import sys
sys.path.insert(0, sys.argv[1])
from research.ctheory.cpu_band_d1_hunt import build_slots_140
print(len(build_slots_140(96, "gap5est+ratios")))
EOF
}

build_tarball() {
  log "Building minimal repo tarball (solver + data + hunt)..."
  tar -czf /tmp/dk_band140.tar.gz \
    -C "$REPO" \
    --exclude='*/__pycache__' --exclude='*.pyc' \
    kangaroo_solver research data/puzzle_targets.csv runpod
}

deploy_one() { # id name ip port shard_lines
  local id=$1 name=$2 ip=$3 port=$4 lines=$5
  log "Deploy $name ($id) → $ip:$port"
  ssh_pod "$ip" "$port" "mkdir -p $BAND_DIR/logs $BAND_DIR/repo"
  scp_pod /tmp/dk_band140.tar.gz "$BAND_DIR/dk.tar.gz" "$ip" "$port"
  ssh_pod "$ip" "$port" "tar --no-same-owner -xzf $BAND_DIR/dk.tar.gz -C $BAND_DIR/repo"
  scp_pod "$REPO/runpod/worker_bootstrap_band140.sh" "$BAND_DIR/bootstrap.sh" "$ip" "$port"
  printf '%s\n' "$lines" | ssh "${SSH_OPTS[@]}" -o ConnectTimeout=30 -i "$SSH_KEY" -p "$port" "root@$ip" "cat > $BAND_DIR/shards.env"
  ssh_pod "$ip" "$port" \
    "chmod +x $BAND_DIR/bootstrap.sh && nohup $BAND_DIR/bootstrap.sh >> $BAND_DIR/bootstrap.log 2>&1"
  log "  launched $(printf '%s' "$lines" | grep -c .) shards on $name"
}

main_deploy() {
  need jq; need ssh; need scp
  auth
  ensure_ssh_key
  log "GPU: ${GPU_TYPE_ID:-NVIDIA GeForce RTX 4090} (override: GPU_TYPE_ID)"

  build_tarball
  local total chunk
  total=$(total_slots)
  log "Batch-2 slot list: $total slots"

  # 1) ensure NPOTS running pods
  local i name id
  for ((i=1; i<=NPOTS; i++)); do
    name="${POD_PREFIX}-$i"
    if rest GET /pods | jq -e --arg n "$name" '.[] | select(.name == $n and .desiredStatus == "RUNNING")' >/dev/null 2>&1; then
      log "Pod $name already RUNNING"
      continue
    fi
    log "Creating $name (RTX 4090)..."
    if ! id=$(create_pod "$name"); then
      log "retry $name on COMMUNITY cloud"
      id=$(CLOUD_TYPE=COMMUNITY create_pod "$name") || {
        log "giving up on $name"
        exit 1
      }
    fi
    log "  created $id"
  done

  local ready=0
  for ((i=1; i<=60; i++)); do
    ready=$(rest GET /pods | jq -r --arg p "$POD_PREFIX" '[.[] | select(.desiredStatus=="RUNNING" and (.name|startswith($p)))] | length')
    [[ "$ready" -ge "$NPOTS" ]] && break
    log "waiting for pods RUNNING ($ready/$NPOTS)"
    sleep 5
  done

  # 2) collect running pods + cgroup vCPU count (nproc is the bare-metal host)
  local -a rows=()
  while IFS=$'\t' read -r id name ip port vcpu; do
    [[ -z "${id:-}" ]] && continue
    read -r ip port < <(wait_ssh "$id") || { log "SKIP $name — SSH unavailable"; continue; }
    local ncpu="${vcpu:-8}"
    [[ "$ncpu" -lt 1 ]] && ncpu=8
    [[ "$ncpu" -gt 16 ]] && ncpu=16
    log "  $name cpus=$ncpu (api vcpu=${vcpu:-?})"
    rows+=("$id|$name|$ip|$port|$ncpu")
  done < <(rest GET /pods | jq -r --arg p "$POD_PREFIX" '.[] | select(.desiredStatus=="RUNNING" and (.name|startswith($p))) | [.id,.name,.publicIp,(.portMappings["22"]//""),(.vcpuCount//8)] | @tsv')
  [[ ${#rows[@]} -gt 0 ]] || { echo "No pods available" >&2; exit 1; }

  local P=0 r
  for r in "${rows[@]}"; do P=$(( P + ${r##*|} )); done
  chunk=$(( (total + P - 1) / P ))
  log "Sharding $total slots into $chunk-slot slices across $P cores (${#rows[@]} pods)"

  # 3) assign disjoint global slices; launch
  local k=0 row
  for row in "${rows[@]}"; do
    IFS='|' read -r id name ip port ncpu <<<"$row"
    local lines="" j start count suf
    for ((j=0; j<ncpu; j++)); do
      start=$(( k * chunk ))
      count=$(( chunk < total - start ? chunk : total - start ))
      [[ $count -le 0 ]] && { k=$((k+1)); continue; }
      suf="_batch2_s$(printf '%02d' "$k")"
      lines+="$start $count $suf"$'\n'
      k=$(( k + 1 ))
    done
    deploy_one "$id" "$name" "$ip" "$port" "$lines" &
  done
  wait
  log "All shards launched. Monitor: bash $0 --status"
}

status() {
  auth
  ensure_ssh_key
  rest GET /pods | jq -r --arg p "$POD_PREFIX" \
    '.[] | select(.name|startswith($p)) | [.name,.id,.publicIp,(.portMappings["22"]//""),.desiredStatus,.costPerHr] | @tsv' |
  while IFS=$'\t' read -r name id ip port ds cost; do
    echo "=== $name ($id) $ds ${cost:-?}/hr $ip:$port ==="
    ssh "${SSH_OPTS[@]}" -n -o ConnectTimeout=8 -i "$SSH_KEY" -p "$port" "root@$ip" '
      cd /workspace/band 2>/dev/null || { echo "(band dir missing)"; exit 0; }
      nprocs=$(pgrep -cf cpu_band_d1_hunt || echo 0)
      nwant=$(wc -l < shards.env 2>/dev/null || echo 0)
      ndone=$(cat logs*_batch2_s*.out 2>/dev/null | grep -c "^\[" || echo 0)
      nslots=$(awk "{s+=\$2} END {print s}" shards.env 2>/dev/null || echo 0)
      echo "procs: $nprocs/$nwant  slots done: $ndone/$nslots"
      cat logs*_batch2_s*.out 2>/dev/null | grep -E "HIT|SOLVED" | tail -5
      find repo/output -name SOLVED.json 2>/dev/null | head -4
      tail -1 logs*_batch2_s*.out 2>/dev/null | head -4' \
      2>/dev/null || echo "(ssh unreachable)"
  done
}

delete() {
  auth
  rest GET /pods | jq -r --arg p "$POD_PREFIX" \
    '.[] | select(.name|startswith($p)) | .id' | while read -r id; do
    log "Stopping $id"
    rest POST "/pods/$id/stop" >/dev/null || true
  done
  rest GET /pods | jq -r --arg p "$POD_PREFIX" \
    '.[] | select(.name|startswith($p)) | .id' | while read -r id; do
    log "Deleting $id"
    rest DELETE "/pods/$id" >/dev/null || true
  done
}

case "${1:-}" in
  --status) status ;;
  --delete) delete ;;
  "") main_deploy ;;
  *) echo "Usage: $0 [--status | --delete]" >&2; exit 1 ;;
esac
