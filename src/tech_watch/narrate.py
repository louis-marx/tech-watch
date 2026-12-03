"""Narrate: produce the episode."""

import logging
import subprocess
from collections.abc import Sequence
from pathlib import Path

from google import genai
from google.genai import errors, types

from tech_watch.domain import Article

WRITER_MODEL = "gemini-3.8-flash"
# Lighter model, still served when the writer is overloaded for a long time.
FALLBACK_WRITER_MODEL = "gemini-3.5-flash-lite"
VOICE_MODEL = "gemini-3.8-flash-tts"
# Gemini overload (503) spikes last minutes: retry for about 35 minutes at worst,
# delays doubling from 30 s to 10 min. Without it, the SDK never retries.
RETRY = types.HttpRetryOptions(attempts=8, initial_delay=30, max_delay=600)
# Each host's name, as the dialogue writes it, and the Gemini voice that reads it.
VOICES = {"Camille": "Kore", "Hugo": "Puck"}
logger = logging.getLogger(__name__)
SPEECH_CONFIG = types.GenerateContentConfig(
    response_modalities=["AUDIO"],
    speech_config=types.SpeechConfig(
        multi_speaker_voice_config=types.MultiSpeakerVoiceConfig(
            speaker_voice_configs=[
                types.SpeakerVoiceConfig(
                    speaker=host,
                    voice_config=types.VoiceConfig(
                        prebuilt_voice_config=types.PrebuiltVoiceConfig(
                            voice_name=voice
                        )
                    ),
                )
                for host, voice in VOICES.items()
            ]
        )
    ),
)

# ponytail: one podcast format for everyone, move to the user's configuration
# when a second user wants another tone or language.
DIALOGUE_INSTRUCTIONS = """
You write the script of a daily tech news podcast with two hosts.
Camille explains the news; Hugo is curious, asks the questions a listener would ask
and reacts briefly.
Write in French, in a warm and lively spoken style, even when the titles are in
English; keep product and project names as they are.
Open with a short greeting, group related articles, spend more time on the most
significant ones, move quickly over the rest, and close with a short goodbye.
Aim for three to five minutes of speech.
You only see the titles and sources: say nothing they do not support, and never
invent figures, dates or details.
Output only the dialogue, one line per turn, as "Camille: text" or "Hugo: text",
with no stage directions, headings or markdown.
"""


def narrate(articles: Sequence[Article], episode_file: Path) -> None:
    """Write the audio episode telling the articles."""
    speak(write_dialogue(articles), episode_file)


def write_dialogue(articles: Sequence[Article]) -> str:
    """Return the dialogue between the two hosts telling the articles."""
    titles = "\n".join(f"- {article.title} ({article.source})" for article in articles)
    # The client reads the key from the GEMINI_API_KEY environment variable. It
    # must outlive the call: a discarded client closes its connection first.
    with genai.Client() as client:
        try:
            # A few retries with the SDK's defaults (5 attempts), then fall back.
            response = _write(client, WRITER_MODEL, titles, types.HttpRetryOptions())
        except errors.ServerError:
            logger.warning(
                "%s unavailable, writing with %s", WRITER_MODEL, FALLBACK_WRITER_MODEL
            )
            response = _write(client, FALLBACK_WRITER_MODEL, titles, RETRY)
    dialogue = response.text or ""
    if not dialogue.strip():
        message = "Gemini returned no dialogue"
        raise RuntimeError(message)
    return dialogue


def _write(
    client: genai.Client, model: str, titles: str, retry: types.HttpRetryOptions
) -> types.GenerateContentResponse:
    return client.models.generate_content(
        model=model,
        contents=titles,
        config=types.GenerateContentConfig(
            system_instruction=DIALOGUE_INSTRUCTIONS,
            http_options=types.HttpOptions(retry_options=retry),
        ),
    )


def speak(dialogue: str, audio_file: Path) -> None:
    """Write the dialogue read by the hosts' voices, in the file's audio format."""
    # The text-to-speech models are only served by the v1beta API.
    with genai.Client(
        http_options=types.HttpOptions(api_version="v1beta", retry_options=RETRY)
    ) as client:
        response = client.models.generate_content(
            model=VOICE_MODEL,
            contents=[
                types.Part(
                    text=text, speech_metadata=types.SpeechMetadata(speaker=host)
                )
                for host, text in turns(dialogue)
            ],
            config=SPEECH_CONFIG,
        )
    blob = response.parts[0].inline_data if response.parts is not None else None
    audio = blob.data if blob is not None else None
    if audio is None or len(audio) == 0:
        message = f"{VOICE_MODEL} returned no audio"
        raise RuntimeError(message)
    # ffmpeg reads Gemini's WAV from stdin and picks the output format from the
    # file extension (.m4a, .mp3). S607: found on the PATH, which differs between
    # macOS (Homebrew) and the Raspberry Pi (apt).
    subprocess.run(  # noqa: S603
        ["ffmpeg", "-loglevel", "error", "-y", "-i", "-", str(audio_file)],  # noqa: S607
        input=audio,
        check=True,
    )


def turns(dialogue: str) -> list[tuple[str, str]]:
    """Split the dialogue into (host, text) turns, one per "Host: text" line."""
    result = []
    for line in filter(str.strip, dialogue.splitlines()):
        host, _, text = line.partition(":")
        # Fail loudly: an episode with silent holes is worse than no episode.
        if host.strip() not in VOICES:
            message = f"dialogue line without a known host: {line!r}"
            raise ValueError(message)
        result.append((host.strip(), text.strip()))
    return result
