"""Consent: spoken notice before recording, and checking that a "haan" was actually said.

purpose = "notice": before any recording -> "Yeh baat record hogi..." -> party says "haan"
purpose = "accept": after read-back -> party says "haan, manzoor" + their name
The clip itself is the proof; the transcript check just stops an obvious "nahi" being sealed.
"""
from __future__ import annotations

import re
import unicodedata

from . import phrases

YES = {"haan", "han", "ha", "haa", "manjur", "manjura", "manzur", "manzoora", "manjoora", "हाँ", "हां", "हा", "manzoor", "manjoor", "मंज़ूर", "मंजूर", "theek", "ठीक",
       "ହଁ", "ହଁ", "ହଉ", "ମଞ୍ଜୁର", "ଠିକ୍", "হ্যাঁ", "হাঁ", "হ্যা", "মঞ্জুর", "ঠিক", "yes", "agreed", "agree", "okay", "ok"}
NO = {"nahi", "nahin", "नहीं", "नही", "ନା", "ନାହିଁ", "না", "নই", "নাই", "নেহি", "no", "disagree"}


def _norm(text: str) -> str:
    t = unicodedata.normalize("NFC", text or "").lower()
    return " " + " ".join(re.sub(r"[।?!.,;:'\"]", " ", t).split()) + " "


def notice_text(lang: str) -> str:
    return phrases.consent_notice(lang)


def heard_yes(transcript: str) -> bool:
    words = set(_norm(transcript).split())   # whole words only: "জানা" must not count as "না"
    return bool(words & YES) and not (words & NO)


def name_heard(transcript: str, name: str) -> bool:
    """Best effort only: names are stored in Latin script, speech may be in any script."""
    t = _norm(transcript)
    return any(part.lower() in t for part in name.split() if len(part) > 2)
