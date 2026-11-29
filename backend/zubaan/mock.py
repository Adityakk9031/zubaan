"""MOCK=true support: saved fixtures instead of API calls.

fixtures/stt/<audio-file-stem>.json   -> STT result for that audio file
fixtures/llm/<name>.json              -> raw LLM reply content (string or JSON)
TTS in mock mode writes a short tone WAV locally (and the caller keeps the text).
"""
from __future__ import annotations

import io
import json
import math
import struct
import wave
from pathlib import Path
from typing import Any

from .config import get_settings


class MissingFixture(FileNotFoundError):
    pass


def load_fixture(kind: str, name: str) -> Any:
    path: Path = get_settings().fixtures_dir / kind / f"{name}.json"
    if not path.exists():
        raise MissingFixture(f"MOCK=true but no fixture at {path}")
    return json.loads(path.read_text("utf-8"))


def tone_wav(seconds: float = 0.6, freq: float = 440.0, rate: int = 22050) -> bytes:
    """A short beep so mock audio files are real, playable WAVs."""
    n = int(seconds * rate)
    frames = b"".join(
        struct.pack("<h", int(8000 * math.sin(2 * math.pi * freq * i / rate))) for i in range(n)
    )
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(frames)
    return buf.getvalue()
