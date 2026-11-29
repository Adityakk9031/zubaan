"""Disk cache for every STT / LLM / TTS result, keyed by a hash of the input.

Layout: <CACHE_DIR>/<namespace>/<sha256>.json | .bin
Same input -> same key -> no second API call (saves credits during demos).
"""
from __future__ import annotations

import hashlib
import json
import os
import tempfile
from pathlib import Path
from typing import Any

from .config import get_settings


def make_key(*parts: Any) -> str:
    """Stable SHA-256 over any mix of bytes / str / JSON-able values."""
    h = hashlib.sha256()
    for p in parts:
        if isinstance(p, bytes):
            b = p
        elif isinstance(p, str):
            b = p.encode("utf-8")
        else:
            b = json.dumps(p, sort_keys=True, ensure_ascii=False).encode("utf-8")
        h.update(len(b).to_bytes(8, "big"))  # length prefix: no ambiguity between parts
        h.update(b)
    return h.hexdigest()


def _path(namespace: str, key: str, ext: str) -> Path:
    d = get_settings().cache_dir / namespace
    d.mkdir(parents=True, exist_ok=True)
    return d / f"{key}.{ext}"


def _atomic_write(path: Path, data: bytes) -> None:
    fd, tmp = tempfile.mkstemp(dir=path.parent)
    with os.fdopen(fd, "wb") as f:
        f.write(data)
    os.replace(tmp, path)


def get_json(namespace: str, key: str) -> Any | None:
    p = _path(namespace, key, "json")
    if not p.exists():
        return None
    try:
        return json.loads(p.read_text("utf-8"))
    except json.JSONDecodeError:
        return None


def set_json(namespace: str, key: str, value: Any) -> None:
    _atomic_write(_path(namespace, key, "json"), json.dumps(value, ensure_ascii=False, indent=2).encode("utf-8"))


def get_bytes(namespace: str, key: str) -> bytes | None:
    p = _path(namespace, key, "bin")
    return p.read_bytes() if p.exists() else None


def set_bytes(namespace: str, key: str, value: bytes) -> None:
    _atomic_write(_path(namespace, key, "bin"), value)
