"""Text-to-speech via Sarvam Bulbul v3.

POST {SARVAM_BASE_URL}/text-to-speech  (JSON)
  {text, language_code, model: "bulbul:v3", speaker, pace, speech_sample_rate, output_audio_codec: "wav"}
Response: {"request_id", "audios": ["<base64 wav>"]}
Max 2,500 chars per request: longer text is split on sentence ends and the WAVs are joined.
"""
from __future__ import annotations

import base64
import io
import re
import wave
from pathlib import Path

import httpx

from . import cache
from .config import get_settings, require_api_key
from .languages import to_sarvam
from .mock import tone_wav

MAX_CHARS = 2400  # a little under the 2,500 limit


def _chunks(text: str) -> list[str]:
    if len(text) <= MAX_CHARS:
        return [text]
    sentences = re.split(r"(?<=[.?!।])\s+", text)
    out, cur = [], ""
    for s in sentences:
        while len(s) > MAX_CHARS:  # pathological: no sentence breaks
            out.append(s[:MAX_CHARS]); s = s[MAX_CHARS:]
        if len(cur) + len(s) + 1 > MAX_CHARS:
            out.append(cur); cur = s
        else:
            cur = f"{cur} {s}".strip()
    if cur:
        out.append(cur)
    return out


def _join_wavs(parts: list[bytes]) -> bytes:
    if len(parts) == 1:
        return parts[0]
    buf = io.BytesIO()
    with wave.open(buf, "wb") as out:
        for i, p in enumerate(parts):
            with wave.open(io.BytesIO(p)) as w:
                if i == 0:
                    out.setparams(w.getparams())
                out.writeframes(w.readframes(w.getnframes()))
    return buf.getvalue()


def _call_api(text: str, language_code: str, speaker: str) -> bytes:
    s = get_settings()
    body = {
        "text": text,
        "language_code": language_code,
        "model": s.tts_model,
        "speaker": speaker,
        "pace": s.tts_pace,
        "speech_sample_rate": s.tts_sample_rate,
        "output_audio_codec": "wav",
    }
    key = cache.make_key("tts", body)
    hit = cache.get_bytes("tts", key)
    if hit is not None:
        return hit
    resp = httpx.post(f"{s.sarvam_base_url}/text-to-speech",
                      headers={"api-subscription-key": require_api_key()}, json=body, timeout=60)
    if resp.status_code != 200:
        raise RuntimeError(f"Sarvam TTS failed ({resp.status_code}): {resp.text[:500]}")
    audio = base64.b64decode(resp.json()["audios"][0])
    cache.set_bytes("tts", key, audio)
    return audio


def synthesize(text: str, lang: str, speaker: str | None = None) -> bytes:
    """Returns WAV bytes of `text` spoken in `lang` (hi|od|bn|en)."""
    s = get_settings()
    if s.mock:
        return tone_wav(rate=s.tts_sample_rate)
    spk = speaker or s.tts_speaker
    return _join_wavs([_call_api(c, to_sarvam(lang), spk) for c in _chunks(text)])


def speak_to_file(text: str, lang: str, out_path: str | Path, speaker: str | None = None) -> Path:
    """Writes the WAV plus a .txt sidecar with the exact words spoken."""
    out = Path(out_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_bytes(synthesize(text, lang, speaker))
    out.with_suffix(".txt").write_text(text, "utf-8")
    return out
