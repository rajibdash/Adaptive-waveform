# Author: Rajib Dash
"""The documentation must stay easy to navigate: no broken links, images or steps."""

import re
from pathlib import Path

import pytest

ROOT = Path(__file__).parents[1]
STEPS = sorted((ROOT / "docs").glob("[0-9][0-9]-*.md"))
PAGES = [ROOT / "README.md", *sorted((ROOT / "docs").glob("*.md"))]


def headings(page):
    """Anchors of all headings, built in the same way as on GitHub."""
    anchors, code = set(), False
    for line in page.read_text(encoding="utf-8").splitlines():
        if line.startswith("```"):
            code = not code
        elif not code and (match := re.match(r"#+ (.*)", line)):
            text = re.sub(r"[`*]", "", match[1]).strip().lower()
            anchors.add(re.sub(r"[^\w\- ]", "", text).replace(" ", "-"))
    return anchors


@pytest.mark.parametrize("page", PAGES, ids=lambda page: page.name)
def test_links_and_images_exist(page):
    for link in re.findall(r"\]\(([^)\s]+)\)", page.read_text(encoding="utf-8")):
        if link.startswith("http"):
            continue
        path, _, anchor = link.partition("#")
        target = (page.parent / path).resolve() if path else page
        assert target.exists(), link
        if anchor:
            assert anchor in headings(target), link


def test_every_step_links_to_its_neighbours_and_the_contents():
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    assert STEPS
    for i, page in enumerate(STEPS):
        lines = page.read_text(encoding="utf-8").strip().splitlines()
        assert f"docs/{page.name}" in readme
        for bar in (lines[0], lines[-1]):
            assert "../README.md#contents" in bar
            if i > 0:
                assert f"]({STEPS[i - 1].name})" in bar
            if i + 1 < len(STEPS):
                assert f"]({STEPS[i + 1].name})" in bar


def test_every_cited_source_is_listed():
    references = (ROOT / "docs" / "references.md").read_text(encoding="utf-8")
    listed = {int(number) for number in re.findall(r"^(\d+)\. ", references, re.M)}
    for page in PAGES:
        text = page.read_text(encoding="utf-8")
        # Only [12] without a link behind it is a citation
        cited = {int(number) for number in re.findall(r"\[(\d+)\](?!\()", text)}
        assert cited <= listed, page.name


def test_only_sinr_is_used():
    for page in PAGES:
        assert not re.search(r"\bSNR\b", page.read_text(encoding="utf-8")), page.name
