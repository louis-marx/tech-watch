"""Check how the dialogue is written, split between two voices and spoken."""

import io
import subprocess
import wave
from contextlib import nullcontext
from pathlib import Path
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


def _voice_answers(
    monkeypatch: pytest.MonkeyPatch, parts: list[SimpleNamespace] | None
) -> None:
    """Make Gemini's voice answer with the parts, without network."""
    models = SimpleNamespace(
        generate_content=lambda **_request: SimpleNamespace(parts=parts)
    )
    monkeypatch.setattr(
        narrate.genai,
        "Client",
        lambda **_options: nullcontext(SimpleNamespace(models=models)),
    )


def _audio_part(audio: bytes) -> SimpleNamespace:
    return SimpleNamespace(inline_data=SimpleNamespace(data=audio))


def _silence() -> bytes:
    """Return a tenth of a second of silence, as the WAV that Gemini sends."""
    buffer = io.BytesIO()
    with wave.open(buffer, "wb") as wav:
        wav.setnchannels(1)
        wav.setsampwidth(2)
        wav.setframerate(24000)
        wav.writeframes(bytes(4800))
    return buffer.getvalue()


@pytest.mark.parametrize(
    "parts", [None, [SimpleNamespace(inline_data=None)], [_audio_part(b"")]]
)
def test_speak_refuses_an_answer_without_audio(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    parts: list[SimpleNamespace] | None,
) -> None:
    _voice_answers(monkeypatch, parts)
    episode = tmp_path / "episode.mp3"

    with pytest.raises(RuntimeError, match="no audio"):
        narrate.speak("Camille: Bonjour !", episode)

    assert not episode.exists()


def test_speak_writes_the_audio_in_the_format_of_the_file(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    _voice_answers(monkeypatch, [_audio_part(_silence())])
    episode = tmp_path / "episode.mp3"

    narrate.speak("Camille: Bonjour !", episode)

    # ID3: how ffmpeg starts an MP3 file.
    assert episode.read_bytes().startswith(b"ID3")


def test_speak_fails_when_ffmpeg_refuses_the_audio(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    _voice_answers(monkeypatch, [_audio_part(b"not audio")])

    with pytest.raises(subprocess.CalledProcessError):
        narrate.speak("Camille: Bonjour !", tmp_path / "episode.mp3")
