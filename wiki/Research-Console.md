# Research Console

A stdlib-only local web UI over the kangaroo / C-Theory / decompose / Shor
whitelist. It does not add a new solver — it is a front door for commands that
already live at the repo root.

```bash
python3 console/server.py --port 8100
# open http://localhost:8100/
```

The server binds `0.0.0.0` for port-forwarding and is for a trusted machine.
Every run is argv from `console/tools.py`; there is no shell interpolation.

## What you get

* **Status** — 160-puzzle board from `data/puzzle_targets.csv`, kangaroo-eligible
  unsolved rows, and the honest hunt board (#140 GPU D1, #71 needs a pubkey,
  Block 1 `w` needs a second equation). Private keys are not included in the
  JSON.
* **Tools** — search, fill, run. Long jobs stream stdout and can be cancelled.
* **Jobs** — in-memory history for that console process.
* **Artifacts** — browse / preview / download files under `output/`.
* **Math** — C-Theory identity atlas and relationship diagrams, live cubic
  tower for any puzzle N, `papers/figures/` gallery, research series 01–27
  (PDF/TeX), and the markdown library (cheat sheet, arithmetic theorems,
  architecture mermaid, manuscript).

Quick actions on the Status tab only prefill a tool (decompose #140, export
kangaroo #140, write the playbook, diagnose #135). Nothing runs until **Run**.

## Files

| Path | Role |
|------|------|
| `console/server.py` | Threading HTTP server |
| `console/tools.py` | Whitelist |
| `console/jobs.py` | Process group runner |
| `console/status.py` | Puzzle board + health |
| `console/index.html`, `app.js`, `style.css` | UI |

See [`console/README.md`](../console/README.md) for the API table.

## Tests

```bash
python3 -m pytest -q tests/test_console.py
```

Those cover argv construction, catalog ids, artifact path traversal, the
status snapshot, a real `python -c` job, cancel, and the HTTP endpoints.
