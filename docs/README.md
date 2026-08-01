# AgentFlow documentation

This directory contains **source pages** for the documentation site. The published
site is **generated** with open-source tooling — not hand-maintained HTML.

## Generator stack

| Tool | Role |
| --- | --- |
| [MkDocs](https://www.mkdocs.org/) | Static site generator |
| [Material for MkDocs](https://squidfunk.github.io/mkdocs-material/) | Professional theme, search, navigation |
| [mkdocstrings](https://mkdocstrings.github.io/) | Auto API docs from Python source via Griffe |
| [mkdocs-gen-files](https://github.com/oprypin/mkdocs-gen-files) | Generate API pages at build time |
| [mkdocs-literate-nav](https://github.com/oprypin/mkdocs-literate-nav) | Auto navigation for API tree |
| [mkdocs-section-index](https://github.com/oprypin/mkdocs-section-index) | Section landing pages for packages |

Configuration: [`mkdocs.yml`](../mkdocs.yml) at project root.

API reference pages under `reference/` are **not committed** — they are created by
[`scripts/gen_ref_pages.py`](../scripts/gen_ref_pages.py) on every `mkdocs build`.

## Build locally

```bash
pip install -e ".[docs]"
mkdocs build          # writes site/
mkdocs serve          # http://127.0.0.1:8000
```

Or:

```bash
make docs
make docs-serve
```

## Page map

| File | Audience |
| --- | --- |
| `index.md` | Landing page |
| `NEW_USER.md` | First-run onboarding |
| `TECHNICAL_GUIDE.md` | Full system reference |
| `FRAMEWORK.md` | Positioning and differentiation |
| `LANGUAGE.md` | `.af` language specification |
| `LIFE_FRAMEWORK.md` | Life maps and operational adapters |
| `CLI.md` | CLI command book |

## API reference (auto-generated)

Every Python module under `agentflow/` is documented automatically:

- Module docstrings → overview
- Classes, functions, methods → signatures and docstrings
- Source code → collapsible view (mkdocstrings `show_source`)

To improve API docs, add **Google-style docstrings** to Python modules; rebuild with `mkdocs build`.

## Contributing

1. Edit narrative pages in `docs/`.
2. Edit code docstrings for API changes.
3. Run `mkdocs build` and fix any warnings.
4. Do not commit `site/` (gitignored).
