#!/usr/bin/env bash
# Deploy Vultr Cloud GPU with SSH key + anchor-hunt cloud-init (Vultr API v2).
#
# Prerequisites:
#   export VULTR_API_KEY="your-key-from-https://my.vultr.com/settings/#settingsapi"
#   Optional: export VULTR_REGION=ewr
#   Optional: export VULTR_SSH_PUBLIC_KEY_FILE=~/.ssh/id_ed25519.pub
#
# Usage:
#   bash vultr/deploy_gpu_anchor_api.sh              # list plans, deploy smallest vcg
#   bash vultr/deploy_gpu_anchor_api.sh --list-only  # show GPU plans + SSH keys
#   bash vultr/deploy_gpu_anchor_api.sh --destroy ID # delete instance when done
#
# Bare metal (vbm-* plans) uses /v2/bare-metals instead of /v2/instances and is
# selected automatically from the plan id:
#   VULTR_PLAN=vbm-112c-2048gb-8-a100-gpu VULTR_REGION=ewr bash vultr/deploy_gpu_anchor_api.sh
set -euo pipefail

REPO="${REPO:-$(cd "$(dirname "$0")/.." && pwd)}"
API="https://api.vultr.com/v2"
SSH_KEY_NAME="${VULTR_SSH_KEY_NAME:-distinguished-kangaroo-gpu}"
LABEL="${VULTR_LABEL:-p135-gpu-anchor}"
USERDATA="${VULTR_USERDATA:-$REPO/vultr/userdata-gpu-anchor.yaml}"
REGION="${VULTR_REGION:-}"
PLAN="${VULTR_PLAN:-}"

auth() { [[ -n "${VULTR_API_KEY:-}" ]] || { echo "Set VULTR_API_KEY (https://my.vultr.com/settings/#settingsapi)" >&2; exit 1; }; }
api() {
  local method=$1 path=$2
  shift 2
  curl -fsS -X "$method" "$API$path" \
    -H "Authorization: Bearer ${VULTR_API_KEY}" \
    -H "Content-Type: application/json" \
    "$@"
}

need_jq() { command -v jq &>/dev/null || { echo "Install jq: apt-get install -y jq" >&2; exit 1; }; }

list_ssh_keys() {
  echo "=== SSH keys (GET /v2/ssh-keys) ==="
  api GET /ssh-keys | jq -r '.ssh_keys[] | "\(.id)  \(.name)  \(.ssh_key[0:40])..."'
}

# Only the key id goes to stdout — the caller captures it into the create payload.
ensure_ssh_key() {
  local pub_file="${VULTR_SSH_PUBLIC_KEY_FILE:-$HOME/.ssh/id_ed25519.pub}"
  if [[ ! -f "$pub_file" ]]; then
    echo "No SSH public key at $pub_file — generating ed25519..." >&2
    mkdir -p "$(dirname "$pub_file")"
    ssh-keygen -t ed25519 -N "" -f "${pub_file%.pub}" -C "$SSH_KEY_NAME" >&2
  fi
  local pub
  pub=$(tr -d '\n' < "$pub_file")
  local existing
  existing=$(api GET /ssh-keys | jq -r --arg n "$SSH_KEY_NAME" '.ssh_keys[] | select(.name==$n) | .id' | head -1)
  if [[ -n "$existing" ]]; then
    echo "Reusing SSH key id=$existing ($SSH_KEY_NAME)" >&2
    echo "$existing"
    return
  fi
  echo "Creating SSH key via POST /v2/ssh-keys ..." >&2
  api POST /ssh-keys --data "$(jq -n --arg name "$SSH_KEY_NAME" --arg key "$pub" '{name:$name, ssh_key:$key}')" \
    | jq -r '.ssh_key.id'
}

list_gpu_plans() {
  echo "=== Cloud GPU plans (GET /v2/plans?type=vcg) ==="
  api GET "/plans?type=vcg&per_page=100" | jq -r '
    .plans[]
    | select(.gpu_brand != "none")
    | "\(.id)\t$\(.hourly_cost)/hr\t\(.gpu_brand) \(.gpu_count)x\tregions: \(.locations|join(","))"'
}

# Cloud GPU (vcg) plans are vGPU slices; multi-GPU cards only exist on bare metal.
list_metal_plans() {
  echo "=== Bare metal GPU plans (GET /v2/plans-metal) ==="
  api GET "/plans-metal?per_page=500" | jq -r '
    .plans_metal[]
    | select(.gpu_brand != null and .gpu_brand != "none")
    | "\(.id)\t\(.gpu_count)x \(.gpu_type)\tondemand $\(.hourly_cost)/hr=\(.deploy_ondemand)\tpreemptible $\(.hourly_cost_preemptible)/hr=\(.deploy_preemptible)\tregions: \(.locations|join(","))"'
}

is_metal_plan() { [[ "${1:-}" == vbm-* ]]; }
plan_endpoint() { is_metal_plan "$PLAN" && echo "/bare-metals" || echo "/instances"; }
plan_resource_key() { is_metal_plan "$PLAN" && echo "bare_metal" || echo "instance"; }

pick_plan_and_region() {
  local json filter='.plans[]'
  if is_metal_plan "$PLAN"; then
    json=$(api GET "/plans-metal?per_page=500")
    filter='.plans_metal[]'
  else
    json=$(api GET "/plans?type=vcg&per_page=100")
    if [[ -z "$PLAN" ]]; then
      PLAN=$(echo "$json" | jq -r '[.plans[] | select(.gpu_brand != "none")] | sort_by(.hourly_cost) | .[0].id')
    fi
  fi
  [[ -n "$PLAN" && "$PLAN" != "null" ]] || { echo "No GPU plans available in your account" >&2; exit 1; }

  local plan_json
  plan_json=$(echo "$json" | jq --arg p "$PLAN" "[$filter | select(.id==\$p)] | .[0]")
  [[ "$plan_json" != "null" ]] || { echo "Plan $PLAN not found" >&2; exit 1; }
  if [[ -z "$REGION" ]]; then
    REGION=$(echo "$plan_json" | jq -r '.locations[0] // empty')
  fi
  [[ -n "$REGION" ]] || { echo "Plan $PLAN has no available regions — set VULTR_REGION or pick another plan" >&2; exit 1; }

  local hourly
  hourly=$(echo "$plan_json" | jq -r 'if .deploy_ondemand == false then "\(.hourly_cost_preemptible) (preemptible only)" else "\(.hourly_cost)" end')
  echo "Using plan=$PLAN region=$REGION at \$$hourly/hr"
}

get_ubuntu_os_id() {
  if [[ -n "${VULTR_OS_ID:-}" ]]; then echo "$VULTR_OS_ID"; return; fi
  api GET /os | jq -r '.os[] | select(.name|test("Ubuntu 22.04")) | .id' | head -1
}

# GPU servers bill by the hour, so destroy searches both pools rather than making
# the caller remember which endpoint created the server.
destroy_instance() {
  local id=$1
  for path in /instances /bare-metals; do
    if api GET "$path/$id" &>/dev/null; then
      echo "Deleting $path/$id ..."
      api DELETE "$path/$id" >/dev/null
      echo "Deleted."
      return 0
    fi
  done
  echo "No instance or bare metal server with id $id" >&2
  return 1
}

deploy() {
  need_jq
  auth
  local ssh_id
  ssh_id=$(ensure_ssh_key)
  pick_plan_and_region
  local os_id
  os_id=$(get_ubuntu_os_id)
  [[ -n "$os_id" && "$os_id" != "null" ]] || { echo "Could not find Ubuntu 22.04 os_id; set VULTR_OS_ID" >&2; exit 1; }

  [[ -f "$USERDATA" ]] || { echo "Missing $USERDATA" >&2; exit 1; }
  local ud_b64
  ud_b64=$(base64 -w0 < "$USERDATA")

  local endpoint key
  endpoint=$(plan_endpoint)
  key=$(plan_resource_key)

  echo "=== Creating GPU server (POST /v2$endpoint) ==="
  local payload
  payload=$(jq -n \
    --arg region "$REGION" \
    --arg plan "$PLAN" \
    --argjson os_id "$os_id" \
    --arg label "$LABEL" \
    --arg hostname "$LABEL" \
    --arg ssh_id "$ssh_id" \
    --arg ud "$ud_b64" \
    '{
      region: $region,
      plan: $plan,
      os_id: $os_id,
      label: $label,
      hostname: $hostname,
      sshkey_id: [$ssh_id],
      user_data: $ud,
      enable_ipv6: true,
      backups: "disabled"
    }')

  local resp instance_id
  resp=$(api POST "$endpoint" --data "$payload")
  instance_id=$(echo "$resp" | jq -r --arg k "$key" '.[$k].id')
  echo "Server id: $instance_id"
  echo "Waiting for IP (status=active)..."
  local ip="" i
  for i in $(seq 1 60); do
    sleep 10
    local detail st
    detail=$(api GET "$endpoint/$instance_id")
    ip=$(echo "$detail" | jq -r --arg k "$key" '.[$k].main_ip // empty')
    st=$(echo "$detail" | jq -r --arg k "$key" '.[$k].status')
    echo "  [$i] status=$st ip=${ip:-pending}"
    [[ -n "$ip" && "$ip" != "null" && "$ip" != "0.0.0.0" && "$st" == "active" ]] && break
  done

  echo ""
  echo "=== Deployed ==="
  echo "SSH:  ssh root@$ip"
  echo "Logs: tail -f /var/log/ctheory/bootstrap.log"
  echo "Hit:  cat /var/log/ctheory/SOLVED.txt"
  echo "Destroy: VULTR_API_KEY=\$VULTR_API_KEY bash $0 --destroy $instance_id"
  mkdir -p "$REPO/output"
  echo "$instance_id" > "$REPO/output/vultr_gpu_instance_id.txt"
}

case "${1:-}" in
  --list-only)
    need_jq; auth
    list_ssh_keys
    echo ""
    list_gpu_plans
    echo ""
    list_metal_plans
    ;;
  --destroy)
    need_jq; auth
    destroy_instance "${2:?instance id required}"
    ;;
  --help|-h)
    sed -n '2,20p' "$0"
    ;;
  *)
    deploy
    ;;
esac
