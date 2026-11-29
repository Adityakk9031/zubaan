"""Language codes. Internally we use short codes; Sarvam uses BCP-47-ish codes.

Note: Sarvam spells Odia as "od-IN" (not "or-IN").
"""
from __future__ import annotations

from .config import get_settings

SUPPORTED = ("hi", "od", "bn", "en")

TO_SARVAM = {"hi": "hi-IN", "od": "od-IN", "bn": "bn-IN", "en": "en-IN"}

NAMES = {"hi": "Hindi", "od": "Odia", "bn": "Bengali", "en": "English"}


def from_sarvam(code: str | None) -> str:
    """'od-IN' -> 'od'. Anything we don't support falls back to DEFAULT_LANGUAGE."""
    if code:
        short = code.split("-")[0].lower()
        if short == "or":  # tolerate the ISO spelling
            short = "od"
        if short in SUPPORTED:
            return short
    return get_settings().default_language


def to_sarvam(lang: str) -> str:
    return TO_SARVAM.get(lang, TO_SARVAM[get_settings().default_language])
