"""Integrity checks for the `wiki/` knowledge base.

These guard the two ways the knowledge base rots: a page gets renamed and links
break, or a new branch is pushed and nobody documents it.
"""

from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
WIKI = ROOT / "wiki"

GENERATED_PAGES = {"Unmerged-Work.md", "Branch-Catalog.md"}
CHROME_PAGES = {"_Sidebar.md", "_Footer.md", "README.md"}

# [text](target) where target is not a URL, an anchor-only link, or an image.
LINK_RE = re.compile(r"(?<!!)\[[^\]]*\]\(([^)]+)\)")
HEADING_RE = re.compile(r"^#{1,6}\s+(.*)$", re.MULTILINE)


def heading_slug(heading: str) -> str:
    """Approximate GitHub's anchor generation: drop punctuation, space -> hyphen."""
    slug = heading.strip().lower()
    slug = re.sub(r"[^\w\s-]", "", slug, flags=re.UNICODE)
    return slug.replace(" ", "-")


def anchors_of(page: Path) -> set[str]:
    text = page.read_text(encoding="utf-8")
    return {heading_slug(h) for h in HEADING_RE.findall(text)}


def wiki_pages() -> list[Path]:
    return sorted(WIKI.glob("*.md"))


def internal_links(text: str) -> list[str]:
    links = []
    for target in LINK_RE.findall(text):
        target = target.strip()
        if target.startswith(("http://", "https://", "mailto:", "#")):
            continue
        links.append(target)
    return links


def git(*args: str) -> str:
    return subprocess.run(
        ["git", *args], cwd=ROOT, capture_output=True, text=True, check=True
    ).stdout.strip()


def has_origin_main() -> bool:
    return (
        subprocess.run(
            ["git", "rev-parse", "--verify", "--quiet", "origin/main"],
            cwd=ROOT,
            capture_output=True,
        ).returncode
        == 0
    )


def unmerged_branches() -> list[str]:
    merged = {
        line.strip()[len("origin/") :]
        for line in git("branch", "-r", "--merged", "origin/main").splitlines()
        if line.strip() and "->" not in line
    }
    names = []
    for line in git(
        "for-each-ref", "--format=%(refname:short)", "refs/remotes/origin"
    ).splitlines():
        short = line.strip()
        if not short.startswith("origin/"):
            continue
        name = short[len("origin/") :]
        if name not in merged:
            names.append(name)
    return sorted(names)


def test_home_page_exists():
    assert (WIKI / "Home.md").exists()


def test_every_internal_link_resolves():
    broken: list[str] = []
    for page in wiki_pages():
        for target in internal_links(page.read_text(encoding="utf-8")):
            path_part = target.split("#", 1)[0]
            if not path_part:
                continue
            if not (page.parent / path_part).exists():
                broken.append(f"{page.name} -> {target}")
    assert not broken, "broken wiki links: " + ", ".join(broken)


def test_every_internal_anchor_resolves():
    anchors = {page.name: anchors_of(page) for page in wiki_pages()}
    broken: list[str] = []
    for page in wiki_pages():
        for target in internal_links(page.read_text(encoding="utf-8")):
            if "#" not in target:
                continue
            path_part, anchor = target.split("#", 1)
            name = path_part or page.name
            if name in anchors and anchor not in anchors[name]:
                broken.append(f"{page.name} -> {target}")
    assert not broken, "broken wiki anchors: " + ", ".join(broken)


def test_every_page_is_reachable_from_the_sidebar_or_a_catalogue():
    """No orphan pages: each page is linked from the sidebar or a branch catalogue."""
    linked: set[str] = set()
    for name in ("_Sidebar.md", "Unmerged-Work.md", "Branch-Catalog.md", "Home.md"):
        text = (WIKI / name).read_text(encoding="utf-8")
        linked.update(t.split("#", 1)[0] for t in internal_links(text))

    orphans = [
        page.name
        for page in wiki_pages()
        if page.name not in CHROME_PAGES and page.name not in linked
    ]
    assert not orphans, f"pages not linked from the sidebar or a catalogue: {orphans}"


def test_sidebar_lists_every_hand_written_page():
    sidebar = (WIKI / "_Sidebar.md").read_text(encoding="utf-8")
    listed = {t.split("#", 1)[0] for t in internal_links(sidebar)}
    missing = [
        page.name
        for page in wiki_pages()
        if page.name not in CHROME_PAGES
        and not page.name.startswith("Branch-")
        and page.name not in listed
    ]
    assert not missing, f"pages missing from the sidebar: {missing}"


def test_generated_pages_carry_the_do_not_edit_banner():
    for name in GENERATED_PAGES:
        text = (WIKI / name).read_text(encoding="utf-8")
        assert "scripts/gen_wiki_branch_catalog.py" in text


def test_cached_pull_request_metadata_is_usable():
    payload = json.loads(
        (WIKI / "_data" / "pull_requests.json").read_text(encoding="utf-8")
    )
    assert payload["repo"] == "escache/distinguished-kangaroo"
    prs = payload["pull_requests"]
    assert prs, "no cached pull requests"
    for pr in prs:
        assert {"number", "title", "state", "headRefName", "url"} <= set(pr)


def test_catalogued_branches_and_branch_pages_agree():
    """Every branch in the catalogue has a page, and every page is catalogued.

    Whether the catalogue itself is current is a separate question, answered by
    `scripts/gen_wiki_branch_catalog.py --check` rather than by the test suite —
    the live remote gains branches all the time.
    """
    catalogue = (WIKI / "Unmerged-Work.md").read_text(encoding="utf-8")
    listed = set(re.findall(r"\]\((Branch-[^)#]+)\.md\)", catalogue))
    on_disk = {page.stem for page in WIKI.glob("Branch-*.md")}

    assert not (listed - on_disk), f"catalogued branches without a page: {listed - on_disk}"
    assert not (on_disk - listed), f"branch pages missing from the catalogue: {on_disk - listed}"


@pytest.mark.skipif(
    not has_origin_main(), reason="needs full remote refs (git fetch origin)"
)
def test_no_documented_branch_has_quietly_merged():
    """A page for a branch that has landed is misleading; it should be removed."""
    unmerged = {f"Branch-{name.replace('/', '-')}" for name in unmerged_branches()}
    remotes = {
        line.strip()[len("origin/") :]
        for line in git("branch", "-r").splitlines()
        if line.strip().startswith("origin/")
    }
    stale = [
        page.stem
        for page in WIKI.glob("Branch-*.md")
        # Only judge branches that still exist on the remote.
        if any(page.stem == f"Branch-{r.replace('/', '-')}" for r in remotes)
        and page.stem not in unmerged
    ]
    assert not stale, f"branch pages for branches now merged into main: {stale}"
