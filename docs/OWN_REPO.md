# AgentFlow standalone repository

AgentFlow lives in **`escache/agentflow`** — separate from `distinguished-kangaroo`.

## Create the repo (one-time, GitHub UI)

1. Open [New repository](https://github.com/organizations/escache/repositories/new) (or [github.com/new](https://github.com/new) for a personal account).
2. **Repository name:** `agentflow`
3. **Visibility:** your choice (private recommended until launch)
4. Leave **README**, **.gitignore**, and **license** unchecked — start empty.
5. Click **Create repository**.

## Publish from this checkout

```bash
bash scripts/publish-agentflow-repo.sh
# or: bash scripts/publish-agentflow-repo.sh https://github.com/YOUR_ORG/agentflow.git
```

This pushes `main` with full history (52 commits) and any tags.

## Import without a local clone (git bundle)

If you only have the bundle from [Releases](https://github.com/escache/distinguished-kangaroo/releases):

```bash
git clone https://github.com/escache/agentflow.git
cd agentflow
git pull /path/to/agentflow-main.bundle main
git push origin main
```

## After migration

Clone the canonical repo:

```bash
git clone https://github.com/escache/agentflow.git
cd agentflow
pip install -e ".[dev]"
```
