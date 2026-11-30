"""Tests für die Update-Prüfung."""

import pytest

from mapcaster.application.updates import ReleaseInfo, UpdateError, find_update
from mapcaster.domain.version import Version


def _release(version: str) -> ReleaseInfo:
    return ReleaseInfo(
        version=Version.parse(version),
        page_url="https://example.invalid/release",
        notes="Neu: Fog of War",
        download_url="https://example.invalid/x.zip",
        download_size=10,
        sha256="a" * 64,
    )


class FakeFeed:
    def __init__(self, release: ReleaseInfo | None = None, *, fail: bool = False) -> None:
        self.release = release
        self.fail = fail
        self.calls = 0

    def latest(self) -> ReleaseInfo:
        self.calls += 1
        if self.fail or self.release is None:
            msg = "offline"
            raise UpdateError(msg)
        return self.release


def test_newer_release_is_returned() -> None:
    release = _release("0.2.0")

    assert find_update(FakeFeed(release), "0.1.0") is release


@pytest.mark.parametrize("latest", ["0.1.0", "0.0.9"])
def test_same_or_older_release_is_no_update(latest: str) -> None:
    assert find_update(FakeFeed(_release(latest)), "0.1.0") is None


def test_development_version_never_checks() -> None:
    feed = FakeFeed(_release("9.9.9"))

    assert find_update(feed, "0.2.0.dev0") is None
    assert feed.calls == 0


def test_feed_error_is_passed_on() -> None:
    with pytest.raises(UpdateError, match="offline"):
        find_update(FakeFeed(fail=True), "0.1.0")
