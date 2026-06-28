# agentflow

See `README.md` for the full overview, CLI reference, and library usage. This is a
dependency-free Python 3.10+ agentic harness framework (no third-party runtime deps;
`pytest` is the only dev dependency).

## Cursor Cloud specific instructions

Environment is already prepared by the startup update script (`pip install -e ".[dev]"`),
so you do not need to reinstall. Key non-obvious notes for running/developing here:

- Use `python3`, not `python` — there is no `python` on PATH in this environment.
- The installed `agentflow` console script lands in `~/.local/bin`, which is not on
  PATH. Invoke the CLI as `python3 -m agentflow ...` instead of `agentflow ...`.
- "Lint" in this repo means the **spec linter** (`python3 -m agentflow lint <spec>`),
  which reports cycles/orphans/undefined refs. There is no separate code-style linter
  (ruff/flake8/black) configured.
- Tests: `python3 -m pytest -q` (testpaths is `tests/`).
- `python3 -m agentflow setup` reads `agentflow.toml`, seeds the example runbooks into
  `data/runs.db`, and writes `dashboard.html`. The SQLite store, `dashboard.html`,
  `generated/`, and `data/` are gitignored.
- Dashboard (the runnable web service): `python3 -m agentflow dashboard --serve --port 8000`.
  `agentflow.toml` sets host `0.0.0.0` so the Cursor port-forward on 8000 works. The live
  server re-reads the store on each request, so new runs appear on refresh without a restart.
- Execute a runbook (core action, persisted to the audit trail):
  `python3 -m agentflow runbook examples/deploy_runbook.json --goal "<goal>"`.
