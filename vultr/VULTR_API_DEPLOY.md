# Vultr API — SSH keys + GPU deploy for anchor hunt

API docs: [Vultr API — SSH](https://www.vultr.com/api/#tag/ssh)

## 1. Get API key

1. [Vultr → Settings → API](https://my.vultr.com/settings/#settingsapi)
2. Generate key → `export VULTR_API_KEY="..."`

## 2. Register SSH key (API)

```bash
# List existing keys
curl -s "https://api.vultr.com/v2/ssh-keys" \
  -H "Authorization: Bearer ${VULTR_API_KEY}" | jq .

# Create key (paste your .pub file contents)
curl -s "https://api.vultr.com/v2/ssh-keys" \
  -X POST \
  -H "Authorization: Bearer ${VULTR_API_KEY}" \
  -H "Content-Type: application/json" \
  --data '{
    "name": "distinguished-kangaroo-gpu",
    "ssh_key": "ssh-ed25519 AAAA... you@host"
  }' | jq .
```

Save the returned `"id"` — used as `sshkey_id` when creating instances.

## 3. One-command deploy (script)

```bash
export VULTR_API_KEY="your-key"
# optional: export VULTR_REGION=ewr
# optional: export VULTR_SSH_PUBLIC_KEY_FILE=~/.ssh/id_ed25519.pub

bash vultr/deploy_gpu_anchor_api.sh --list-only   # preview GPU plans + keys
bash vultr/deploy_gpu_anchor_api.sh               # deploy + auto-run anchor hunt
```

On boot the instance:

1. Clones repo (`cursor/organize-repo-files-59db`)
2. Builds RCKangaroo
3. Runs D1-anchor ±40b hunt
4. Writes `/var/log/ctheory/SOLVED.txt` on hit

```bash
ssh root@YOUR_IP
tail -f /var/log/ctheory/bootstrap.log
```

## 4. Manual create instance (curl)

```bash
# Base64 cloud-init (edit password/key in yaml first!)
UD=$(base64 -w0 vultr/userdata-gpu-anchor.yaml)

# List GPU plans
curl -s "https://api.vultr.com/v2/plans?type=vcg" \
  -H "Authorization: Bearer ${VULTR_API_KEY}" | jq '.plans[] | {id, hourly_cost, gpu_brand, locations}'

# Ubuntu 22.04 os_id
curl -s "https://api.vultr.com/v2/os" \
  -H "Authorization: Bearer ${VULTR_API_KEY}" | jq '.os[] | select(.name|contains("Ubuntu 22.04"))'

curl "https://api.vultr.com/v2/instances" \
  -X POST \
  -H "Authorization: Bearer ${VULTR_API_KEY}" \
  -H "Content-Type: application/json" \
  --data "{
    \"region\": \"ewr\",
    \"plan\": \"YOUR_VCG_PLAN_ID\",
    \"os_id\": YOUR_UBUNTU_OS_ID,
    \"label\": \"p135-gpu-anchor\",
    \"hostname\": \"p135-gpu-anchor\",
    \"sshkey_id\": [\"YOUR_SSH_KEY_UUID\"],
    \"user_data\": \"${UD}\",
    \"backups\": \"disabled\"
  }"
```

## 5. Tear down (stop billing)

```bash
bash vultr/deploy_gpu_anchor_api.sh --destroy INSTANCE_UUID
```

Or Vultr console → instance → Destroy.

## Notes

- **Cloud GPU** plans use type `vcg` (A16/A40/L40S etc.) — not bare-metal RTX 4090. Anchor hunt (~2^21 ops) runs in minutes on any of these.
- `user_data` must be **base64-encoded** when using the API ([Vultr cloud-init docs](https://docs.vultr.com/how-to-deploy-a-vultr-server-with-cloudinit-userdata)).
- Edit `vultr/userdata-gpu-anchor.yaml` **before** deploy: set `chpasswd` and/or `ssh_authorized_keys`.
