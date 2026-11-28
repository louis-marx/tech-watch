"""Narrate: produce the episode."""

import subprocess
from collections.abc import Sequence
from pathlib import Path

from google import genai
from google.genai import types

from tech_watch.domain import Article

# ponytail: macOS only, replaced by Gemini text-to-speech for the Raspberry Pi
SAY = "/usr/bin/say"
WRITER_MODEL = "gemini-3.8-flash"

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
    # The client reads the key from the GEMINI_API_KEY environment variable. It
    # must outlive the call: a discarded client closes its connection first.
    with genai.Client() as client:
        response = client.models.generate_content(
            model=WRITER_MODEL,
            contents="\n".join(
                f"- {article.title} ({article.source})" for article in articles
            ),
            config=types.GenerateContentConfig(
                system_instruction=DIALOGUE_INSTRUCTIONS
            ),
        )
    dialogue = response.text or ""
    if not dialogue.strip():
        message = f"{WRITER_MODEL} returned no dialogue"
        raise RuntimeError(message)
    return dialogue


def speak(text: str, audio_file: Path) -> None:
    """Write the text spoken aloud to an AAC audio file."""
    # S603: no shell, and the text goes through stdin, never as an argument.
    subprocess.run(  # noqa: S603
        [SAY, "--data-format=aac", "-o", str(audio_file), "-f", "-"],
        input=text,
        text=True,
        check=True,
    )
