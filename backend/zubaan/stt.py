"""Speech-to-text via Sarvam Saaras.

POST {SARVAM_BASE_URL}/speech-to-text  (multipart)
  file, model=saaras:v4, mode=codemix, language_code=unknown (auto-detect)
Response: {transcript, language_code, language_probability, ...}

The sync REST endpoint accepts max 30 s. Longer WAV files are split into
28 s chunks here; for other formats over 30 s, convert to WAV first.
"""
from __future__ import annotations

import io
import wave
from dataclasses import asdict, dataclass
from pathlib import Path

import httpx

from . import cache
from .config import get_settings, require_api_key
from .languages import from_sarvam, to_sarvam
from .mock import load_fixture

CHUNK_SECONDS = 28
MIME = {
    ".wav": "audio/wav", ".mp3": "audio/mpeg", ".m4a": "audio/mp4", ".mp4": "audio/mp4",
    ".aac": "audio/aac", ".ogg": "audio/ogg", ".opus": "audio/ogg", ".webm": "audio/webm",
    ".flac": "audio/flac", ".amr": "audio/amr",
}


@dataclass
class Transcript:
    text: str
    language: str              # short code: hi | od | bn | en
    sarvam_language: str | None
    probability: float | None
    audio_path: str

    def to_dict(self) -> dict:
        return asdict(self)


def _split_wav(data: bytes) -> list[bytes]:
    with wave.open(io.BytesIO(data)) as w:
        params = w.getparams()
        per_chunk = CHUNK_SECONDS * w.getframerate()
        if w.getnframes() <= 30 * w.getframerate():
            return [data]
        chunks = []
        while True:
            frames = w.readframes(per_chunk)
            if not frames:
                break
            buf = io.BytesIO()
            with wave.open(buf, "wb") as out:
                out.setparams(params)
                out.writeframes(frames)
            chunks.append(buf.getvalue())
        return chunks


def _call_api(audio: bytes, filename: str, language_code: str) -> dict:
    s = get_settings()
    key = cache.make_key("stt", s.stt_model, s.stt_mode, language_code, audio)
    hit = cache.get_json("stt", key)
    if hit is not None:
        return hit

    mime = MIME.get(Path(filename).suffix.lower(), "application/octet-stream")
    resp = httpx.post(
        f"{s.sarvam_base_url}/speech-to-text",
        headers={"api-subscription-key": require_api_key()},
        files={"file": (filename, audio, mime)},
        data={"model": s.stt_model, "mode": s.stt_mode, "language_code": language_code},
        timeout=60,
    )
    if resp.status_code != 200:
        raise RuntimeError(f"Sarvam STT failed ({resp.status_code}): {resp.text[:500]}")
    result = resp.json()
    cache.set_json("stt", key, result)
    return result


def transcribe(audio_path: str | Path, language: str | None = None, fixture: str | None = None) -> Transcript:
    """Transcribe one audio file. language=None -> auto-detect.
    In MOCK mode the fixture is fixtures/stt/<file stem>.json, else `fixture` (used for app uploads)."""
    path = Path(audio_path)
    s = get_settings()

    if s.mock:
        try:
            r = load_fixture("stt", path.stem)
        except FileNotFoundError:
            if not fixture:
                raise
            r = load_fixture("stt", fixture)
    else:
        data = path.read_bytes()
        lang_code = "unknown" if language is None else to_sarvam(language)
        parts = _split_wav(data) if path.suffix.lower() == ".wav" else [data]
        results = [_call_api(p, path.name, lang_code) for p in parts]
        best = max(results, key=lambda x: x.get("language_probability") or 0)
        r = {
            "transcript": " ".join((x.get("transcript") or "").strip() for x in results).strip(),
            "language_code": best.get("language_code"),
            "language_probability": best.get("language_probability"),
        }

    return Transcript(
        text=r.get("transcript", ""),
        language=from_sarvam(r.get("language_code")),
        sarvam_language=r.get("language_code"),
        probability=r.get("language_probability"),
        audio_path=str(path),
    )
