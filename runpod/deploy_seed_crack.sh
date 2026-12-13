#!/usr/bin/env bash
# Rent a cheap RunPod GPU and run the Time-Will-Tell seed cracker.
#
#   export RUNPOD_API_KEY=rpa_...
#   bash runpod/deploy_seed_crack.sh --list-only
#   bash runpod/deploy_seed_crack.sh              # create cheapest GPU, run, pull results
#   bash runpod/deploy_seed_crack.sh --status
#   bash runpod/deploy_seed_crack.sh --destroy [POD_ID]
#
# Does NOT embed the API key. Deep BIP39 subset search is CPU-bound; GPU is
# used only as a fast rented box (any small card is fine).
set -euo pipefail

REPO="${REPO:-$(cd "$(dirname "$0")/.." && pwd)}"
REST="https://rest.runpod.io/v1"
GRAPHQL="https://api.runpod.io/graphql"
POD_PREFIX="${POD_PREFIX:-twt-seed}"
POD_NAME="${RUNPOD_POD_NAME:-twt-seed-1}"
SSH_KEY="${SSH_KEY:-/tmp/runpod_twt_seed_key}"
IMAGE="${RUNPOD_IMAGE:-runpod/pytorch:1.0.2-cu1281-torch280-ubuntu2404}"
REPO_URL="${REPO_URL:-https://github.com/escache/distinguished-kangaroo.git}"
REPO_BRANCH="${REPO_BRANCH:-cursor/time-will-tell-seed-b049}"
CLOUD_TYPE="${CLOUD_TYPE:-SECURE}"
# Cheapest first — seed crack is CPU work.
GPU_PREFERENCE=(
  "NVIDIA GeForce RTX 3070"
  "NVIDIA GeForce RTX 3080"
  "NVIDIA GeForce RTX 4070 Ti"
  "NVIDIA GeForce RTX 3090"
  "NVIDIA GeForce RTX 4090"
)

log() { echo "[$(date +%H:%M:%S)] $*" >&2; }
need() { command -v "$1" &>/dev/null || { echo "Install $1" >&2; exit 1; }; }
auth() { [[ -n "${RUNPOD_API_KEY:-}" ]] || { echo "Set RUNPOD_API_KEY" >&2; exit 1; }; }

rest() {
  local method=$1 path=$2
  shift 2
  curl --fail-with-body -sS -X "$method" "$REST$path" \
    -H "Authorization: Bearer $RUNPOD_API_KEY" \
    -H "Content-Type: application/json" "$@"
}

gpu_types() {
  curl -fsS "$GRAPHQL" -H "Authorization: Bearer $RUNPOD_API_KEY" \
    -H "Content-Type: application/json" \
    --data '{"query":"query{gpuTypes{id displayName memoryInGb lowestPrice(input:{gpuCount:1}){uninterruptablePrice minimumBidPrice}}}"}'
}

list_gpu_types() {
  gpu_types | jq -r '
    .data.gpuTypes[]
    | select(.lowestPrice.uninterruptablePrice != null)
    | "\(.lowestPrice.uninterruptablePrice)\t\(.id)\t\(.memoryInGb)GB"' \
    | sort -n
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
    ssh-keygen -t ed25519 -f "$SSH_KEY" -N '' -C 'twt-seed' -q
  fi
}

create_pod() {
  local gpu=$1 name=$2 pub
  pub=$(tr -d '\n' < "$SSH_KEY.pub")
  local start_cmd='mkdir -p ~/.ssh && echo "$PUBLIC_KEY" >> ~/.ssh/authorized_keys && chmod 700 ~/.ssh && chmod 600 ~/.ssh/authorized_keys && apt-get update -qq && DEBIAN_FRONTEND=noninteractive apt-get install -y -qq openssh-server git python3 python3-pip python3-venv jq && mkdir -p /run/sshd && /usr/sbin/sshd -D'
  jq -n \
    --arg name "$name" --arg image "$IMAGE" --arg gpu "$gpu" \
    --arg pub "$pub" --arg cmd "$start_cmd" --arg cloud "$CLOUD_TYPE" \
    '{
      name: $name,
      imageName: $image,
      gpuTypeIds: [$gpu],
      gpuCount: 1,
      cloudType: $cloud,
      computeType: "GPU",
      containerDiskInGb: 40,
      volumeInGb: 10,
      volumeMountPath: "/workspace",
      ports: ["22/tcp"],
      supportPublicIp: true,
      env: { PUBLIC_KEY: $pub },
      dockerStartCmd: ["bash", "-lc", $cmd]
    }' | rest POST /pods --data @- | jq -r '.id'
}

wait_ssh() {
  local id=$1 ip port i detail
  for i in $(seq 1 60); do
    sleep 8
    detail=$(rest GET "/pods/$id")
    ip=$(jq -r '.publicIp // empty' <<<"$detail")
    port=$(jq -r '.portMappings["22"] // empty' <<<"$detail")
    if [[ -n "$ip" && -n "$port" ]] && \
       ssh -o StrictHostKeyChecking=no -o UserKnownHostsFile=/dev/null -o ConnectTimeout=8 -o BatchMode=yes \
         -i "$SSH_KEY" -p "$port" "root@$ip" true 2>/dev/null; then
      echo "$ip $port"
      return 0
    fi
    log "  [$id] waiting SSH ($i) ip=${ip:-?} port=${port:-?}"
  done
  return 1
}

destroy_pod() {
  local id=$1
  log "Deleting pod $id"
  rest DELETE "/pods/$id" >/dev/null || true
}

list_pods() {
  rest GET /pods | jq -r --arg p "$POD_PREFIX" '
    .[] | select(.name|startswith($p))
    | [.id,.name,.desiredStatus,.publicIp,(.portMappings["22"]//"")] | @tsv'
}

run_remote() {
  local id=$1 ip=$2 port=$3
  log "Syncing cracker to $ip:$port"
  ssh -o StrictHostKeyChecking=no -o UserKnownHostsFile=/dev/null -i "$SSH_KEY" -p "$port" "root@$ip" \
    "mkdir -p /workspace/twt && cd /workspace/twt && \
     (test -d repo/.git && git -C repo fetch origin && git -C repo checkout '$REPO_BRANCH' && git -C repo pull --ff-only || \
      git clone --branch '$REPO_BRANCH' --depth 1 '$REPO_URL' repo) && \
     cd repo && pip3 install -q mnemonic 2>/dev/null || true && \
     nohup env PYTHONPATH=. python3 -m research.chain.crack_time_will_tell_seed --deep \
       --out output/time_will_tell_seed_crack.json \
       > /workspace/twt/crack.log 2>&1 & echo \$! > /workspace/twt/crack.pid && \
     echo started pid=\$(cat /workspace/twt/crack.pid)"
}

pull_status() {
  local id=$1
  local detail ip port
  detail=$(rest GET "/pods/$id")
  ip=$(jq -r '.publicIp // empty' <<<"$detail")
  port=$(jq -r '.portMappings["22"] // empty' <<<"$detail")
  [[ -n "$ip" && -n "$port" ]] || { log "pod $id has no SSH yet"; return 1; }
  ssh -o StrictHostKeyChecking=no -o UserKnownHostsFile=/dev/null -i "$SSH_KEY" -p "$port" "root@$ip" \
    'tail -n 40 /workspace/twt/crack.log 2>/dev/null; echo ---; \
     if test -f /workspace/twt/repo/output/time_will_tell_seed_crack.json; then \
       python3 -c "import json;d=json.load(open(\"/workspace/twt/repo/output/time_will_tell_seed_crack.json\"));print(\"hits\",len(d.get(\"hits\",[])),\"stats\",d.get(\"stats\"))"; \
     else echo "no result json yet"; fi'
}

usage() {
  cat <<EOF
Usage: bash runpod/deploy_seed_crack.sh [--list-only|--status|--destroy [ID]|--add]
Env: RUNPOD_API_KEY, GPU_TYPE_ID, CLOUD_TYPE=SECURE|COMMUNITY, REPO_BRANCH
EOF
}

main() {
  need curl; need jq; need ssh; need ssh-keygen
  auth
  ensure_ssh_key
  local mode="${1:-}"
  case "$mode" in
    --list-only)
      list_gpu_types
      echo "--- pods ---"
      list_pods
      ;;
    --status)
      list_pods
      local id
      id=$(list_pods | awk 'NR==1{print $1}')
      [[ -n "$id" ]] || { log "no pods"; exit 1; }
      pull_status "$id"
      ;;
    --destroy)
      local id="${2:-}"
      if [[ -z "$id" ]]; then
        id=$(list_pods | awk 'NR==1{print $1}')
      fi
      [[ -n "$id" ]] || { log "no pod id"; exit 1; }
      destroy_pod "$id"
      ;;
    --add|"")
      local gpu id endpoint ip port
      gpu=$(pick_gpu)
      log "Picked GPU: $gpu"
      # reuse existing
      id=$(list_pods | awk 'NR==1{print $1}')
      if [[ -z "$id" || "$mode" == "--add" ]]; then
        log "Creating pod $POD_NAME ..."
        id=$(create_pod "$gpu" "$POD_NAME")
        log "Created pod id=$id"
      else
        log "Reusing pod id=$id"
      fi
      endpoint=$(wait_ssh "$id") || { log "SSH wait failed"; exit 1; }
      ip=$(awk '{print $1}' <<<"$endpoint")
      port=$(awk '{print $2}' <<<"$endpoint")
      # Push local tree if branch not on remote yet — fall back to scp of script
      if ! git -C "$REPO" ls-remote --heads origin "$REPO_BRANCH" | grep -q .; then
        log "Branch not on origin yet — scp local cracker"
        ssh -o StrictHostKeyChecking=no -o UserKnownHostsFile=/dev/null -i "$SSH_KEY" -p "$port" "root@$ip" \
          "mkdir -p /workspace/twt/repo/research/chain /workspace/twt/repo/kangaroo_solver /workspace/twt/repo/assets /workspace/twt/repo/output /workspace/twt/repo/data"
        # Minimal sync: whole repo via rsync/scp of needed paths
        scp -o StrictHostKeyChecking=no -o UserKnownHostsFile=/dev/null -i "$SSH_KEY" -P "$port" -r \
          "$REPO/research" "$REPO/kangaroo_solver" "$REPO/assets" "$REPO/data" \
          "root@$ip:/workspace/twt/repo/" 2>/dev/null || true
        # Ensure __init__ files and puzzle csv
        scp -o StrictHostKeyChecking=no -o UserKnownHostsFile=/dev/null -i "$SSH_KEY" -P "$port" \
          "$REPO/research/chain/crack_time_will_tell_seed.py" \
          "root@$ip:/workspace/twt/repo/research/chain/"
        ssh -o StrictHostKeyChecking=no -o UserKnownHostsFile=/dev/null -i "$SSH_KEY" -p "$port" "root@$ip" \
          "cd /workspace/twt/repo && nohup env PYTHONPATH=. python3 -m research.chain.crack_time_will_tell_seed --deep \
             --out output/time_will_tell_seed_crack.json > /workspace/twt/crack.log 2>&1 & echo \$! > /workspace/twt/crack.pid && \
           echo started pid=\$(cat /workspace/twt/crack.pid)"
      else
        run_remote "$id" "$ip" "$port"
      fi
      log "Pod $id running cracker. Poll with: bash runpod/deploy_seed_crack.sh --status"
      log "Destroy when done: bash runpod/deploy_seed_crack.sh --destroy $id"
      echo "$id"
      ;;
    *)
      usage; exit 1
      ;;
  esac
}

main "$@"
