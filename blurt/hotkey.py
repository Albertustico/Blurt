"""System-wide hotkeys via the Win32 RegisterHotKey API (no keyboard hooks)."""
from __future__ import annotations

import ctypes
import queue
import re
import sys
import threading
from collections.abc import Callable

MODIFIERS = {"ctrl": 0x0002, "alt": 0x0001, "shift": 0x0004, "win": 0x0008}
NAMED_KEYS = {
    "space": 0x20, "enter": 0x0D, "tab": 0x09, "up": 0x26, "down": 0x28, "left": 0x25, "right": 0x27,
    "home": 0x24, "end": 0x23, "pageup": 0x21, "pagedown": 0x22, "insert": 0x2D, "delete": 0x2E,
}
DISPLAY = {"ctrl": "Ctrl", "alt": "Alt", "shift": "Shift", "win": "Win", "space": "Space", "enter": "Enter",
           "pageup": "PgUp", "pagedown": "PgDn"}
_MOD_NOREPEAT = 0x4000
_WM_HOTKEY = 0x0312
_WM_APP = 0x8000


def parse(spec: str) -> tuple[int, int | None]:
    """Turn "ctrl+shift+space" into (modifier flags, virtual-key code)."""
    mods, vk = 0, None
    for part in (p.strip().lower() for p in spec.split("+")):
        if part in MODIFIERS:
            mods |= MODIFIERS[part]
        elif part in NAMED_KEYS:
            vk = NAMED_KEYS[part]
        elif re.fullmatch(r"f(?:[1-9]|1\d|2[0-4])", part):
            vk = 0x6F + int(part[1:])
        elif len(part) == 1 and part.isascii() and part.isalnum():
            vk = ord(part.upper())
    return mods, vk


def display(spec: str) -> str:
    return "+".join(DISPLAY.get(p, p.upper()) for p in spec.lower().split("+"))


def is_valid(spec: str) -> bool:
    mods, vk = parse(spec)
    return vk is not None and bin(mods).count("1") >= 1


class HotkeyListener(threading.Thread):
    """Owns one global hotkey. Registration must happen on the thread that pumps its messages."""

    def __init__(self, on_press: Callable[[], None]):
        super().__init__(daemon=True, name="hotkey")
        self.on_press = on_press
        self._requests: queue.Queue = queue.Queue()
        self._ready = threading.Event()
        self._thread_id = 0

    def run(self) -> None:
        if sys.platform != "win32":
            self._ready.set()
            return
        from ctypes import wintypes

        user32, kernel32 = ctypes.windll.user32, ctypes.windll.kernel32
        self._thread_id = kernel32.GetCurrentThreadId()
        msg = wintypes.MSG()
        user32.PeekMessageW(ctypes.byref(msg), None, 0, 0, 0)  # force a message queue
        self._ready.set()
        registered = False
        while user32.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
            if msg.message == _WM_HOTKEY:
                self.on_press()
            elif msg.message == _WM_APP:
                spec, reply = self._requests.get()
                if registered:
                    user32.UnregisterHotKey(None, 1)
                mods, vk = parse(spec)
                registered = vk is not None and bool(user32.RegisterHotKey(None, 1, mods | _MOD_NOREPEAT, vk))
                reply.put(registered)

    def register(self, spec: str) -> bool:
        """Replace the current hotkey. Returns False if another program already owns it."""
        self._ready.wait()
        if not self._thread_id:
            return False
        reply: queue.Queue = queue.Queue()
        self._requests.put((spec, reply))
        ctypes.windll.user32.PostThreadMessageW(self._thread_id, _WM_APP, 0, 0)
        try:
            return reply.get(timeout=3)
        except queue.Empty:
            return False
