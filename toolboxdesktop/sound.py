"""Short, original sound cues for finished jobs, synthesized locally.

The chimes are generated once as small WAV files and played asynchronously
through Windows' built-in winsound, so playback never blocks the interface
and needs no extra libraries.
"""
from __future__ import annotations

import io
import math
import struct
import sys
import threading
import wave
from pathlib import Path

RATE = 44100
# (start seconds, frequency Hz, peak level, decay seconds)
CUES = {
    "success": ((0.00, 1046.50, 0.30, 0.45), (0.09, 1318.51, 0.28, 0.45),
                (0.18, 1567.98, 0.30, 0.65), (0.30, 2093.00, 0.10, 0.55)),
    "error": ((0.00, 659.25, 0.26, 0.35), (0.14, 523.25, 0.26, 0.55)),
}
VERSION = 1

_state = {"enabled": True, "folder": None}
_lock = threading.Lock()


def build_wav(cue):
    """Render a cue: bell-like tones (a sine plus a soft overtone) with fast attacks and smooth decays."""
    notes = CUES[cue]
    length = max(start + decay * 3 for start, _, _, decay in notes)
    samples = [0.0] * int(length * RATE)
    for start, freq, level, decay in notes:
        first = int(start * RATE)
        for i in range(len(samples) - first):
            t = i / RATE
            envelope = min(1.0, t / 0.006) * math.exp(-t / decay)
            if envelope < 0.0005 and t > 0.05:
                break
            tone = math.sin(math.tau * freq * t) + 0.18 * math.sin(math.tau * freq * 2.01 * t)
            samples[first + i] += level * envelope * tone
    fade = int(0.02 * RATE)
    for i in range(fade):
        samples[-1 - i] *= i / fade
    peak = max(1e-9, max(abs(v) for v in samples))
    scale = min(1.0, 0.85 / peak) * 32767
    frames = struct.pack(f"<{len(samples)}h", *(int(v * scale) for v in samples))
    buffer = io.BytesIO()
    with wave.open(buffer, "wb") as out:
        out.setnchannels(1)
        out.setsampwidth(2)
        out.setframerate(RATE)
        out.writeframes(frames)
    return buffer.getvalue()


def cue_path(cue):
    folder = _state["folder"]
    return Path(folder) / f"{cue}-v{VERSION}.wav" if folder else None


def _write_missing():
    with _lock:
        for cue in CUES:
            path = cue_path(cue)
            if path and not path.exists():
                try:
                    path.parent.mkdir(parents=True, exist_ok=True)
                    temporary = path.with_suffix(".tmp")
                    temporary.write_bytes(build_wav(cue))
                    temporary.replace(path)
                except OSError:
                    pass


def _audible():
    if sys.platform != "win32":
        return False
    try:
        from PySide6.QtGui import QGuiApplication
        return QGuiApplication.platformName() not in ("offscreen", "minimal")
    except ImportError:
        return False


def prepare(folder, enabled=True):
    """Remember where cues live and render them in the background if needed."""
    _state["folder"] = folder
    _state["enabled"] = bool(enabled)
    if _audible():
        threading.Thread(target=_write_missing, daemon=True).start()


def set_enabled(value):
    _state["enabled"] = bool(value)


def enabled():
    return _state["enabled"]


def play(cue, force=False):
    """Play a cue without blocking. Silent when sounds are off or no audio device is available."""
    if not (force or _state["enabled"]) or not _audible():
        return
    path = cue_path(cue)
    if path is None:
        return
    if not path.exists():
        _write_missing()
    try:
        import winsound
        winsound.PlaySound(str(path), winsound.SND_FILENAME | winsound.SND_ASYNC | winsound.SND_NODEFAULT)
    except (ImportError, RuntimeError, OSError):
        pass
