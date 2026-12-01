# Repository tree (split shards)

Generated trees are split so pull requests usually touch only the shard(s)
matching paths they change. Regenerate with:

```bash
make repo-tree
# or only shards affected by this branch:
python3 scripts/generate_repo_tree.py --changed-from master
```

Generated: `2026-11-30T16:38:21Z`

Totals (committed view): **205** dirs, **1609** files, **387** symlinks across **30** shards.

Excluded from committed shards: `.git`, `.mypy_cache`, `.pytest_cache`, `.ruff_cache`, `.venv`, `__pycache__`, `node_modules`, `organization`, `research-archive`, `research-results`, `venv`.

Open `viewer.html` in a browser for search across shards.

## Shards

| Shard | Files | Dirs | Links | Lines |
|---|---:|---:|---:|---:|
| [`.cursor`](shards/.cursor.tree.txt) | 7 | 1 | 0 | 14 |
| [`.github`](shards/.github.tree.txt) | 2 | 1 | 0 | 9 |
| [`_root-files`](shards/_root-files.tree.txt) | 129 | 0 | 0 | 135 |
| [`assets`](shards/assets.tree.txt) | 4 | 2 | 0 | 12 |
| [`benchmarks`](shards/benchmarks.tree.txt) | 3 | 0 | 0 | 9 |
| [`checks`](shards/checks.tree.txt) | 38 | 7 | 0 | 51 |
| [`client`](shards/client.tree.txt) | 37 | 10 | 0 | 53 |
| [`console`](shards/console.tree.txt) | 19 | 2 | 0 | 27 |
| [`ctheory_sim`](shards/ctheory_sim.tree.txt) | 7 | 0 | 0 | 13 |
| [`cuda`](shards/cuda.tree.txt) | 25 | 5 | 0 | 36 |
| [`data`](shards/data.tree.txt) | 4 | 0 | 1 | 11 |
| [`docs`](shards/docs.tree.txt) | 24 | 2 | 0 | 32 |
| [`examples`](shards/examples.tree.txt) | 26 | 1 | 0 | 33 |
| [`kangaroo_solver`](shards/kangaroo_solver.tree.txt) | 75 | 5 | 0 | 86 |
| [`life`](shards/life.tree.txt) | 16 | 6 | 0 | 28 |
| [`osint`](shards/osint.tree.txt) | 3 | 0 | 0 | 9 |
| [`output`](shards/output.tree.txt) | 0 | 0 | 386 | 392 |
| [`packages`](shards/packages.tree.txt) | 139 | 22 | 0 | 167 |
| [`papers`](shards/papers.tree.txt) | 199 | 11 | 0 | 216 |
| [`research`](shards/research.tree.txt) | 131 | 8 | 0 | 145 |
| [`runpod`](shards/runpod.tree.txt) | 12 | 0 | 0 | 18 |
| [`rust`](shards/rust.tree.txt) | 477 | 119 | 0 | 602 |
| [`scripts`](shards/scripts.tree.txt) | 43 | 0 | 0 | 49 |
| [`server`](shards/server.tree.txt) | 7 | 0 | 0 | 13 |
| [`shor_sim`](shards/shor_sim.tree.txt) | 19 | 0 | 0 | 25 |
| [`solver_data`](shards/solver_data.tree.txt) | 2 | 0 | 0 | 8 |
| [`specs`](shards/specs.tree.txt) | 3 | 0 | 0 | 9 |
| [`tests`](shards/tests.tree.txt) | 97 | 2 | 0 | 105 |
| [`vultr`](shards/vultr.tree.txt) | 27 | 0 | 0 | 33 |
| [`wiki`](shards/wiki.tree.txt) | 34 | 1 | 0 | 41 |
