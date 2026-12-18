"""Turn a transcript into a short note title."""
from __future__ import annotations

import json
import os
import re
import urllib.error
import urllib.request

# Words people start sentences with that make poor titles (English and German).
FILLERS = {
    "uh", "um", "erm", "hmm", "so", "okay", "ok", "well", "like", "yeah", "and", "right", "alright",
    "äh", "ähm", "öhm", "hm", "also", "ja", "und", "genau", "gut", "na", "ach",
}
MAX_WORDS = 6
MAX_CHARS = 48


def heuristic_title(transcript: str) -> str:
    """First few meaningful words, capitalised. Works offline, instantly."""
    words = transcript.split()
    while words and re.sub(r"\W", "", words[0].lower()) in FILLERS:
        words.pop(0)
    title = " ".join(words[:MAX_WORDS]).rstrip(".,;:!?")
    if len(title) > MAX_CHARS:
        title = title[:MAX_CHARS].rsplit(" ", 1)[0] + "…"
    return title[:1].upper() + title[1:]


PROMPT = (
    "Write a title for this voice note: 2 to 5 words, in the language of the note, no trailing period, "
    "no quotes, like a heading on a sticky note. The transcript comes from speech recognition and may "
    "contain misheard words, so infer what was meant. Reply with the title only.\n\nTranscript:\n"
)


def llm_title(transcript: str, timeout: float = 10) -> str:
    """Ask Claude for a title when ANTHROPIC_API_KEY is set. Returns "" on any failure."""
    key = os.environ.get("ANTHROPIC_API_KEY")
    if not key:
        return ""
    body = {
        "model": os.environ.get("BLURT_MODEL", "claude-haiku-5-5"),
        "max_tokens": 32,
        "messages": [{"role": "user", "content": PROMPT + transcript[:4000]}],
    }
    request = urllib.request.Request(
        "https://api.anthropic.com/v1/messages",
        data=json.dumps(body).encode(),
        headers={"x-api-key": key, "anthropic-version": "2023-06-01", "content-type": "application/json"},
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            payload = json.loads(response.read())
    except (urllib.error.URLError, TimeoutError, ValueError):
        return ""
    text = "".join(block.get("text", "") for block in payload.get("content", []))
    lines = text.strip().splitlines()
    return lines[0].strip().strip("\"'„“”").rstrip(".")[:80] if lines else ""


def make_title(transcript: str) -> str:
    return llm_title(transcript) or heuristic_title(transcript)
