"""Tests für das Lesen der GitHub-Release-Info (ohne echtes Netzwerk)."""

import copy
import http.client
import urllib.error
import urllib.request
from typing import Any

import pytest

from mapcaster.application.updates import UpdateError
from mapcaster.domain.version import Version
from mapcaster.infrastructure import github_releases
from mapcaster.infrastructure.github_releases import API_URL, GitHubReleaseFeed, fetch_json

# Aufbau wie die echte Antwort von /releases/latest (gekürzt).
SAMPLE: dict[str, Any] = {
    "tag_name": "v0.2.0",
    "html_url": "https://github.com/Sawashiroxx/MapCaster/releases/tag/v0.2.0",
    "body": "### Hinzugefügt\n\n- Fog of War",
    "assets": [
        {
            "name": "MapCaster-0.2.0-windows.zip",
            "size": 1234,
            "browser_download_url": "https://github.com/Sawashiroxx/MapCaster/releases/download/v0.2.0/MapCaster-0.2.0-windows.zip",
            "digest": "sha256:" + "ab" * 32,
        }
    ],
}


def _feed(data: Any) -> tuple[GitHubReleaseFeed, list[str]]:
    urls: list[str] = []

    def fetch(url: str) -> Any:
        urls.append(url)
        return data

    return GitHubReleaseFeed(fetch), urls


def test_parses_release() -> None:
    feed, urls = _feed(SAMPLE)

    release = feed.latest()

    assert urls == [API_URL]
    assert release.version == Version(0, 2, 0)
    assert release.download_size == 1234
    assert release.sha256 == "ab" * 32
    assert release.notes.endswith("Fog of War")
    assert release.download_url.endswith("MapCaster-0.2.0-windows.zip")


def _broken(change: Any) -> dict[str, Any]:
    data = copy.deepcopy(SAMPLE)
    change(data)
    return data


@pytest.mark.parametrize(
    "data",
    [
        _broken(lambda d: d["assets"].clear()),  # keine ZIP
        _broken(
            lambda d: d["assets"][0].update(name="MapCaster-0.1.0-windows.zip")
        ),  # falsche Version
        _broken(lambda d: d["assets"][0].pop("digest")),  # keine Prüfsumme
        _broken(lambda d: d["assets"][0].update(digest="md5:abc")),  # falsche Prüfsumme
        _broken(  # fremde Download-Adresse
            lambda d: d["assets"][0].update(browser_download_url="https://evil.example/x.zip")
        ),
        _broken(lambda d: d.update(tag_name="nightly")),  # keine Version
        _broken(lambda d: d.pop("tag_name")),
        "kein Objekt",
    ],
)
def test_untrustworthy_or_broken_answers_are_rejected(data: Any) -> None:
    feed, _urls = _feed(data)

    with pytest.raises(UpdateError):
        feed.latest()


def test_network_error_becomes_update_error(monkeypatch: pytest.MonkeyPatch) -> None:
    def offline(*_args: object, **_kwargs: object) -> None:
        raise urllib.error.URLError("kein Netz")

    monkeypatch.setattr("urllib.request.urlopen", offline)

    with pytest.raises(UpdateError, match="kein Netz"):
        github_releases.fetch_json(API_URL)


def test_fetch_sends_github_api_headers(monkeypatch: pytest.MonkeyPatch) -> None:
    seen: list[Any] = []

    class Response:
        def __enter__(self) -> Response:
            return self

        def __exit__(self, *_args: object) -> None:
            return None

        def read(self) -> bytes:
            return b'{"tag_name": "v1.0.0"}'

    def fake_urlopen(request: Any, timeout: float) -> Response:
        seen.append((request, timeout))
        return Response()

    monkeypatch.setattr("urllib.request.urlopen", fake_urlopen)

    assert github_releases.fetch_json(API_URL) == {"tag_name": "v1.0.0"}
    request, timeout = seen[0]
    assert request.full_url == API_URL
    assert request.get_header("Accept") == "application/vnd.github+json"
    assert request.get_header("X-github-api-version") == "2022-11-28"
    assert timeout == github_releases.TIMEOUT_SECONDS


@pytest.mark.parametrize(
    "error", [ConnectionResetError("weg"), http.client.IncompleteRead(b"x", 10)]
)
def test_connection_lost_while_reading_becomes_update_error(
    monkeypatch: pytest.MonkeyPatch, error: Exception
) -> None:
    class Response:
        def __enter__(self) -> Response:
            return self

        def __exit__(self, *_args: object) -> None:
            return None

        def read(self) -> bytes:
            raise error

    monkeypatch.setattr(urllib.request, "urlopen", lambda *_a, **_k: Response())

    with pytest.raises(UpdateError):
        fetch_json("https://example.invalid/")
