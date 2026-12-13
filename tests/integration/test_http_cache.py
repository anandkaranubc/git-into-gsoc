"""The HTTP cache end to end: fresh and stale entries, ETag revalidation, retries, rate limits,
pruning, and the response size cap, against a mocked server."""

from __future__ import annotations

import logging
import os
import time
from collections.abc import Iterator
from datetime import UTC, datetime
from pathlib import Path

import httpx
import pytest
import respx

from git_into_gsoc.config import Settings
from git_into_gsoc.errors import HttpError, NotFoundError, RateLimitError
from git_into_gsoc.http_client import CachedHttpClient

URL = "https://example.test/data.json"
GITHUB = "https://api.github.com/repos/acme/lib"


def _seconds_until(reset_at: datetime | None) -> float:
    assert reset_at is not None
    return (reset_at - datetime.now(UTC)).total_seconds()


def make_client(tmp_path: Path, **overrides: object) -> tuple[CachedHttpClient, list[float]]:
    sleeps: list[float] = []
    overrides.setdefault("http_max_retries", 2)
    settings = Settings(cache_ttl_seconds=3600, **overrides)  # type: ignore[arg-type]
    client = CachedHttpClient(settings, cache_root=tmp_path / "http", sleep=sleeps.append)
    return client, sleeps


@respx.mock
def test_fresh_cache_avoids_second_request(tmp_path: Path) -> None:
    route = respx.get(URL).mock(return_value=httpx.Response(200, json={"ok": True}))
    client, _ = make_client(tmp_path)
    assert client.get_json(URL) == {"ok": True}
    assert client.get_json(URL) == {"ok": True}
    assert route.call_count == 1
    assert client.stats["cache_hits"] == 1
    assert list((tmp_path / "http").glob("*.json"))
    assert not list((tmp_path / "http").glob("*.tmp"))


@respx.mock
def test_stale_entry_revalidates_with_etag(tmp_path: Path) -> None:
    route = respx.get(URL).mock(
        side_effect=[
            httpx.Response(200, json={"v": 1}, headers={"ETag": '"abc"'}),
            httpx.Response(304),
        ]
    )
    client, _ = make_client(tmp_path)
    assert client.get_json(URL, ttl=0) == {"v": 1}
    time.sleep(0.01)
    assert client.get_json(URL, ttl=0) == {"v": 1}
    assert route.calls[1].request.headers["If-None-Match"] == '"abc"'
    assert client.stats["revalidated"] == 1


@respx.mock
def test_compressed_etag_suffix_also_sends_original(tmp_path: Path) -> None:
    route = respx.get(URL).mock(
        side_effect=[
            httpx.Response(200, json={"v": 1}, headers={"ETag": '"abc-ssl-df"'}),
            httpx.Response(304),
        ]
    )
    client, _ = make_client(tmp_path)
    client.get_json(URL, ttl=0)
    time.sleep(0.01)
    client.get_json(URL, ttl=0)
    assert route.calls[1].request.headers["If-None-Match"] == '"abc-ssl-df", "abc-ssl"'


@respx.mock
def test_retries_transient_server_errors(tmp_path: Path) -> None:
    route = respx.get(URL).mock(
        side_effect=[httpx.Response(502), httpx.Response(200, json={"ok": 1})]
    )
    client, sleeps = make_client(tmp_path)
    assert client.get_json(URL, use_cache=False) == {"ok": 1}
    assert route.call_count == 2
    assert sleeps == [0.5]


@respx.mock
def test_rate_limit_raises_with_reset_and_hint(tmp_path: Path) -> None:
    reset = int(time.time()) + 600
    respx.get(GITHUB).mock(
        return_value=httpx.Response(
            403,
            json={"message": "API rate limit exceeded"},
            headers={"x-ratelimit-remaining": "0", "x-ratelimit-reset": str(reset)},
        )
    )
    client, _ = make_client(tmp_path)
    with pytest.raises(RateLimitError) as info:
        client.get_json(GITHUB, use_cache=False)
    assert info.value.reset_at is not None
    assert "gh auth login" in (info.value.hint or "")


@respx.mock
def test_short_retry_after_is_honoured_for_the_configured_apis_only(tmp_path: Path) -> None:
    for url in (GITHUB, URL):
        respx.get(url).mock(
            side_effect=[
                httpx.Response(429, headers={"Retry-After": "3"}),
                httpx.Response(200, json={"ok": True}),
            ]
        )
    client, sleeps = make_client(tmp_path)
    assert client.get_json(GITHUB, use_cache=False) == {"ok": True}
    assert sleeps == [3.0]
    # A stranger's page saying 429 is not waited for: `ideas` follows up to 30 of them.
    with pytest.raises(RateLimitError):
        client.get_json(URL, use_cache=False)
    assert sleeps == [3.0]


@respx.mock
def test_stale_cache_served_when_rate_limited(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, capsys: pytest.CaptureFixture[str]
) -> None:
    respx.get(URL).mock(
        side_effect=[
            httpx.Response(200, json={"cached": True}),
            httpx.Response(403, headers={"x-ratelimit-remaining": "0"}),
        ]
    )
    client, _ = make_client(tmp_path)
    client.get_json(URL, ttl=0)
    time.sleep(0.01)
    caplog.set_level(logging.DEBUG)
    assert client.get_json(URL, ttl=0) == {"cached": True}
    assert client.stats["stale_served"] == 1
    # Serving a recent copy after an error says nothing in the terminal.
    assert not [r for r in caplog.records if r.levelno >= logging.WARNING]
    captured = capsys.readouterr()
    assert "Serving stale cache" not in captured.out + captured.err


@respx.mock
def test_not_found_is_never_masked_by_stale_cache(tmp_path: Path) -> None:
    respx.get(URL).mock(
        side_effect=[httpx.Response(200, json={"x": 1}), httpx.Response(404, json={})]
    )
    client, _ = make_client(tmp_path)
    client.get_json(URL, ttl=0)
    time.sleep(0.01)
    with pytest.raises(NotFoundError):
        client.get_json(URL, ttl=0)


@respx.mock
def test_network_error_after_retries(tmp_path: Path) -> None:
    respx.get(URL).mock(side_effect=httpx.ConnectError("boom"))
    client, sleeps = make_client(tmp_path, http_max_retries=1)
    with pytest.raises(HttpError, match="Network error"):
        client.get_json(URL, use_cache=False)
    assert len(sleeps) == 1


@respx.mock
def test_unauthorized_has_actionable_hint(tmp_path: Path) -> None:
    # Only GitHub's refusal is about the GitHub token; other hosts get their own hint.
    github = "https://api.github.com/repos/a/b"
    respx.get(github).mock(return_value=httpx.Response(401, json={"message": "Bad credentials"}))
    client, _ = make_client(tmp_path)
    with pytest.raises(HttpError) as info:
        client.get_json(github, use_cache=False)
    assert info.value.status_code == 401
    assert "gh auth login" in (info.value.hint or "")


@respx.mock
def test_clear_cache(tmp_path: Path) -> None:
    respx.get(URL).mock(return_value=httpx.Response(200, json={"ok": True}))
    client, _ = make_client(tmp_path)
    client.get_json(URL)
    assert client.cache_size_bytes() > 0
    assert client.clear_cache() == 1
    assert client.cache_size_bytes() == 0


@respx.mock
def test_search_rate_limit_gets_a_search_specific_hint() -> None:
    import pytest

    from git_into_gsoc.errors import RateLimitError

    respx.get("https://api.github.com/search/issues").mock(
        return_value=httpx.Response(
            403,
            headers={"x-ratelimit-remaining": "0", "x-ratelimit-resource": "search"},
            json={"message": "API rate limit exceeded"},
        )
    )
    respx.get("https://api.github.com/repos/a/b").mock(
        return_value=httpx.Response(
            403, headers={"x-ratelimit-remaining": "0"}, json={"message": "rate limit"}
        )
    )
    client = CachedHttpClient()
    with pytest.raises(RateLimitError) as search:
        client.get_json("https://api.github.com/search/issues", params={"q": "x"})
    assert search.value.resource == "search"
    assert "search rate limit" in str(search.value)
    assert "10 requests a minute" in (search.value.hint or "")
    with pytest.raises(RateLimitError) as core:
        client.get_json("https://api.github.com/repos/a/b")
    assert core.value.resource == "core"
    assert "gh auth login" in (core.value.hint or "")


@respx.mock
def test_an_answer_that_is_not_json_is_explained(tmp_path: Path) -> None:
    portal = httpx.Response(200, text="<html>Sign in to the Wi-Fi</html>")
    respx.get(URL).mock(side_effect=[httpx.Response(200, json={"v": 1}), portal, portal])
    client, _ = make_client(tmp_path)
    assert client.get_json(URL, ttl=0) == {"v": 1}
    time.sleep(0.01)
    assert client.get_json(URL, ttl=0) == {"v": 1}  # the recent copy stands in
    with pytest.raises(HttpError, match="not JSON") as failed:
        client.get_json(URL, use_cache=False)
    assert "Wi-Fi" in (failed.value.hint or "")


@respx.mock
def test_a_redirect_loop_is_explained_and_not_retried(tmp_path: Path) -> None:
    respx.get(URL).mock(return_value=httpx.Response(302, headers={"Location": URL}))
    client, sleeps = make_client(tmp_path)
    with pytest.raises(HttpError, match="redirects"):
        client.get_text(URL)
    assert sleeps == []


@respx.mock
def test_a_retry_after_date_without_a_time_zone_counts_as_utc(tmp_path: Path) -> None:
    from datetime import UTC, datetime, timedelta
    from email.utils import format_datetime

    later = datetime.now(UTC).replace(tzinfo=None) + timedelta(minutes=10)
    stamp = format_datetime(later)
    assert stamp.endswith("-0000")
    respx.get(URL).mock(return_value=httpx.Response(429, headers={"Retry-After": stamp}))
    client, _ = make_client(tmp_path)
    with pytest.raises(RateLimitError) as limited:
        client.get_json(URL, use_cache=False)
    assert 500 < _seconds_until(limited.value.reset_at) <= 600


@respx.mock
def test_a_definite_refusal_is_never_masked_by_stale_cache(tmp_path: Path) -> None:
    respx.get(URL).mock(
        side_effect=[httpx.Response(200, json={"state": "open"}), httpx.Response(410, json={})]
    )
    client, _ = make_client(tmp_path)
    client.get_json(URL, ttl=0)
    time.sleep(0.01)
    with pytest.raises(HttpError, match="410"):
        client.get_json(URL, ttl=0)


@respx.mock
def test_a_short_search_limit_is_waited_out(tmp_path: Path) -> None:
    search = "https://api.github.com/search/issues"
    limited = {"x-ratelimit-remaining": "0", "x-ratelimit-reset": str(int(time.time()) + 5)}
    respx.get(search).mock(
        side_effect=[httpx.Response(403, headers=limited), httpx.Response(200, json={"ok": 1})]
    )
    client, sleeps = make_client(tmp_path, search_min_interval_seconds=0)
    assert client.get_json(search, use_cache=False) == {"ok": 1}
    assert len(sleeps) == 1 and 0 < sleeps[0] <= 5


@respx.mock
def test_an_hour_long_limit_is_not_waited_out(tmp_path: Path) -> None:
    limited = {"x-ratelimit-remaining": "0", "x-ratelimit-reset": str(int(time.time()) + 3600)}
    route = respx.get(GITHUB).mock(return_value=httpx.Response(403, headers=limited))
    client, sleeps = make_client(tmp_path)
    with pytest.raises(RateLimitError):
        client.get_json(GITHUB, use_cache=False)
    assert route.call_count == 1 and sleeps == []


@respx.mock
def test_a_limit_on_another_site_names_it_and_does_not_suggest_gh(tmp_path: Path) -> None:
    respx.get(URL).mock(return_value=httpx.Response(429))
    client, _ = make_client(tmp_path)
    with pytest.raises(RateLimitError) as limited:
        client.get_json(URL, use_cache=False)
    assert "example.test" in str(limited.value)
    assert "GitHub" not in str(limited.value)
    assert "gh auth" not in (limited.value.hint or "")


@respx.mock
def test_a_secondary_limit_resets_when_retry_after_says(tmp_path: Path) -> None:
    respx.get(GITHUB).mock(
        return_value=httpx.Response(
            403,
            json={"message": "You have exceeded a secondary rate limit."},
            headers={
                "Retry-After": "60",
                "x-ratelimit-remaining": "4800",
                "x-ratelimit-reset": str(int(time.time()) + 3000),
            },
        )
    )
    client, _ = make_client(tmp_path)
    with pytest.raises(RateLimitError, match="secondary rate limit") as limited:
        client.get_json(GITHUB, headers={"Authorization": "Bearer t"}, use_cache=False)
    assert 50 < _seconds_until(limited.value.reset_at) <= 60


@respx.mock
def test_a_graphql_answer_with_errors_is_not_cached(tmp_path: Path) -> None:
    graphql = "https://example.test/graphql"
    route = respx.post(graphql).mock(
        side_effect=[
            httpx.Response(200, json={"errors": [{"type": "RATE_LIMITED"}]}),
            httpx.Response(200, json={"data": {"ok": True}}),
        ]
    )
    client, _ = make_client(tmp_path)
    client.post_json(graphql, {"query": "q"})
    assert client.post_json(graphql, {"query": "q"}) == {"data": {"ok": True}}
    assert route.call_count == 2


def _aged(path: Path, days: float, size: int = 10) -> Path:
    path.write_bytes(b"x" * size)
    stamp = time.time() - days * 86400
    os.utime(path, (stamp, stamp))
    return path


def _client_for(tmp_path: Path, **overrides: object) -> CachedHttpClient:
    settings = Settings(**overrides)  # type: ignore[arg-type]
    return CachedHttpClient(settings, cache_root=tmp_path / "http")


def test_prune_deletes_entries_not_refreshed_within_the_age_limit(tmp_path: Path) -> None:
    client = _client_for(tmp_path, cache_max_age_days=30)
    root = tmp_path / "http"
    old = _aged(root / "old.json", 31)
    fresh = _aged(root / "fresh.json", 29)
    leftover = _aged(root / "write.tmp", 0.1)
    live = _aged(root / "live.tmp", 0.001)
    assert client.prune_cache() == 2
    assert not old.exists() and not leftover.exists()
    assert fresh.exists() and live.exists()


def test_prune_removes_the_oldest_entries_above_the_size_cap(tmp_path: Path) -> None:
    client = _client_for(tmp_path, cache_max_mb=1, cache_max_age_days=0)
    root = tmp_path / "http"
    files = [_aged(root / f"{i}.json", 10 - i, size=600_000) for i in range(3)]
    assert client.prune_cache() == 2
    assert [f.exists() for f in files] == [False, False, True]


def test_zero_turns_both_limits_off(tmp_path: Path) -> None:
    client = _client_for(tmp_path, cache_max_mb=0, cache_max_age_days=0)
    old = _aged(tmp_path / "http" / "old.json", 400, size=2_000_000)
    assert client.prune_cache() == 0 and old.exists()


def test_pruning_runs_on_start_at_most_once_a_day(tmp_path: Path) -> None:
    root = tmp_path / "http"
    root.mkdir()
    first = _aged(root / "first.json", 60)
    _client_for(tmp_path)
    assert not first.exists()
    second = _aged(root / "second.json", 60)
    _client_for(tmp_path)
    assert second.exists(), "pruned twice within a day"
    _aged(root / ".last-pruned", 2)
    _client_for(tmp_path)
    assert not second.exists()


@respx.mock
def test_a_long_running_client_prunes_when_it_writes(tmp_path: Path) -> None:
    client = _client_for(tmp_path)
    root = tmp_path / "http"
    old = _aged(root / "old.json", 60)
    _aged(root / ".last-pruned", 2)  # the start-up prune was a day ago or more
    respx.get(URL).mock(return_value=httpx.Response(200, json={"ok": True}))
    client.get_json(URL)
    assert not old.exists()


def test_a_response_larger_than_the_cap_is_refused(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    import git_into_gsoc.http_client as http_module

    monkeypatch.setattr(http_module, "MAX_RESPONSE_BYTES", 1000)
    client, _ = make_client(tmp_path)
    with respx.mock:
        respx.get(URL).mock(return_value=httpx.Response(200, content=b"x" * 5000))
        with pytest.raises(HttpError, match="larger than"):
            client.get_text(URL)
        respx.get(URL).mock(return_value=httpx.Response(200, json={"ok": True}))
        assert client.get_json(URL) == {"ok": True}


def test_a_small_compressed_bomb_is_counted_after_decompression(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    import gzip

    import git_into_gsoc.http_client as http_module

    monkeypatch.setattr(http_module, "MAX_RESPONSE_BYTES", 100_000)
    bomb = gzip.compress(b"\0" * 5_000_000)  # about 5 KB on the wire
    client, _ = make_client(tmp_path)
    with respx.mock:
        respx.get(URL).mock(
            return_value=httpx.Response(
                200, stream=httpx.ByteStream(bomb), headers={"Content-Encoding": "gzip"}
            )
        )
        with pytest.raises(HttpError, match="larger than"):
            client.get_text(URL)


def test_compressed_responses_still_decode(tmp_path: Path) -> None:
    import gzip

    client, _ = make_client(tmp_path)
    with respx.mock:
        respx.get(URL).mock(
            return_value=httpx.Response(
                200,
                stream=httpx.ByteStream(gzip.compress(b'{"ok": true}')),
                headers={"Content-Encoding": "gzip", "Content-Type": "application/json"},
            )
        )
        assert client.get_json(URL) == {"ok": True}
        respx.get(URL).mock(
            return_value=httpx.Response(
                200, stream=httpx.ByteStream(b"not gzip"), headers={"Content-Encoding": "gzip"}
            )
        )
        with pytest.raises(HttpError, match="decompressed"):
            client.get_text(URL, use_cache=False)


def test_a_server_that_drips_its_answer_is_cut_off(tmp_path: Path) -> None:
    now = [0.0]

    def drip() -> Iterator[bytes]:
        for _ in range(1000):
            now[0] += 1  # each byte arrives well inside the 30-second read timeout
            yield b" "

    client = CachedHttpClient(
        Settings(http_max_retries=0, http_timeout_seconds=30),
        cache_root=tmp_path / "http",
        transport=httpx.MockTransport(lambda request: httpx.Response(200, content=drip())),
        clock=lambda: now[0],
    )
    with pytest.raises(HttpError, match="took longer than"):
        client.get_text(URL, use_cache=False)
    assert now[0] < 1000


def test_a_redirect_body_is_never_read_so_it_cannot_dodge_the_cap(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # httpx used to read a 302's whole body before following it, past the size cap.
    import git_into_gsoc.http_client as http_module

    monkeypatch.setattr(http_module, "MAX_RESPONSE_BYTES", 1000)
    read = [0]

    def big() -> Iterator[bytes]:
        for _ in range(50):
            read[0] += 100
            yield b"x" * 100

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/start":
            return httpx.Response(302, headers={"Location": "/final"}, content=big())
        return httpx.Response(200, text="ok")

    client = CachedHttpClient(
        Settings(http_max_retries=0),
        cache_root=tmp_path / "http",
        transport=httpx.MockTransport(handler),
    )
    assert client.get_text("https://example.test/start", use_cache=False) == "ok"
    assert read[0] < 1000  # the 5,000-byte redirect body was not read


def test_a_plain_redirect_is_still_followed(tmp_path: Path) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/start":
            return httpx.Response(302, headers={"Location": "/final"})
        return httpx.Response(200, json={"page": request.url.path})

    client = CachedHttpClient(
        Settings(), cache_root=tmp_path / "http", transport=httpx.MockTransport(handler)
    )
    assert client.get_json("https://example.test/start", use_cache=False) == {"page": "/final"}


@respx.mock
@pytest.mark.parametrize(
    "headers",
    [
        {"Retry-After": "1e20"},
        {"Retry-After": "inf"},
        {"Retry-After": "nan"},
        {"x-ratelimit-reset": "99999999999999999999"},
        {"x-ratelimit-reset": "9999999999999"},
    ],
)
def test_absurd_limit_headers_from_any_host_are_a_friendly_error(
    tmp_path: Path, headers: dict[str, str]
) -> None:
    respx.get(URL).mock(return_value=httpx.Response(429, headers=headers))
    client, sleeps = make_client(tmp_path)
    with pytest.raises(RateLimitError):
        client.get_json(URL, use_cache=False)
    assert sleeps == []


@respx.mock
def test_a_304_without_a_cached_copy_is_not_an_empty_page(tmp_path: Path) -> None:
    respx.get(URL).mock(return_value=httpx.Response(304))
    client, _ = make_client(tmp_path)
    with pytest.raises(HttpError, match="no copy"):
        client.get_text(URL)
    assert client.stats["cache_hits"] == 0


def test_the_configured_gitlab_host_is_patient_too(tmp_path: Path) -> None:
    # The patient set is built from the configured service addresses; GitLab was
    # missing, so a gitlab.com 429 with Retry-After: 3 failed at once (review, 2026-11-01).
    from git_into_gsoc.http_client import _origin

    client = _client_for(tmp_path)
    assert _origin(httpx.URL("https://gitlab.com/api/v4/projects")) in client._trusted_origins


@respx.mock
@pytest.mark.parametrize(
    "reset",
    [
        pytest.param("9" * 400, id="400-digits"),
        pytest.param("9" * 20, id="20-digits"),
        pytest.param("²", id="superscript-two"),
        pytest.param("9" * 5000, id="5000-digits"),
    ],
)
def test_an_absurd_reset_time_with_no_requests_left_is_a_friendly_error(
    tmp_path: Path, reset: str
) -> None:
    # With x-ratelimit-remaining: 0 the reset time is read as the wait. 400 digits and
    # 20 digits raised OverflowError and "²" (a digit, but not a decimal one) raised
    # ValueError, past every friendly-error handler (health audit, 2026-12-09).
    # Bytes, as a server sends them: httpx reads a lone 0xB2 as Latin-1, which is "²".
    headers = {"x-ratelimit-remaining": b"0", "x-ratelimit-reset": reset.encode("latin-1")}
    respx.get(URL).mock(return_value=httpx.Response(429, headers=headers))
    client, sleeps = make_client(tmp_path)
    with pytest.raises(RateLimitError) as raised:
        client.get_json(URL, use_cache=False)
    assert sleeps == []
    if reset != "²":
        assert 6 * 86400 < _seconds_until(raised.value.reset_at) <= 7 * 86400


@respx.mock
def test_a_header_with_a_non_ascii_byte_does_not_stop_the_read(tmp_path: Path) -> None:
    # Any host can send one; the response is rebuilt after the size cap, and its text
    # headers were encoded as ASCII, which raised UnicodeEncodeError.
    headers = {"content-disposition": 'inline; filename="résumé.json"'.encode()}
    respx.get(URL).mock(return_value=httpx.Response(200, json={"ok": True}, headers=headers))
    client, _ = make_client(tmp_path)
    assert client.get_json(URL, use_cache=False) == {"ok": True}


@respx.mock
@pytest.mark.parametrize("header", ["ETag", "Last-Modified"])
def test_a_validator_with_a_non_ascii_byte_is_not_sent_back(tmp_path: Path, header: str) -> None:
    # The validator was cached as it came, and building If-None-Match from it raised
    # UnicodeEncodeError on every later read of that page (review, 2026-12-09).
    answer = httpx.Response(200, json={"ok": True}, headers={header: '"café"'.encode()})
    route = respx.get(URL).mock(return_value=answer)
    client, _ = make_client(tmp_path)
    assert client.get_json(URL, ttl=0) == {"ok": True}
    assert client.get_json(URL, ttl=0) == {"ok": True}
    sent = route.calls.last.request.headers
    assert "if-none-match" not in sent and "if-modified-since" not in sent


@respx.mock
@pytest.mark.parametrize("reset", ["9" * 20, "9" * 400], ids=["20-digits", "400-digits"])
def test_an_absurd_reset_time_on_a_good_github_answer_is_ignored(
    tmp_path: Path, reset: str
) -> None:
    # The quota note reads this header on every api.github.com answer, and a time past
    # what the system clock can hold raised OverflowError there (review, 2026-12-09).
    headers = {"x-ratelimit-limit": "60", "x-ratelimit-remaining": "5", "x-ratelimit-reset": reset}
    respx.get(GITHUB).mock(return_value=httpx.Response(200, json={"ok": True}, headers=headers))
    client, _ = make_client(tmp_path)
    assert client.get_json(GITHUB, use_cache=False) == {"ok": True}
