#!/bin/bash
# Vultr User Data — shell script (if cloud-config YAML fails)
# EDIT PASSWORD BELOW before pasting into Vultr User Data field.

ROOT_PASSWORD="CHANGE_ME_StrongPassword_123!"

set -uo pipefail
export DEBIAN_FRONTEND=noninteractive

apt-get update -qq
apt-get install -y -qq git python3 python3-pip build-essential libgmp-dev openssh-server

# Enable root password login
echo "root:${ROOT_PASSWORD}" | chpasswd
mkdir -p /etc/ssh/sshd_config.d
cat >/etc/ssh/sshd_config.d/99-ctheory-login.conf <<'SSHD'
PermitRootLogin yes
PasswordAuthentication yes
PubkeyAuthentication yes
SSHD
systemctl restart ssh 2>/dev/null || systemctl restart sshd

mkdir -p /var/log/ctheory
LOG=/var/log/ctheory/bootstrap.log
exec > >(tee -a "$LOG") 2>&1

echo "=== C-Theory CPU hunt $(date -Iseconds) ==="
echo "SSH: root + password you set in this script"
echo "CPUs=$(nproc) RAM=$(free -h | awk '/Mem:/{print $2}')"

git clone --branch cursor/ctheory-speedup-0faf --depth 1 \
  https://github.com/escache/distinguished-kangaroo.git /opt/distinguished-kangaroo || exit 1

cd /opt/distinguished-kangaroo
python3 -m pip install --upgrade pip -q
python3 -m pip install coincurve -q

python3 benchmark_cpu_ec.py | tee /var/log/ctheory/benchmark.log || true
python3 analyze_ctheory_puzzle135.py --self-test | tee /var/log/ctheory/selftest.log || true

python3 hunt_ctheory_puzzle135.py --workers 32 --trailing-only 2>&1 | tee /var/log/ctheory/hunt.log || true
python3 hunt_ctheory_puzzle135.py --workers 32 --tier quick 2>&1 | tee -a /var/log/ctheory/hunt.log || true

if [[ -f output/solution_puzzle135_ctheory.txt ]]; then
  cp output/solution_puzzle135_ctheory.txt /var/log/ctheory/SOLUTION.txt
  echo "SOLVED"
fi

echo "Done. ssh root@server  tail -f /var/log/ctheory/hunt.log"
