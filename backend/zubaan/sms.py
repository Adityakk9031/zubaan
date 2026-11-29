"""SMS — MOCKED. Messages are logged (Render logs) and appended to a scratch file instead of being sent.
Swap `send` for a real gateway later (keep the same signature)."""
from __future__ import annotations

import json
import logging

from . import db
from .config import get_settings


def send(phone: str | None, text: str) -> dict:
    msg = {"to": phone or "(no phone)", "text": text, "at": db.now(), "status": "mocked"}
    logging.getLogger("zubaan.sms").warning("SMS (mock) to %s: %s", msg["to"], text)   # visible in Render logs
    path = get_settings().data_dir / "sms_outbox.jsonl"
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as f:
        f.write(json.dumps(msg, ensure_ascii=False) + "\n")
    return msg
