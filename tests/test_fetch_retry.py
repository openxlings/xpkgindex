"""One dropped connection must not cost a build the rest of its upstream data."""

import io
import urllib.error
import urllib.request
from email.message import Message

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


def _refusing(tmp_path, monkeypatch, refusals, headers):
    """A server that answers 429/403 to the first `refusals` requests of api.github.com."""
    calls, slept = [], []

    def urlopen(request, timeout):
        calls.append(request.full_url)
        if "api.github.com" in request.full_url and len(calls) <= refusals:
            message = Message()
            for key, value in headers.items():
                message[key] = value
            raise urllib.error.HTTPError(request.full_url, 429, "slow down", message, None)
        return io.BytesIO(b"text")

    monkeypatch.setattr(urllib.request, "urlopen", urlopen)
    monkeypatch.setattr(github.time, "sleep", slept.append)
    return github.GitHubCache(str(tmp_path), "cache.json"), calls, slept


def test_a_burst_limit_is_waited_out(tmp_path, monkeypatch):
    cache, calls, slept = _refusing(tmp_path, monkeypatch, 1, {"Retry-After": "7"})
    assert cache.get_text("https://api.github.com/a") == "text"
    assert len(calls) == 2 and 6 < slept[0] <= 7 and not cache.warnings


def test_a_spent_allowance_silences_that_host_only(tmp_path, monkeypatch):
    cache, calls, slept = _refusing(tmp_path, monkeypatch, 99, {"x-ratelimit-remaining": "0"})
    assert cache.get_text("https://api.github.com/a") is None
    assert cache.get_text("https://api.github.com/b") is None
    assert cache.get_text("https://raw.githubusercontent.com/c") == "text"
    assert len(calls) == 2 and not slept and len(cache.warnings) == 1
