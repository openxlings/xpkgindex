"""One dropped connection must not cost a build the rest of its upstream data."""

import io
import urllib.error
import urllib.request

from xpkgindex.data import github


def _cache(tmp_path, monkeypatch, failures):
    calls = []

    def urlopen(request, timeout):
        calls.append(request.full_url)
        if len(calls) <= failures:
            raise urllib.error.URLError("EOF occurred in violation of protocol")
        return io.BytesIO(b"text")

    monkeypatch.setattr(urllib.request, "urlopen", urlopen)
    monkeypatch.setattr(github.time, "sleep", lambda seconds: None)
    return github.GitHubCache(str(tmp_path), "cache.json"), calls


def test_a_dropped_connection_is_retried(tmp_path, monkeypatch):
    cache, calls = _cache(tmp_path, monkeypatch, failures=2)
    assert cache.get_text("https://example.invalid/a") == "text"
    assert len(calls) == 3 and not cache.offline and not cache.warnings


def test_a_network_that_stays_down_ends_the_asking(tmp_path, monkeypatch):
    cache, calls = _cache(tmp_path, monkeypatch, failures=99)
    assert cache.get_text("https://example.invalid/a") is None
    assert cache.get_text("https://example.invalid/b") is None
    assert len(calls) == github.ATTEMPTS and cache.offline and len(cache.warnings) == 1
