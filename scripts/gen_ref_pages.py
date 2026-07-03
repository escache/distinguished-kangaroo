"""Generate MkDocs API reference pages from the agentflow package at build time.

Recipe: https://mkdocstrings.github.io/recipes/#automatically-display-docstrings-of-all-your-objects
"""

from __future__ import annotations

from pathlib import Path

import mkdocs_gen_files

nav = mkdocs_gen_files.Nav()

root = Path(__file__).parent.parent
src = root / "agentflow"

for path in sorted(src.rglob("*.py")):
    module_path = path.relative_to(root).with_suffix("")
    doc_path = Path("reference", module_path.with_suffix(".md"))
    parts = tuple(module_path.parts)

    if parts[-1] == "__init__":
        parts = parts[:-1]
        doc_path = doc_path.parent / "index.md"
    else:
        doc_path = Path("reference", module_path.with_suffix(".md"))

    if not parts:
        continue

    ident = ".".join(parts)

    with mkdocs_gen_files.open(doc_path.as_posix(), "w") as fd:
        fd.write(f"::: {ident}\n")

    nav[doc_path.as_posix()] = ident.split(".")[-1]

with mkdocs_gen_files.open("reference/SUMMARY.md", "w") as nav_file:
    nav_file.writelines(nav.build_literate_nav())
