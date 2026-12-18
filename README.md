# Blurt

Voice notes for Windows that stay out of your way.

Press **Ctrl+Shift+Space** from anywhere, say what's on your mind, hit **Enter**. The window disappears and the note is saved. That's it.

I wanted something like Sticky Notes, except I can just talk instead of typing. Every voice recorder I tried wanted three clicks before it started listening, and by then the thought was gone.

![Blurt](docs/screenshot.png)

## What it does

- One global hotkey to start, Enter (or the hotkey again) to save, Esc to throw it away
- Notes get a title from what you said, so you're not staring at a list of "Recording 14"
- Transcription runs locally with the speech engine that's already in Windows. Nothing gets uploaded.
- Plain WAV files in a folder you can open, back up or sync however you like
- Lives in the tray and starts with Windows
- Dark, small, quiet

## Install

You need Windows 10 or 11 and Python 3.10+ (`winget install Python.Python.3.12` if you don't have it).

```powershell
irm https://raw.githubusercontent.com/Albertustico/Blurt/main/install.ps1 | iex
```

Or clone it and run `.\install.ps1`. Pass `-NoAutostart` if you don't want it starting with Windows.

It installs into `%LOCALAPPDATA%\Programs\Blurt`, adds a Start menu entry and needs no admin rights.

To remove it: `.\uninstall.ps1`. Your notes stay where they are unless you add `-RemoveNotes`.

## Using it

| Key | |
|---|---|
| Ctrl+Shift+Space | start recording, or save if already recording |
| Enter | save and close |
| Esc | discard |

Click a title to rename it. Deleted notes go to a `.trash` folder instead of vanishing, because I've deleted the wrong one more than once.

The hotkey can be changed under Settings. If another program already owns Ctrl+Shift+Space, Blurt tells you and opens the settings.

## Where things are

Notes live in `%USERPROFILE%\Blurt`:

```
Blurt/
  2026-12-18_17-42-10 Call the dentist.wav
  notes.json        titles, transcripts, durations
  settings.json
  .trash/
```

Set `BLURT_HOME` if you'd rather keep them somewhere else (a synced folder works fine).

## Titles

Out of the box the title is the first few words of the transcript, minus the "uh" and "so". That works better than you'd expect.

If you set `ANTHROPIC_API_KEY`, Blurt sends the transcript (text only, never audio) to Claude and gets back a proper 2-5 word title. It uses Haiku, so it's fast and cheap. The key is yours and the requests go straight to Anthropic under their terms. `BLURT_MODEL` picks a different model.

## About the speech recognition

Blurt uses `System.Speech`, the offline recogniser Windows has shipped for years. It's not Whisper. It's fine for a title and a rough transcript, worse with background noise or mumbling. It picks the recogniser matching your Windows language and falls back to whatever is installed. English, German, French, Spanish, Japanese and Chinese are common; check with:

```powershell
Add-Type -AssemblyName System.Speech; [System.Speech.Recognition.SpeechRecognitionEngine]::InstalledRecognizers() | % { $_.Culture.Name }
```

## Troubleshooting

**Nothing gets recorded.** Settings → Privacy & security → Microphone. Both "Microphone access" and "Let desktop apps access your microphone" need to be on. Also check your headset isn't muted.

**Notes stay untitled.** No recogniser for your language, or it couldn't make out any words. The audio is still saved.

**The hotkey does nothing.** Something else grabbed it. Pick another one in Settings.

## Development

```powershell
python -m venv .venv
.venv\Scripts\pip install -e .[dev]
.venv\Scripts\python -m blurt
.venv\Scripts\pytest
```

The code is small: `ui.py` is the window, `hotkey.py` wraps `RegisterHotKey`, `audio.py` records, `transcribe.py` + `stt.ps1` do speech to text, `store.py` keeps the index.

Issues and PRs welcome. If you're changing the UI, a screenshot in the PR helps.

## Privacy

Blurt has no server, no account and no analytics. Audio and transcripts stay on your disk. The only network request it ever makes is the optional title request described above, and only if you set an API key yourself.

## Disclaimer

Blurt records audio. Recording other people without their consent is illegal in some places, so check the rules where you live before you point it at a conversation.

It's provided as is, without warranty of any kind (see the license). Back up anything you can't afford to lose.

Not affiliated with or endorsed by Microsoft or Anthropic. Windows is a trademark of Microsoft Corporation, Claude is a trademark of Anthropic.

## License

[MIT](LICENSE)
