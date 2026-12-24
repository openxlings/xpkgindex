"""The lines beside the total: they keep their past, a plugin may change what
they count, and each can say what it means."""

import os

import pytest

from conftest import commit, git, init_repo, write_config, write_descriptor, write_plugin
from xpkgindex import charts
from xpkgindex.build import build
from xpkgindex.models import GrowthPoint, GrowthSeries
from xpkgindex.render import render

PLUGIN = """
    from xpkgindex.models import GrowthPoint, GrowthSeries
    from xpkgindex.plugins import Plugin

    class Libraries(Plugin):
        name = "libraries"

        def growth(self, series, history, packages):
            points = [GrowthPoint(date, 10 * len(active))
                      for date, active in history.daily_active]
            return series + [GrowthSeries(
                "libraries", "libraries", points,
                description={"en": "ten per package", "zh": "每个包十个"})]
"""


@pytest.fixture
def moved(tmp_path):
    root = str(tmp_path / "index")
    os.makedirs(root)
    init_repo(root)
    write_config(root)
    write_descriptor(root, "alpha", "one")
    write_descriptor(root, "beta", "two")
    commit(root, "add two", date="2026-01-01")
    os.makedirs(os.path.join(root, "pkgs", "moved"))
    git(root, "mv", "pkgs/t/beta.two.lua", "pkgs/moved/beta.two.lua")
    commit(root, "move one", date="2026-02-01")
    return root


def test_a_moved_descriptor_keeps_its_line(moved):
    write_config(moved, growth={"series": [
        {"label": "beta", "facet": "namespace", "value": "beta",
         "description": "packages of beta"}], "total_description": "everything"})
    site, _ = build(moved, offline=True)
    total, beta = site.growth_series
    assert [p.count for p in beta.points] == [1, 1]
    assert (total.description, beta.description) == ("everything", "packages of beta")


def test_a_plugin_adds_a_line_and_the_page_explains_it(moved, tmp_path):
    write_config(moved, plugins=[write_plugin(moved, PLUGIN)], languages=["en", "zh"])
    site, config = build(moved, offline=True)
    assert [s.key for s in site.growth_series] == ["all", "libraries"]
    out = str(tmp_path / "site")
    render(site, config, out)
    with open(os.path.join(out, "index.html"), encoding="utf-8") as f:
        page = f.read()
    assert "<title>libraries: ten per package</title>" in page
    assert 'title="ten per package"' in page
    assert page.count('class="hit"') == 1      # only a line with something to say
    with open(os.path.join(out, "zh", "index.html"), encoding="utf-8") as f:
        assert 'title="每个包十个"' in f.read()


def test_the_scale_covers_a_line_above_the_total():
    total = GrowthSeries("all", "all", [GrowthPoint("2026-01-01", 3), GrowthPoint("2026-02-01", 4)])
    above = GrowthSeries("x", "x", [GrowthPoint("2026-01-01", 90), GrowthPoint("2026-02-01", 400)])
    chart = charts.growth_chart([total, above])
    assert chart["lines"][1]["last"]["y"] >= 0
    assert int(chart["ticks"][-1]["label"]) >= 400
