"""App and tray icons, drawn at runtime so the repo needs no binary assets."""
from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw

from .theme import ACCENT, RECORD


def draw(size: int = 256, recording_red: bool = False) -> Image.Image:
    s = size / 256
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle([8 * s, 8 * s, 248 * s, 248 * s], radius=44 * s, fill="#1f1f1f")
    d.polygon([(248 * s, 184 * s), (248 * s, 248 * s), (184 * s, 248 * s)], fill=ACCENT)
    mic = RECORD if recording_red else ACCENT
    width = max(2, round(14 * s))
    d.rounded_rectangle([100 * s, 52 * s, 156 * s, 152 * s], radius=28 * s, fill=mic)
    d.arc([74 * s, 66 * s, 182 * s, 174 * s], start=18, end=162, fill=mic, width=width)
    d.line([128 * s, 176 * s, 128 * s, 204 * s], fill=mic, width=width)
    return img


def ensure_ico(path: Path) -> Path:
    if not path.exists():
        draw(256).save(path, sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])
    return path
