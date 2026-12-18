"""Entry point: `pythonw -m blurt [--hidden]`."""
from __future__ import annotations

import ctypes
import sys
import threading
from ctypes import wintypes

MUTEX_NAME = "Local\\Blurt.SingleInstance"
SHOW_EVENT_NAME = "Local\\Blurt.Show"


def main() -> int:
    if sys.platform != "win32":
        print("Blurt runs on Windows only.", file=sys.stderr)
        return 1

    kernel32 = ctypes.windll.kernel32
    kernel32.CreateEventW.restype = wintypes.HANDLE
    kernel32.OpenEventW.restype = wintypes.HANDLE
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except (AttributeError, OSError):
        pass

    # A second launch (Start menu, desktop shortcut) brings the running instance forward and exits.
    mutex = kernel32.CreateMutexW(None, False, MUTEX_NAME)  # noqa: F841 - held for the process lifetime
    if kernel32.GetLastError() == 183:  # ERROR_ALREADY_EXISTS
        event = kernel32.OpenEventW(0x0002, False, SHOW_EVENT_NAME)  # EVENT_MODIFY_STATE
        if event:
            kernel32.SetEvent(event)
        return 0
    show_event = kernel32.CreateEventW(None, False, False, SHOW_EVENT_NAME)

    from .ui import App

    app = App(start_hidden="--hidden" in sys.argv)

    def wait_for_show_requests() -> None:
        while kernel32.WaitForSingleObject(wintypes.HANDLE(show_event), 0xFFFFFFFF) == 0:
            app.root.after(0, app.show)

    threading.Thread(target=wait_for_show_requests, daemon=True, name="show-requests").start()
    app.run()
    return 0


if __name__ == "__main__":
    sys.exit(main())
