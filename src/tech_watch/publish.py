"""Publish: list the episodes in a podcast feed."""

from datetime import UTC, datetime
from email.utils import format_datetime
from pathlib import Path
from xml.etree.ElementTree import Element, ElementTree, SubElement

FEED_FILE = "feed.xml"
# ponytail: one show name for everyone, move to the user's configuration when a
# second user wants their own.
SHOW_TITLE = "Veille tech"


def publish(feed_directory: Path, feed_url: str) -> None:
    """Write the feed listing every episode of the directory, newest first.

    Episodes are named after their day (2026-12-02.mp3), and the directory is
    served at feed_url.
    """
    base_url = feed_url.rstrip("/")
    rss = Element("rss", version="2.0")
    channel = SubElement(rss, "channel")
    SubElement(channel, "title").text = SHOW_TITLE
    SubElement(channel, "link").text = base_url
    SubElement(channel, "description").text = "Les flux du jour, racontés à deux voix."
    # ponytail: every episode stays, about 3 MB each; prune the oldest when the
    # Pi's card runs short.
    for episode in sorted(feed_directory.glob("*.mp3"), reverse=True):
        _add_item(channel, episode, f"{base_url}/{episode.name}")
    ElementTree(rss).write(
        feed_directory / FEED_FILE, encoding="utf-8", xml_declaration=True
    )


def _add_item(channel: Element, episode: Path, url: str) -> None:
    item = SubElement(channel, "item")
    SubElement(item, "title").text = f"{SHOW_TITLE} du {episode.stem}"
    SubElement(item, "guid").text = url
    SubElement(item, "pubDate").text = format_datetime(
        datetime.fromtimestamp(episode.stat().st_mtime, UTC)
    )
    SubElement(
        item,
        "enclosure",
        url=url,
        length=str(episode.stat().st_size),
        type="audio/mpeg",
    )
