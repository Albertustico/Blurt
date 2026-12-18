"""Locations and user settings."""
from __future__ import annotations

import json
import os
from dataclasses import asdict, dataclass
from pathlib import Path


def data_dir() -> Path:
    """Where notes live. Override with the BLURT_HOME environment variable."""
    path = Path(os.environ.get("BLURT_HOME") or Path.home() / "Blurt")
    path.mkdir(parents=True, exist_ok=True)
    return path


def write_json(path: Path, data: object) -> None:
    """Write JSON atomically so a crash never leaves a half-written file."""
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(tmp, path)


def read_json(path: Path, default):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return default


@dataclass
class Settings:
    hotkey: str = "ctrl+shift+space"
    auto_title: bool = True

    @classmethod
    def load(cls) -> Settings:
        raw = read_json(data_dir() / "settings.json", {})
        known = {k: v for k, v in raw.items() if k in cls.__dataclass_fields__}
        return cls(**known)

    def save(self) -> None:
        write_json(data_dir() / "settings.json", asdict(self))
