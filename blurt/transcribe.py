"""Offline speech-to-text using the speech engine that ships with Windows (System.Speech)."""
from __future__ import annotations

import ctypes
import re
import subprocess
import sys
from pathlib import Path

SCRIPT = Path(__file__).with_name("stt.ps1")
_CREATE_NO_WINDOW = 0x08000000


def system_language() -> str:
    """The user's Windows locale, e.g. "en-US" or "de-DE"."""
    if sys.platform == "win32":
        buf = ctypes.create_unicode_buffer(85)
        if ctypes.windll.kernel32.GetUserDefaultLocaleName(buf, len(buf)):
            return buf.value
    return "en-US"


def transcribe(wav: Path, duration: float, language: str | None = None, timeout: float = 180) -> str:
    """Return the recognised text, or "" if nothing was understood.

    Runs in a separate PowerShell process so the UI never blocks on the speech engine.
    If no recogniser exists for the language, the script falls back to any installed one.
    """
    result = subprocess.run(
        ["powershell", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass",
         "-File", str(SCRIPT), str(wav), language or system_language(), str(int(duration) + 1)],
        capture_output=True, timeout=timeout, creationflags=_CREATE_NO_WINDOW,
    )
    return re.sub(r"\s+", " ", result.stdout.decode("utf-8", "replace")).strip()
