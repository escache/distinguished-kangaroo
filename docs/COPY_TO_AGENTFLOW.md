# Copy code to escache/agentflow

`escache/distinguished-kangaroo` `main` is the full AgentFlow tree. `escache/agentflow` must
receive a one-time push from a token with **write** access to `agentflow`.

## Fastest (local, ~30 seconds)

```bash
git clone https://github.com/escache/distinguished-kangaroo.git
cd distinguished-kangaroo
gh auth login   # if not already logged in
bash scripts/publish-to-agentflow.sh
```

The script uses `gh auth token` automatically, or `GITHUB_TOKEN` / `AGENTFLOW_SYNC_TOKEN` if set.

## GitHub Actions (no local clone)

1. Create a [classic PAT](https://github.com/settings/tokens) with `repo` scope.
2. Add it as `AGENTFLOW_SYNC_TOKEN` under **distinguished-kangaroo → Settings → Secrets**.
3. Push to `main` or run **Actions → Sync main to agentflow**.

## GitHub Import (browser)

1. Open https://github.com/new/import
2. Source: `https://github.com/escache/distinguished-kangaroo`
3. Owner: `escache`, repository: `agentflow` (overwrite existing empty repo)

## Verify

```bash
git ls-remote https://github.com/escache/agentflow.git main
# should match distinguished-kangaroo main (not 32840f4 initial commit)
```
