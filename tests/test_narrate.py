"""Check how the dialogue is split between the two voices."""

import pytest

from tech_watch.narrate import turns


def test_turns_give_each_line_to_its_host() -> None:
    dialogue = "Camille: Bonjour !\n\nHugo: Il est 10:30.\n"

    assert turns(dialogue) == [("Camille", "Bonjour !"), ("Hugo", "Il est 10:30.")]


def test_turns_refuse_a_line_without_a_known_host() -> None:
    with pytest.raises(ValueError, match="Narrator"):
        turns("Camille: Bonjour !\nNarrator: Musique.")
