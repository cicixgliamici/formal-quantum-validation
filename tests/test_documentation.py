"""Keep reviewer-facing Markdown navigation valid as the repository evolves."""

from __future__ import annotations

import re
import tomllib
from pathlib import Path
from urllib.parse import unquote

PROJECT_ROOT = Path(__file__).parents[1]
MARKDOWN_LINK = re.compile(r"\[[^]]+]\(([^)]+)\)")


def _markdown_files() -> list[Path]:
    """Return committed reviewer-facing Markdown rather than local planning."""

    return [*sorted(PROJECT_ROOT.glob("*.md")), *sorted((PROJECT_ROOT / "docs").glob("*.md"))]


def _local_target(document: Path, raw_target: str) -> Path | None:
    """Resolve local links while leaving network availability outside CI."""

    target = raw_target.strip("<>").split("#", 1)[0]
    if not target or "://" in target:
        return None
    return document.parent / unquote(target)


def test_all_local_markdown_links_resolve() -> None:
    """Prevent documentation refactors from leaving broken repository links."""

    missing = [
        (document.relative_to(PROJECT_ROOT), target)
        for document in _markdown_files()
        for raw_target in MARKDOWN_LINK.findall(document.read_text(encoding="utf-8"))
        if (target := _local_target(document, raw_target)) is not None
        if not target.exists()
    ]
    assert not missing, f"Broken local Markdown links: {missing}"


def _heading_anchors(document: Path) -> set[str]:
    """Follow GitHub's heading slug convention for the headings used here."""

    anchors = set()
    occurrences: dict[str, int] = {}
    for heading in re.findall(r"^#{1,6}\s+(.+)$", document.read_text(encoding="utf-8"), re.M):
        slug = re.sub(r"[^\w\- ]", "", heading.lower()).replace(" ", "-")
        count = occurrences.get(slug, 0)
        anchors.add(f"{slug}-{count}" if count else slug)
        occurrences[slug] = count + 1
    return anchors


def test_local_markdown_heading_links_resolve() -> None:
    """File existence alone cannot detect stale section links after editing."""

    for document in _markdown_files():
        for raw_target in MARKDOWN_LINK.findall(document.read_text(encoding="utf-8")):
            if "://" in raw_target or "#" not in raw_target:
                continue
            filename, anchor = raw_target.split("#", 1)
            target = document.parent / unquote(filename) if filename else document
            if target.suffix == ".md":
                assert unquote(anchor) in _heading_anchors(target), (document, raw_target)


def test_evidence_map_names_existing_theorem_declarations() -> None:
    """Catch renamed or misspelled theorem references in the scientific inventory."""

    document = PROJECT_ROOT / "docs/EVIDENCE_MAP.md"
    references = re.findall(r"\[`([^`]+)`\]\(([^)]+\.(?:lean|v))\)",
                            document.read_text(encoding="utf-8"))
    assert references, "The evidence map must identify its source theorems."
    for name, filename in references:
        source = (document.parent / filename).read_text(encoding="utf-8")
        declaration = rf"\b(?:theorem|lemma|Theorem|Lemma)\s+{re.escape(name)}\b"
        assert re.search(declaration, source), (name, filename)


def test_release_metadata_matches_declared_package() -> None:
    """Guard version/URL drift without pretending that an unreleased tag exists."""

    project = tomllib.loads((PROJECT_ROOT / "pyproject.toml").read_text(encoding="utf-8"))[
        "project"
    ]
    citation = (PROJECT_ROOT / "CITATION.cff").read_text(encoding="utf-8")
    assert f"version: {project['version']}\n" in citation
    assert f'repository-code: "{project["urls"]["Repository"]}"' in citation
    assert (PROJECT_ROOT / project["readme"]).is_file()
    assert "cff-version: 1.2.0\n" in citation
