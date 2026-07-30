# OSINT dashboard

A static, single-page investigation dashboard. You enter a target once and it
generates pre-filled deep links into external OSINT tools, tracks which ones you
have reviewed, and exports a case report.

No build step, no server calls, no dependencies. State lives in `localStorage`
under the key `osint-us-dashboard.v1`.

```bash
python3 -m http.server 8080
# open http://localhost:8080/osint/
```

## Files

| Path | Role |
| --- | --- |
| `osint/index.html` | The dashboard shell |
| `assets/js/tools.js` | `window.OSINT` — entity types, categories, the tool catalogue, workflow steps |
| `assets/js/app.js` | Entity detection, URL token substitution, UI, report export |
| `assets/css/styles.css` | Styling |

Note that the assets live at the repository root, not under `osint/`.
`assets/bip39_english.txt` is unrelated — it belongs to the
[weak-entropy workstream](Weak-Entropy-Research.md).

## How it works

1. Add targets — name, username, email, phone, domain, IP, address. The type is
   detected automatically.
2. Select the active target. The sidebar shows a seven-step workflow: define and
   validate, search engines, resolve the entity, enumerate accounts, social
   footprint, media and geo, record and report.
3. The tool board deep-links into external sites, substituting `{q}`, `{user}`,
   `{phone}` and similar tokens into each tool's URL template.
4. Mark tools as reviewed per target and keep per-target case notes.
5. Copy the report to the clipboard or export it as Markdown. "Clear case" resets;
   a region filter switches between All and US-specific tools.

Because everything is client-side, no query ever leaves the browser except when
you deliberately follow a generated link.

## The NeverCast loader analysis

`osint/` also holds an unrelated reverse-engineering write-up:

| File | Contents |
| --- | --- |
| `osint/NEVERCAST-404-LOADER.md` | Analysis of an obfuscated loader found on a NeverCast `404.html` |
| `osint/nevercast-404-loader.deobfuscated.js` | The annotated deobfuscated source |

Findings recorded there: javascript-obfuscator-style string-array rotation; two
parallel flows where a WebSocket gate is discarded after an 8-second timeout while
an HTTP loader delivers the real payload; ECDH P-256 into HKDF-SHA256 with
`info = "nevercast:frontend-loader:v1"` into AES-256-GCM; and an envelope format
with magic `NCFE`, version 1, IV, tag and ciphertext, retrieved via
`POST /api/v1/session-init` and `GET /api/v1/session-payload-404`.

It landed via the merged branch `cursor/deobfuscate-nevercast-404-loader-3e26`.
