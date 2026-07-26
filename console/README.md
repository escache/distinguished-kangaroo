# Research Console

Launch from the repository root:

```bash
.venv/bin/python console/server.py --port 8100
```

Open `http://localhost:8100/` (or use the forwarded port). The server binds
`0.0.0.0` for port-forwarding and is intended for local/trusted use; it executes
whitelisted commands only and never invokes a shell.
