"""Signed links for things the app opens WITHOUT an Authorization header:
audio played by the audio player, PDFs/ZIPs opened in the browser.

  /media/deals/2/00009_deal.wav?exp=1767225600&sig=…   (HMAC-SHA256 of path + expiry)

The API hands these out only to people allowed to see them; anyone else gets 403.
Secret: SIGNING_SECRET (falls back to CHECK_TOKEN). Without one, links are unsigned and only
work while AUTH_MODE=off.
"""
from __future__ import annotations

import hashlib
import hmac
import time
from urllib.parse import urlencode

from .config import get_settings

DEFAULT_TTL = 7 * 24 * 3600


def _secret() -> bytes:
    return get_settings().signing_secret.encode()


def _sig(path: str, exp: int) -> str:
    return hmac.new(_secret(), f"{path}|{exp}".encode(), hashlib.sha256).hexdigest()[:32]


def sign(path: str, ttl: int = DEFAULT_TTL) -> str:
    if not _secret():
        return path
    exp = int(time.time()) + ttl
    exp -= exp % 3600            # round to the hour so the same link is reused (browser cache friendly)
    exp += 3600
    return f"{path}?{urlencode({'exp': exp, 'sig': _sig(path, exp)})}"


def valid(path: str, exp: str | None, sig: str | None) -> bool:
    if not (_secret() and exp and sig and exp.isdigit()):
        return False
    if int(exp) < time.time():
        return False
    return hmac.compare_digest(_sig(path, int(exp)), sig)
