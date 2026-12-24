"""An index keeps old packages; the site says which not to adopt, and what carries them on."""

import json
import os

import pytest

from conftest import commit, init_repo, write_config, write_descriptor
from xpkgindex.build import BuildError, build
from xpkgindex.render import render


def _field(path, line):
    with open(path, encoding="utf-8") as f:
        text = f.read()
    with open(path, "w", encoding="utf-8") as f:
        f.write(text.replace("    spec ", f"    {line},\n    spec ", 1))


@pytest.fixture
def index(tmp_path):
    root = str(tmp_path / "index")
    os.makedirs(root)
    init_repo(root)
    write_config(root, languages=["en", "zh"])
    write_descriptor(root, "alpha", "new")
    _field(write_descriptor(root, "alpha", "old"), 'successor = "new"')
    _field(write_descriptor(root, "alpha", "idle"), 'status = "deprecated"')
    commit(root, "three", date="2026-01-01")
    return root


def test_the_pages_say_what_is_retired_and_where_it_went(index, tmp_path):
    site, config = build(index, offline=True)
    by_name = {p.name: p for p in site.packages}
    assert [by_name[n].retired for n in ("new", "old", "idle")] == [False, True, True]
    assert by_name["old"].successor_slug == by_name["new"].slug
    out = str(tmp_path / "site")
    render(site, config, out)

    def page(*parts):
        with open(os.path.join(out, *parts), encoding="utf-8") as f:
            return f.read()

    old = page("packages", "old", "index.html")
    assert "moved to new" in old and f'packages/{by_name["new"].slug}' in old
    assert "unmaintained" in page("packages", "idle", "index.html")
    assert "badge-retired" not in page("packages", "new", "index.html")
    assert "已转到 new" in page("zh", "packages", "old", "index.html")
    data = {p["name"]: p for p in json.loads(page("index.json"))["packages"]}
    assert data["old"]["successor"] == "new"


def test_a_successor_that_names_nothing_is_reported(index):
    _field(write_descriptor(index, "alpha", "lost"), 'successor = "nowhere"')
    commit(index, "a typo", date="2026-02-01")
    site, _ = build(index, offline=True)
    assert any("successor 'nowhere'" in w for w in site.warnings)
