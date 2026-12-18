"""Note storage: one WAV file per note plus a JSON index."""
from __future__ import annotations

import os
import re
import threading
import time
from dataclasses import asdict, dataclass, field
from datetime import datetime
from pathlib import Path

from .config import data_dir, read_json, write_json

_UNSAFE = re.compile(r'[\\/:*?"<>|\x00-\x1f]')


def safe_filename(text: str, limit: int = 60) -> str:
    """Strip characters Windows does not allow in file names."""
    return _UNSAFE.sub("", text).strip().rstrip(".")[:limit].strip()


def default_title(created: float) -> str:
    return datetime.fromtimestamp(created).strftime("%b %d, %Y %H:%M")


@dataclass
class Note:
    id: str
    created: float
    duration: float
    file: str
    title: str = ""
    transcript: str | None = None  # None = not transcribed yet, "" = nothing recognised
    user_titled: bool = False
    busy: bool = field(default=False, compare=False)

    def to_json(self) -> dict:
        data = asdict(self)
        data.pop("busy")
        return data


class NoteStore:
    def __init__(self, root: Path | None = None):
        self.root = root or data_dir()
        self.index = self.root / "notes.json"
        self.trash = self.root / ".trash"
        self._lock = threading.Lock()
        raw = read_json(self.index, [])
        fields = Note.__dataclass_fields__
        self.notes: list[Note] = [
            Note(**{k: v for k, v in item.items() if k in fields})
            for item in raw
            if isinstance(item, dict) and (self.root / item.get("file", "")).exists()
        ]

    def sorted(self) -> list[Note]:
        return sorted(self.notes, key=lambda n: n.created, reverse=True)

    def save(self) -> None:
        with self._lock:
            write_json(self.index, [n.to_json() for n in self.notes])

    def path(self, note: Note) -> Path:
        return self.root / note.file

    def new(self, duration: float) -> Note:
        created = time.time()
        stem = datetime.fromtimestamp(created).strftime("%Y-%m-%d_%H-%M-%S")
        note = Note(id=f"{int(created * 1000)}", created=created, duration=duration,
                    file=f"{stem}.wav", title=default_title(created))
        self.notes.append(note)
        return note

    def set_title(self, note: Note, title: str, by_user: bool) -> None:
        note.title = title.strip() or default_title(note.created)
        note.user_titled = note.user_titled or by_user
        self._rename_file(note)
        self.save()

    def delete(self, note: Note) -> None:
        """Move the audio to .trash instead of deleting it outright."""
        self.notes.remove(note)
        self.trash.mkdir(exist_ok=True)
        try:
            os.replace(self.path(note), self.trash / note.file)
        except OSError:
            pass
        self.save()

    def _rename_file(self, note: Note) -> None:
        stem = datetime.fromtimestamp(note.created).strftime("%Y-%m-%d_%H-%M-%S")
        name = safe_filename(note.title)
        target = f"{stem} {name}.wav" if name and name != default_title(note.created) else f"{stem}.wav"
        if target == note.file:
            return
        try:
            os.replace(self.path(note), self.root / target)
            note.file = target
        except OSError:
            pass
