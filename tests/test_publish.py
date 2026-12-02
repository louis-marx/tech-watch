"""Check that the feed lists the episodes a podcast app can download."""

from pathlib import Path
from xml.etree import ElementTree

from tech_watch.publish import FEED_FILE, publish


def test_publish_lists_every_episode_newest_first(tmp_path: Path) -> None:
    (tmp_path / "2026-12-01.mp3").write_bytes(b"old")
    (tmp_path / "2026-12-02.mp3").write_bytes(b"new!")

    publish(tmp_path, "https://pi.example.ts.net/")

    feed = ElementTree.parse(tmp_path / FEED_FILE)  # noqa: S314 (our own file)
    enclosures = [
        (item.get("url"), item.get("length")) for item in feed.iter("enclosure")
    ]
    assert enclosures == [
        ("https://pi.example.ts.net/2026-12-02.mp3", "4"),
        ("https://pi.example.ts.net/2026-12-01.mp3", "3"),
    ]
