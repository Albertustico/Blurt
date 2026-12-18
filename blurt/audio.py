"""Microphone capture and WAV output."""
from __future__ import annotations

import time
import wave
from pathlib import Path

import numpy as np

SAMPLE_RATE = 16_000  # what Windows speech recognition expects; also keeps files small


class Recorder:
    """Records mono 16-bit audio from the default input device."""

    def __init__(self) -> None:
        self._stream = None
        self._chunks: list[np.ndarray] = []
        self.level = 0.0
        self.started = 0.0

    @property
    def active(self) -> bool:
        return self._stream is not None

    @property
    def elapsed(self) -> float:
        return time.monotonic() - self.started if self.active else 0.0

    def start(self) -> None:
        import sounddevice as sd  # imported lazily so tests run without PortAudio

        self._chunks, self.level = [], 0.0
        self._stream = sd.InputStream(samplerate=SAMPLE_RATE, channels=1, dtype="int16",
                                      blocksize=SAMPLE_RATE // 20, callback=self._on_audio)
        self._stream.start()
        self.started = time.monotonic()

    def _on_audio(self, data, frames, time_info, status) -> None:
        self._chunks.append(data.copy())
        rms = float(np.sqrt(np.mean((data.astype(np.float32) / 32768.0) ** 2)))
        self.level = min(1.0, rms * 6)

    def stop(self) -> np.ndarray | None:
        """Stop recording and return the samples, or None if nothing was captured."""
        if self._stream is None:
            return None
        try:
            self._stream.stop()
            self._stream.close()
        finally:
            self._stream = None
        return np.concatenate(self._chunks) if self._chunks else None


def write_wav(path: Path, samples: np.ndarray) -> None:
    with wave.open(str(path), "wb") as out:
        out.setnchannels(1)
        out.setsampwidth(2)
        out.setframerate(SAMPLE_RATE)
        out.writeframes(samples.astype(np.int16).tobytes())
