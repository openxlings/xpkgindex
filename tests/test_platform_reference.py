"""A platform that refers to another holds its versions (xpackage V1).

Versions every platform shares are written once: `macosx = { ref = "linux" }`
names the table the installer reads for macOS. Read as a table of its own, the
reference became a version called `ref` on macOS and Windows, and the shared
versions were listed for Linux alone.
"""

from __future__ import annotations

from xpkgindex.readers.xpkg_lua import read_file

DESCRIPTOR = """\
package = {
    spec = "1", type = "package", namespace = "compat", name = "shared",
    description = "a package whose platforms share one archive",
    xpm = {
        linux = {
            deps = { "xim:make@latest" },
            ["1.0.0"] = { url = "https://example.org/shared-1.0.0.tar.gz", sha256 = "a" },
            ["1.1.0"] = { url = "https://example.org/shared-1.1.0.tar.gz", sha256 = "b" },
        },
        macosx = { ref = "linux", deps = {} },
        windows = { inherits = "macosx", ["1.1.0"] = { url = "https://example.org/shared-1.1.0.zip", sha256 = "c" } },
    },
}
"""


def test_a_referring_platform_holds_the_versions_it_does_not_state(tmp_path):
    path = tmp_path / "shared.lua"
    path.write_text(DESCRIPTOR, encoding="utf-8")
    pkg = read_file(str(path), str(tmp_path))
    assert pkg is not None
    for platform in ("linux", "macosx", "windows"):
        assert pkg.platforms[platform].versions == ["1.1.0", "1.0.0"]
    assert "ref" not in {v.version for v in pkg.versions}
    by_version = {v.version: v for v in pkg.versions}
    assert sorted(by_version["1.0.0"].platforms) == ["linux", "macosx", "windows"]
    # A platform's own `deps`, even empty, is its own: nothing is inherited.
    assert pkg.platforms["linux"].deps == ["xim:make@latest"]
    assert pkg.platforms["macosx"].deps == []
    assert pkg.platforms["windows"].deps == []


def test_a_reference_to_nothing_ends_the_chain(tmp_path):
    path = tmp_path / "broken.lua"
    path.write_text(DESCRIPTOR.replace('macosx = { ref = "linux", deps = {} }', 'macosx = { ref = "linx" }'),
                    encoding="utf-8")
    pkg = read_file(str(path), str(tmp_path))
    assert pkg.platforms["macosx"].versions == []
    assert pkg.platforms["windows"].versions == ["1.1.0"]
