"""Upstream owners are looked up side by side; the answer is the same as one at a time."""

import threading

from xpkgindex.build import _upstreams
from xpkgindex.config import SiteConfig
from xpkgindex.data import github
from xpkgindex.models import Identity, Package


def _package(name, repo):
    return Package(identity=Identity.plain("", name), repo=repo)


def test_owners_are_asked_at_the_same_time(tmp_path, monkeypatch):
    both = threading.Barrier(2, timeout=5)          # only passes if two requests overlap

    def fetch(self, url, as_json=True):
        owner, name = url.split("/")[-2:]
        if name == "gone":
            return None
        both.wait()
        return {"full_name": f"{owner}/{name}", "stargazers_count": len(owner),
                "owner": {"login": owner, "html_url": f"https://github.com/{owner}"}}

    monkeypatch.setattr(github.GitHubCache, "_fetch", fetch)
    packages = [_package("a", "https://github.com/one/gone"), _package("b", "https://github.com/one/b"),
                _package("c", "https://github.com/three/c"), _package("d", "https://gitlab.com/four/d")]
    found = _upstreams(packages, github.GitHubCache(str(tmp_path), "cache.json"), SiteConfig())
    assert {k: (v.stars, v.packages) for k, v in found.items()} == {
        "one": (3, ["a", "b"]), "three": (5, ["c"]), "four": (None, ["d"])}
