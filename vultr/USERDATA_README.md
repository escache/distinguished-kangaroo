# Vultr User Data — 32 vCPU / 64 GB CPU Hunt

## Login does NOT work by default on Vultr

Vultr Ubuntu images use **SSH keys only** — there is no built-in username/password unless you set one in User Data.

| What people try | Why it fails |
|-----------------|--------------|
| Random username/password | Vultr never created one |
| Password from old email | Cloud-init overwrote it |
| `ubuntu` / `admin` | Wrong user — use **`root`** |

---

## Fix: edit userdata BEFORE deploy

Open `vultr/userdata-32cpu.yaml` and change:

```yaml
chpasswd:
  list: |
    root:YOUR_ACTUAL_PASSWORD_HERE

ssh_authorized_keys:
  - "ssh-ed25519 AAAA... your-key"
```

**Or** at Vultr deploy: add your **SSH Public Key** under SSH Keys (recommended).

---

## How to log in

### Option A — SSH key (best)

```bash
ssh root@YOUR_VULTR_IP
```

Use the **private key** matching the public key you added at deploy.

### Option B — Password

Only works if you set `root:YourPassword` in userdata **before** deploying:

```bash
ssh root@YOUR_VULTR_IP
# password: what you put in chpasswd
```

### Option C — Vultr web console

1. Vultr panel → your instance → **View Console**
2. Login: **`root`**
3. Password: what you set in userdata `chpasswd` section
4. Wait 2–5 min after deploy for cloud-init to finish

---

## If already deployed (password broken)

1. **View Console** in Vultr panel (works without SSH)
2. Login as root — try password from your userdata
3. Or **reinstall** instance with fixed userdata + SSH key

Reset via console:

```bash
passwd root
sed -i 's/^#*PasswordAuthentication.*/PasswordAuthentication yes/' /etc/ssh/sshd_config
sed -i 's/^#*PermitRootLogin.*/PermitRootLogin yes/' /etc/ssh/sshd_config
systemctl restart ssh
```

---

## Paste into Vultr User Data

**Enable cloud-init** if the deploy page has that checkbox.

Copy entire file: **`vultr/userdata-32cpu.yaml`** (after editing password)

Fallback: **`vultr/userdata-32cpu.sh`** (edit `ROOT_PASSWORD=` at top)

---

## Your instance

| Spec | Value |
|------|--------|
| vCPUs | **32** |
| RAM | **64 GB** |
| Storage | 500 GB NVMe |
| Workers | **32** (one slot per core) |

## What to paste in Vultr

**Option A — cloud-init (recommended on Ubuntu 22.04):**

Copy the entire contents of:

```
vultr/userdata-32cpu.yaml
```

**Option B — shell script:**

Copy the entire contents of:

```
vultr/userdata-32cpu.sh
```

### Vultr console steps

1. **Deploy** → pick your **32 vCPU / 64 GB** plan
2. Image: **Ubuntu 22.04 LTS**
3. **User Data** field → paste `userdata-32cpu.yaml` (or `.sh`)
4. Add SSH key
5. Deploy

## What runs on first boot

1. Installs `git`, `python3`, `coincurve`, build tools
2. Clones `cursor/ctheory-speedup-0faf` branch
3. Benchmarks EC speed
4. Self-test on solved puzzle #130
5. **Phase A:** TRAILING-only hunt (~6 slots, minutes)
6. **Phase B:** `--tier quick` (~570 slots, TRAILING + FUSED ±1%)

## Monitor after deploy

```bash
ssh root@YOUR_IP

# Bootstrap progress
tail -f /var/log/ctheory/bootstrap.log

# Hunt progress
tail -f /var/log/ctheory/hunt.log

# Or if using cloud-init systemd service
tail -f /var/log/ctheory/service.log
systemctl status ctheory-hunt
```

## On solve

```bash
cat /var/log/ctheory/SOLUTION.txt
# or
cat /opt/distinguished-kangaroo/output/solution_puzzle135_ctheory.txt
```

## Customize before deploy

Edit these in the userdata file:

| Variable | Default | Options |
|----------|---------|---------|
| `WORKERS` | `32` | match vCPU count |
| `HUNT_TIER` | `quick` | `trailing-only`, `quick`, `normal`, `wide` |

- `quick` — ~570 slots, ~few hours on 32 cores
- `normal` — ~5,600 slots, longer
- `wide` — ~9,400 slots, longest

## Widen search after miss

SSH in and run:

```bash
cd /opt/distinguished-kangaroo
python3 hunt_ctheory_puzzle135.py --workers 32 --tier normal
```

## Cost note

32 vCPU cloud compute is **much cheaper** than GPU bare metal. Good for CPU-optimized hunt; still needs ~hours per tier with auto step budgets.
