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

ensure_ssh_key() {
  local pub_file="${VULTR_SSH_PUBLIC_KEY_FILE:-$HOME/.ssh/id_ed25519.pub}"
  if [[ ! -f "$pub_file" ]]; then
    echo "No SSH public key at $pub_file — generating ed25519..."
    mkdir -p "$(dirname "$pub_file")"
    ssh-keygen -t ed25519 -N "" -f "${pub_file%.pub}" -C "$SSH_KEY_NAME"
  fi
  local pub
  pub=$(tr -d '\n' < "$pub_file")
  local existing
  existing=$(api GET /ssh-keys | jq -r --arg n "$SSH_KEY_NAME" '.ssh_keys[] | select(.name==$n) | .id' | head -1)
  if [[ -n "$existing" ]]; then
    echo "Reusing SSH key id=$existing ($SSH_KEY_NAME)"
    echo "$existing"
    return
  fi
  echo "Creating SSH key via POST /v2/ssh-keys ..."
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

pick_plan_and_region() {
  local json
  json=$(api GET "/plans?type=vcg&per_page=100")
  if [[ -n "$PLAN" ]]; then
    :
  else
    PLAN=$(echo "$json" | jq -r '[.plans[] | select(.gpu_brand != "none")] | sort_by(.hourly_cost) | .[0].id')
  fi
  [[ -n "$PLAN" && "$PLAN" != "null" ]] || { echo "No vcg GPU plans available in your account" >&2; exit 1; }
  if [[ -z "$REGION" ]]; then
    REGION=$(echo "$json" | jq -r --arg p "$PLAN" '.plans[] | select(.id==$p) | .locations[0]')
  fi
  echo "Using plan=$PLAN region=$REGION"
}

get_ubuntu_os_id() {
  if [[ -n "${VULTR_OS_ID:-}" ]]; then echo "$VULTR_OS_ID"; return; fi
  api GET /os | jq -r '.os[] | select(.name|test("Ubuntu 22.04")) | .id' | head -1
}

destroy_instance() {
  local id=$1
  echo "Deleting instance $id ..."
  api DELETE "/instances/$id" >/dev/null
  echo "Deleted."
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

  echo "=== Creating GPU instance (POST /v2/instances) ==="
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
  resp=$(api POST /instances --data "$payload")
  instance_id=$(echo "$resp" | jq -r '.instance.id')
  echo "Instance id: $instance_id"
  echo "Waiting for IP (status=active)..."
  local ip="" i
  for i in $(seq 1 60); do
    sleep 10
    ip=$(api GET "/instances/$instance_id" | jq -r '.instance.main_ip // empty')
    local st
    st=$(api GET "/instances/$instance_id" | jq -r '.instance.status')
    echo "  [$i] status=$st ip=${ip:-pending}"
    [[ -n "$ip" && "$ip" != "null" && "$st" == "active" ]] && break
  done

  echo ""
  echo "=== Deployed ==="
  echo "SSH:  ssh root@$ip"
  echo "Logs: tail -f /var/log/ctheory/bootstrap.log"
  echo "Hit:  cat /var/log/ctheory/SOLVED.txt"
  echo "Destroy: VULTR_API_KEY=\$VULTR_API_KEY bash $0 --destroy $instance_id"
  echo "$instance_id" > "$REPO/output/vultr_gpu_instance_id.txt"
}

case "${1:-}" in
  --list-only)
    need_jq; auth
    list_ssh_keys
    echo ""
    list_gpu_plans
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
