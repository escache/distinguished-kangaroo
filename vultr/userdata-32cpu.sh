#!/bin/bash
# Vultr User Data (shell script format)
# Instance: 32 vCPU / 64 GB RAM / 500 GB NVMe
# Paste into Vultr Deploy → User Data if cloud-config YAML is not accepted

set -euo pipefail
export DEBIAN_FRONTEND=noninteractive

apt-get update -qq
apt-get install -y -qq git python3 python3-pip python3-venv build-essential libgmp-dev tmux

cat >/etc/ctheory-hunt.env <<'ENV'
REPO_URL=https://github.com/escache/distinguished-kangaroo.git
REPO_BRANCH=cursor/ctheory-speedup-0faf
REPO_DIR=/opt/distinguished-kangaroo
WORKERS=32
HUNT_TIER=quick
LOG_DIR=/var/log/ctheory
RUN_SELF_TEST=1
ENV

mkdir -p /var/log/ctheory
LOG=/var/log/ctheory/bootstrap.log
exec > >(tee -a "$LOG") 2>&1

echo "=== C-Theory CPU hunt $(date -Iseconds) ==="
echo "CPUs=$(nproc) RAM=$(free -h | awk '/Mem:/{print $2}')"

git clone --branch cursor/ctheory-speedup-0faf --depth 1 \
  https://github.com/escache/distinguished-kangaroo.git /opt/distinguished-kangaroo

cd /opt/distinguished-kangaroo
python3 -m pip install --upgrade pip
python3 -m pip install coincurve

python3 benchmark_cpu_ec.py | tee /var/log/ctheory/benchmark.log
python3 analyze_ctheory_puzzle135.py --self-test | tee /var/log/ctheory/selftest.log

# TRAILING first (~6 slots)
if python3 hunt_ctheory_puzzle135.py --workers 32 --trailing-only 2>&1 | tee -a /var/log/ctheory/hunt.log; then
  echo "SOLVED" > /var/log/ctheory/SOLVED
  exit 0
fi

# Quick tier (~570 slots)
python3 hunt_ctheory_puzzle135.py --workers 32 --tier quick 2>&1 | tee -a /var/log/ctheory/hunt.log || true

if [[ -f output/solution_puzzle135_ctheory.txt ]]; then
  cp output/solution_puzzle135_ctheory.txt /var/log/ctheory/SOLUTION.txt
  python3 vultr/verify_solution.py /var/log/ctheory/SOLUTION.txt
  echo "SOLVED" > /var/log/ctheory/SOLVED
fi

echo "Done. tail -f /var/log/ctheory/hunt.log"
