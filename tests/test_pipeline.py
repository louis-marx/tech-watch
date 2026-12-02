"""Check that the chain runs from end to end, without network nor voice."""

from pathlib import Path

import pytest

from tech_watch import collect, narrate
from tech_watch.pipeline import run


def test_run_speaks_the_dialogue_written_from_the_articles(
    monkeypatch: pytest.MonkeyPatch, rss_feed: bytes, tmp_path: Path
) -> None:
    monkeypatch.setattr(collect, "fetch", lambda _source: rss_feed)
    monkeypatch.setattr(
        narrate,
        "write_dialogue",
        lambda articles: " / ".join(article.title for article in articles),
    )
    spoken: list[str] = []
    monkeypatch.setattr(narrate, "speak", lambda text, _file: spoken.append(text))

    run(["https://example.org/feed"], tmp_path, "https://pi.example.ts.net")

    assert spoken == ["First article / Second article"]
