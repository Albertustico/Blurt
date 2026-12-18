"""The window, the recording overlay and the tray icon."""
from __future__ import annotations

import ctypes
import math
import os
import threading
import tkinter as tk
import winsound
from datetime import datetime

import pystray

from . import hotkey, icons
from . import theme as t
from .audio import SAMPLE_RATE, Recorder, write_wav
from .config import Settings, data_dir
from .store import Note, NoteStore
from .titles import make_title
from .transcribe import transcribe

MIN_SECONDS = 0.4
FRAME_MS = 50


def fmt_duration(seconds: float) -> str:
    seconds = int(round(seconds))
    return f"{seconds // 60}:{seconds % 60:02d}"


def fmt_date(ts: float) -> str:
    return datetime.fromtimestamp(ts).strftime("%b %d, %H:%M")


class Button(tk.Label):
    """Flat label-button; ttk buttons ignore dark colours on Windows."""

    def __init__(self, parent, text, command, primary=True):
        bg, fg = (t.ACCENT, t.BG) if primary else (parent["bg"], t.TEXT)
        super().__init__(parent, text=text, bg=bg, fg=fg, font=(t.FONT, 10, "bold"), padx=14, pady=7,
                         cursor="hand2", highlightthickness=0 if primary else 1, highlightbackground=t.MUTED)
        self.bind("<Button-1>", lambda _e: command())


class App:
    def __init__(self, start_hidden: bool = False):
        self.settings = Settings.load()
        self.store = NoteStore()
        self.recorder = Recorder()
        self.from_hotkey = False
        self.playing: str | None = None
        self.capturing = False
        self.levels: list[float] = []
        self._toast_job = None

        self.root = tk.Tk()
        self.root.title("Blurt")
        self.root.configure(bg=t.BG)
        self.root.geometry("440x620")
        self.root.minsize(340, 380)
        try:
            self.root.iconbitmap(str(icons.ensure_ico(data_dir() / "blurt.ico")))
        except tk.TclError:
            pass
        self.root.protocol("WM_DELETE_WINDOW", self.hide)
        self.root.bind_all("<KeyPress>", self._on_key)

        self._build()
        self.render()
        self._dark_title_bar()

        self.listener = hotkey.HotkeyListener(lambda: self.root.after(0, self.on_hotkey))
        self.listener.start()
        self.apply_hotkey(self.settings.hotkey)

        self.tray = pystray.Icon("Blurt", icons.draw(64, recording_red=True), "Blurt", menu=pystray.Menu(
            pystray.MenuItem("New note", lambda: self.root.after(0, self.on_hotkey), default=True),
            pystray.MenuItem("Show notes", lambda: self.root.after(0, self.show)),
            pystray.MenuItem("Open folder", lambda: os.startfile(self.store.root)),
            pystray.Menu.SEPARATOR,
            pystray.MenuItem("Quit", lambda: self.root.after(0, self.quit)),
        ))
        self.tray.run_detached()

        if start_hidden:
            self.root.withdraw()
        if self.settings.auto_title:
            for note in self.store.notes:
                if note.transcript is None:
                    self.title_in_background(note)

    # ------------------------------------------------------------------ layout
    def _build(self) -> None:
        root = self.root
        header = tk.Frame(root, bg=t.BG)
        header.pack(fill="x", padx=16, pady=(14, 8))
        tk.Label(header, text="Blurt", bg=t.BG, fg=t.TEXT, font=(t.FONT, 17, "bold")).pack(side="left")
        gear = tk.Label(header, text="Settings", bg=t.BG, fg=t.MUTED, font=(t.FONT, 10), cursor="hand2")
        gear.pack(side="right")
        gear.bind("<Button-1>", lambda _e: self.toggle_settings())

        self.settings_panel = panel = tk.Frame(root, bg=t.SURFACE, padx=14, pady=10)
        row = tk.Frame(panel, bg=t.SURFACE)
        row.pack(fill="x")
        self.hotkey_label = tk.Label(row, bg=t.SURFACE, fg=t.TEXT, font=(t.FONT, 10), anchor="w")
        self.hotkey_label.pack(side="left", fill="x", expand=True)
        Button(row, "Change", self.capture_hotkey).pack(side="right")
        self.hotkey_status = tk.Label(panel, bg=t.SURFACE, fg=t.MUTED, font=(t.FONT, 9), anchor="w")
        self.hotkey_status.pack(fill="x", pady=(4, 8))
        self.auto_var = tk.BooleanVar(value=self.settings.auto_title)
        tk.Checkbutton(panel, text="Title notes automatically", variable=self.auto_var, command=self._save_auto,
                       bg=t.SURFACE, fg=t.TEXT, selectcolor=t.BG, activebackground=t.SURFACE,
                       activeforeground=t.TEXT, font=(t.FONT, 10), anchor="w").pack(fill="x")
        source = ("Claude writes the title (ANTHROPIC_API_KEY is set)." if os.environ.get("ANTHROPIC_API_KEY")
                  else "Titles come from the first words. Set ANTHROPIC_API_KEY for smarter titles.")
        tk.Label(panel, text=source, bg=t.SURFACE, fg=t.MUTED, font=(t.FONT, 9), anchor="w",
                 justify="left", wraplength=380).pack(fill="x")
        Button(panel, "Open notes folder", lambda: os.startfile(self.store.root)).pack(anchor="w", pady=(10, 0))

        self.new_button = new = tk.Frame(root, bg=t.ACCENT, padx=14, pady=12, cursor="hand2")
        new.pack(fill="x", padx=16, pady=(4, 12))
        dot = tk.Canvas(new, width=40, height=40, bg=t.ACCENT, highlightthickness=0)
        dot.create_oval(2, 2, 38, 38, fill=t.RECORD, outline="")
        self._draw_mic(dot, 20, 20, 0.55)
        dot.pack(side="left")
        text = tk.Frame(new, bg=t.ACCENT)
        text.pack(side="left", padx=12)
        tk.Label(text, text="New note", bg=t.ACCENT, fg=t.BG, font=(t.FONT, 12, "bold"), anchor="w").pack(fill="x")
        self.new_hint = tk.Label(text, bg=t.ACCENT, fg="#4a4220", font=(t.FONT, 9), anchor="w")
        self.new_hint.pack(fill="x")
        for widget in (new, dot, text, *text.winfo_children()):
            widget.bind("<Button-1>", lambda _e: self.start_recording(from_hotkey=False))

        body = tk.Frame(root, bg=t.BG)
        body.pack(fill="both", expand=True, padx=(16, 4), pady=(0, 12))
        self.canvas = tk.Canvas(body, bg=t.BG, highlightthickness=0)
        scrollbar = tk.Scrollbar(body, orient="vertical", command=self.canvas.yview, width=10)
        self.list = tk.Frame(self.canvas, bg=t.BG)
        self.list.bind("<Configure>", lambda _e: self.canvas.configure(scrollregion=self.canvas.bbox("all")))
        window = self.canvas.create_window((0, 0), window=self.list, anchor="nw")
        self.canvas.bind("<Configure>", lambda e: self.canvas.itemconfigure(window, width=e.width))
        self.canvas.configure(yscrollcommand=scrollbar.set)
        self.canvas.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")
        root.bind_all("<MouseWheel>", lambda e: self.canvas.yview_scroll(int(-e.delta / 120), "units"))

        self.overlay = tk.Frame(root, bg=t.OVERLAY)
        center = tk.Frame(self.overlay, bg=t.OVERLAY)
        center.place(relx=0.5, rely=0.5, anchor="center")
        self.pulse = tk.Canvas(center, width=120, height=120, bg=t.OVERLAY, highlightthickness=0)
        self.pulse.pack()
        self.clock = tk.Label(center, text="0:00", bg=t.OVERLAY, fg=t.TEXT, font=(t.FONT, 34, "bold"))
        self.clock.pack(pady=(10, 4))
        self.meter = tk.Canvas(center, width=300, height=50, bg=t.OVERLAY, highlightthickness=0)
        self.meter.pack(pady=6)
        actions = tk.Frame(center, bg=t.OVERLAY)
        actions.pack(pady=10)
        Button(actions, "Save  ⏎", lambda: self.stop_recording(keep=True)).pack(side="left", padx=5)
        discard = Button(actions, "Discard  Esc", lambda: self.stop_recording(keep=False), primary=False)
        discard.pack(side="left", padx=5)
        self.overlay_hint = tk.Label(center, bg=t.OVERLAY, fg=t.MUTED, font=(t.FONT, 9))
        self.overlay_hint.pack()

        self.toast = tk.Label(root, bg=t.ACCENT, fg=t.BG, font=(t.FONT, 10), padx=12, pady=6)
        self._show_hotkey()

    def _dark_title_bar(self) -> None:
        # DWMWA_USE_IMMERSIVE_DARK_MODE; silently ignored on older Windows 10 builds
        self.root.update_idletasks()
        hwnd = ctypes.windll.user32.GetParent(self.root.winfo_id())
        on = ctypes.c_int(1)
        ctypes.windll.dwmapi.DwmSetWindowAttribute(hwnd, 20, ctypes.byref(on), ctypes.sizeof(on))

    @staticmethod
    def _draw_mic(canvas: tk.Canvas, cx: float, cy: float, scale: float) -> None:
        w, h = 12 * scale, 32 * scale
        canvas.create_rectangle(cx - w / 2, cy - h / 2 + w / 2, cx + w / 2, cy + h / 2 - w / 2 - 6 * scale,
                                fill="white", outline="")
        canvas.create_oval(cx - w / 2, cy - h / 2, cx + w / 2, cy - h / 2 + w, fill="white", outline="")
        canvas.create_oval(cx - w / 2, cy + h / 2 - w - 6 * scale, cx + w / 2, cy + h / 2 - 6 * scale,
                           fill="white", outline="")
        canvas.create_line(cx, cy + h / 2 - 6 * scale, cx, cy + h / 2 + 2 * scale, fill="white",
                           width=max(2, int(3 * scale)))

    def toggle_settings(self) -> None:
        if self.settings_panel.winfo_ismapped():
            self.settings_panel.pack_forget()
        else:
            self.settings_panel.pack(fill="x", padx=16, pady=(0, 10), before=self.new_button)

    def _show_hotkey(self) -> None:
        key = hotkey.display(self.settings.hotkey)
        self.hotkey_label.config(text=f"Hotkey: {key}")
        self.new_hint.config(text=f"Anywhere: {key}  ·  Enter to save")
        self.overlay_hint.config(text=f"Press {key} again to save.")

    def flash(self, message: str) -> None:
        self.toast.config(text=message)
        self.toast.place(relx=0.5, rely=1.0, y=-14, anchor="s")
        self.toast.lift()
        if self._toast_job:
            self.root.after_cancel(self._toast_job)
        self._toast_job = self.root.after(2800, self.toast.place_forget)

    # ------------------------------------------------------------------- notes
    def render(self) -> None:
        for child in self.list.winfo_children():
            child.destroy()
        notes = self.store.sorted()
        if not notes:
            tk.Label(self.list, text="No notes yet.\nPress the hotkey and start talking.",
                     bg=t.BG, fg=t.MUTED, font=(t.FONT, 10), justify="center").pack(pady=30)
            return
        for i, note in enumerate(notes):
            self._card(note, t.NOTE_STRIPES[i % len(t.NOTE_STRIPES)])

    def _card(self, note: Note, stripe: str) -> None:
        outer = tk.Frame(self.list, bg=stripe)
        outer.pack(fill="x", pady=(0, 10), padx=(0, 8))
        card = tk.Frame(outer, bg=t.SURFACE, padx=10, pady=8)
        card.pack(fill="x", pady=(3, 0))
        card.columnconfigure(1, weight=1)

        play = tk.Canvas(card, width=40, height=40, bg=t.SURFACE, highlightthickness=0, cursor="hand2")
        play.create_oval(1, 1, 39, 39, fill=t.ACCENT, outline="")
        if self.playing == note.id:
            play.create_rectangle(14, 12, 18, 28, fill=t.BG, outline="")
            play.create_rectangle(22, 12, 26, 28, fill=t.BG, outline="")
        else:
            play.create_polygon(16, 11, 16, 29, 29, 20, fill=t.BG, outline="")
        play.grid(row=0, column=0, rowspan=2, sticky="n", padx=(0, 10))
        play.bind("<Button-1>", lambda _e: self.toggle_playback(note))

        title = tk.Entry(card, bg=t.SURFACE, fg=t.TEXT, insertbackground=t.TEXT, relief="flat",
                         font=(t.FONT, 11, "bold"), highlightthickness=0)
        title.insert(0, note.title)
        title.grid(row=0, column=1, sticky="ew")

        def commit(_e=None):
            if title.get().strip() != note.title:
                self.store.set_title(note, title.get(), by_user=True)
        title.bind("<Return>", lambda e: (commit(), self.root.focus_set(), "break")[-1])
        title.bind("<FocusOut>", commit)

        meta = f"{fmt_date(note.created)} · {fmt_duration(note.duration)}"
        tk.Label(card, text=meta + ("   transcribing…" if note.busy else ""), bg=t.SURFACE,
                 fg=t.ACCENT if note.busy else t.MUTED, font=(t.FONT, 9), anchor="w").grid(row=1, column=1, sticky="ew")

        delete = tk.Label(card, text="✕", bg=t.SURFACE, fg=t.MUTED, font=(t.FONT, 12), cursor="hand2", padx=8)
        delete.grid(row=0, column=2, rowspan=2, sticky="n")
        delete.bind("<Button-1>", lambda _e: self.delete(note))

        if note.transcript:
            snippet = note.transcript if len(note.transcript) <= 180 else note.transcript[:180] + "…"
            tk.Label(card, text=snippet, bg=t.SURFACE, fg=t.MUTED, font=(t.FONT, 9), anchor="w",
                     justify="left", wraplength=320).grid(row=2, column=1, columnspan=2, sticky="ew", pady=(4, 0))

    def toggle_playback(self, note: Note) -> None:
        winsound.PlaySound(None, 0)
        if self.playing == note.id:
            self.playing = None
        else:
            self.playing = note.id
            winsound.PlaySound(str(self.store.path(note)), winsound.SND_FILENAME | winsound.SND_ASYNC)
            self.root.after(int(note.duration * 1000) + 300, lambda: self._playback_ended(note.id))
        self.render()

    def _playback_ended(self, note_id: str) -> None:
        if self.playing == note_id:
            self.playing = None
            self.render()

    def delete(self, note: Note) -> None:
        if self.playing == note.id:
            winsound.PlaySound(None, 0)
            self.playing = None
        self.store.delete(note)
        self.render()
        self.flash("Moved to the .trash folder")

    def title_in_background(self, note: Note) -> None:
        note.busy = True
        self.render()

        def work():
            try:
                text = transcribe(self.store.path(note), note.duration)
            except Exception:  # speech engine missing, timeout, …: keep the note, skip the title
                text = ""
            title = make_title(text) if text else ""
            self.root.after(0, lambda: self._apply_title(note, text, title))

        threading.Thread(target=work, daemon=True, name="transcribe").start()

    def _apply_title(self, note: Note, transcript: str, title: str) -> None:
        note.busy = False
        note.transcript = transcript
        if title and not note.user_titled and note in self.store.notes:
            self.store.set_title(note, title, by_user=False)
        else:
            self.store.save()
        self.render()

    # --------------------------------------------------------------- recording
    def on_hotkey(self) -> None:
        if self.recorder.active:
            self.stop_recording(keep=True)
        else:
            self.show()
            self.start_recording(from_hotkey=True)

    def start_recording(self, from_hotkey: bool) -> None:
        if self.recorder.active:
            return
        winsound.PlaySound(None, 0)
        self.playing = None
        try:
            self.recorder.start()
        except Exception as error:
            self.show()
            self.flash(f"Microphone unavailable: {error}"[:90])
            return
        self.from_hotkey = from_hotkey
        self.overlay.place(relx=0, rely=0, relwidth=1, relheight=1)
        self.overlay.lift()
        self.root.focus_force()
        self._animate()

    def _animate(self) -> None:
        if not self.recorder.active:
            return
        elapsed = self.recorder.elapsed
        self.clock.config(text=fmt_duration(elapsed))

        p = self.pulse
        p.delete("all")
        r = 40 + 10 * (0.5 + 0.5 * math.sin(elapsed * 4.5))
        p.create_oval(60 - r, 60 - r, 60 + r, 60 + r, fill="#3a1416", outline="")
        p.create_oval(26, 26, 94, 94, fill=t.RECORD, outline="")
        self._draw_mic(p, 60, 60, 1.0)

        self.levels = (self.levels + [self.recorder.level])[-30:]
        m = self.meter
        m.delete("all")
        for i, level in enumerate(self.levels):
            h = max(3.0, level * 50)
            m.create_rectangle(i * 10 + 2, 25 - h / 2, i * 10 + 8, 25 + h / 2, fill=t.TEXT, outline="")
        self.root.after(FRAME_MS, self._animate)

    def stop_recording(self, keep: bool) -> None:
        if not self.recorder.active:
            return
        samples = self.recorder.stop()
        self.levels = []
        self.overlay.place_forget()
        if keep and samples is not None and len(samples) / SAMPLE_RATE >= MIN_SECONDS:
            note = self.store.new(duration=len(samples) / SAMPLE_RATE)
            write_wav(self.store.path(note), samples)
            self.store.save()
            self.render()
            self.flash(f"Saved · {fmt_duration(note.duration)}")
            if self.settings.auto_title:
                self.title_in_background(note)
        elif keep:
            self.flash("Too short, nothing saved")
        if self.from_hotkey:
            self.root.after(150, self.root.withdraw)

    # ------------------------------------------------------------------ window
    def show(self) -> None:
        self.root.deiconify()
        self.root.attributes("-topmost", True)
        self.root.lift()
        hwnd = ctypes.windll.user32.GetParent(self.root.winfo_id())
        ctypes.windll.user32.ShowWindow(hwnd, 9)  # SW_RESTORE
        ctypes.windll.user32.SetForegroundWindow(hwnd)
        self.root.focus_force()
        self.root.after(300, lambda: self.root.attributes("-topmost", False))

    def hide(self) -> None:
        self.stop_recording(keep=False)
        self.root.withdraw()

    def quit(self) -> None:
        self.recorder.stop()
        self.tray.stop()
        self.root.destroy()

    # -------------------------------------------------------------------- keys
    def _on_key(self, event):
        if self.capturing:
            return self._capture_key(event)
        if self.recorder.active:
            if event.keysym in ("Return", "KP_Enter"):
                self.stop_recording(keep=True)
                return "break"
            if event.keysym == "Escape":
                self.stop_recording(keep=False)
                return "break"
        return None

    def capture_hotkey(self) -> None:
        self.capturing = True
        self.hotkey_label.config(text="Press the new combination… (Esc cancels)")

    def _capture_key(self, event):
        key = event.keysym.lower()
        if key.split("_")[0] in ("control", "shift", "alt", "win", "super"):
            return "break"
        if key == "escape":
            self.capturing = False
            self._show_hotkey()
            return "break"
        mods = [name for name, bit in (("ctrl", 0x4), ("alt", 0x20000), ("shift", 0x1)) if event.state & bit]
        key = {"return": "enter", "prior": "pageup", "next": "pagedown"}.get(key, key)
        spec = "+".join(mods + [key])
        if len(mods) < 2 or not hotkey.is_valid(spec):
            self.hotkey_label.config(text="Use two modifiers plus a key, e.g. Ctrl+Shift+N")
            return "break"
        self.capturing = False
        previous = self.settings.hotkey
        if self.apply_hotkey(spec):
            self.settings.hotkey = spec
            self.settings.save()
        else:
            self.apply_hotkey(previous)
            self.hotkey_status.config(text=f"{hotkey.display(spec)} is taken by another program.")
        self._show_hotkey()
        return "break"

    def apply_hotkey(self, spec: str) -> bool:
        ok = self.listener.register(spec)
        self.hotkey_status.config(text="Active system-wide." if ok else
                                  f"{hotkey.display(spec)} is taken by another program. Pick another one.")
        if not ok and not self.settings_panel.winfo_ismapped():
            self.root.after(300, lambda: (self.show(), self.toggle_settings()))
        return ok

    def _save_auto(self) -> None:
        self.settings.auto_title = bool(self.auto_var.get())
        self.settings.save()

    def run(self) -> None:
        self.root.mainloop()
