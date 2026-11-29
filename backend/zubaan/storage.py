"""Audio storage in the Supabase database (`media` table, BYTEA).

Render's free disk is wiped on every restart, so sealed recordings live in Postgres instead.
Keys look like "deals/2/00009_deal.m4a" or "tts/<hash>.wav"; the API serves them at /media/<key>.
A 30-second clip is ~0.2–0.5 MB, so Supabase Free's 500 MB fits roughly a thousand deals.
"""
from __future__ import annotations

import mimetypes
from pathlib import Path

from . import db, signing


def content_type(key: str) -> str:
    ext = Path(key).suffix.lower()
    return {".m4a": "audio/mp4", ".mp4": "audio/mp4", ".wav": "audio/wav", ".webm": "audio/webm",
            ".mp3": "audio/mpeg", ".ogg": "audio/ogg"}.get(ext) or mimetypes.guess_type(key)[0] or "application/octet-stream"


def put(key: str, data: bytes) -> str:
    with db.connect() as con:
        con.execute("INSERT INTO media (key, content_type, data, created_at) VALUES (?, ?, ?, ?) "
                    "ON CONFLICT (key) DO UPDATE SET data = EXCLUDED.data, content_type = EXCLUDED.content_type",
                    (key, content_type(key), data, db.now()))
    return key


def get(key: str) -> bytes:
    r = db.one("SELECT data FROM media WHERE key = ?", key)
    if r is None:
        raise FileNotFoundError(key)
    return bytes(r["data"])


def exists(key: str) -> bool:
    return db.one("SELECT 1 AS x FROM media WHERE key = ?", key) is not None


def url(key: str) -> str:
    """Signed link (players can't send the login header)."""
    return signing.sign(f"/media/{key}")
