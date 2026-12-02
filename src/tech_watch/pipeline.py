"""Chain the bricks: collect, choose, narrate, publish."""

import argparse
import logging
from collections.abc import Sequence
from datetime import datetime
from pathlib import Path

from tech_watch.choose import choose
from tech_watch.collect import collect
from tech_watch.narrate import narrate
from tech_watch.publish import publish


def run(sources: Sequence[str], feed_directory: Path, feed_url: str) -> None:
    """Add today's episode made from the sources to the podcast feed."""
    articles = collect(sources)
    chosen = choose(articles)
    today = datetime.now().astimezone().date()
    narrate(chosen, feed_directory / f"{today.isoformat()}.mp3")
    publish(feed_directory, feed_url)


def main() -> None:
    """Add today's episode made from the sources file to the podcast feed."""
    # INFO shows each Gemini request and retry, with its time, in the run's log.
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(message)s")
    parser = argparse.ArgumentParser(description=main.__doc__)
    parser.add_argument("sources_file", help="one feed address per line")
    parser.add_argument("feed_directory", help="folder of the episodes and feed.xml")
    parser.add_argument("feed_url", help="public address the folder is served at")
    arguments = parser.parse_args()
    sources = Path(arguments.sources_file).read_text(encoding="utf-8").split()
    run(sources, Path(arguments.feed_directory), arguments.feed_url)
