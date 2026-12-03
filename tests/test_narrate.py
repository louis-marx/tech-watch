"""Check how the dialogue is written and split between the two voices."""

from contextlib import nullcontext
from types import SimpleNamespace

import pytest
from google.genai import errors

from tech_watch import narrate
from tech_watch.domain import Article
from tech_watch.narrate import turns


def test_turns_give_each_line_to_its_host() -> None:
    dialogue = "Camille: Bonjour !\n\nHugo: Il est 10:30.\n"

    assert turns(dialogue) == [("Camille", "Bonjour !"), ("Hugo", "Il est 10:30.")]


def test_turns_refuse_a_line_without_a_known_host() -> None:
    with pytest.raises(ValueError, match="Narrator"):
        turns("Camille: Bonjour !\nNarrator: Musique.")


def test_write_dialogue_falls_back_when_the_writer_is_overloaded(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    models_called: list[str] = []

    def fake_write(_client: None, model: str, *_request: object) -> SimpleNamespace:
        models_called.append(model)
        if model == narrate.WRITER_MODEL:
            raise errors.ServerError(503, {})
        return SimpleNamespace(text="Camille: Bonjour !")

    monkeypatch.setattr(narrate.genai, "Client", nullcontext)
    monkeypatch.setattr(narrate, "_write", fake_write)

    dialogue = narrate.write_dialogue(
        [Article("Source", "Title", "https://example.org")]
    )

    assert dialogue == "Camille: Bonjour !"
    assert models_called == [narrate.WRITER_MODEL, narrate.FALLBACK_WRITER_MODEL]
