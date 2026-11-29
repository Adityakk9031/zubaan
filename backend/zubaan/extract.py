"""LLM -> strict JSON deal terms, from the two spoken versions of a deal.

Anti-invention guard: the LLM must quote the words that back each value
(`evidence`). If the quote can't be found in the transcript, the value is
dropped (set to None) -> it becomes a missing field and is asked by voice.
"""
from __future__ import annotations

import logging
import re
import unicodedata
from difflib import SequenceMatcher

from .llm import chat_json
from .schemas import TERM_FIELDS, DealExtraction, FieldAnswer, SpeakerVersion, Terms

log = logging.getLogger(__name__)

SYSTEM_PROMPT = """You extract the terms of a spoken labour deal in India.
Two people describe the SAME deal: a worker and the other party (thekedar/contractor or employer).
Transcripts may be Hindi, Odia, Bengali, English or code-mixed, in any script.

Extract EACH speaker's version separately, from ONLY that speaker's words.

Rules:
- NEVER invent, guess or infer a value. If a speaker did not clearly say it, use null.
- Do not copy a value from one speaker into the other's version.
- Convert spoken numbers to integers (e.g. "chhe sau" / "ଛଅ ଶହ" / "ছয়শো" -> 600, "do hazaar" -> 2000).
- Money is in rupees, integers only.
- rate_unit: "day" | "week" | "month" | "piece" (roz/dihadi/din = day, mahina = month).
- payday: one of monday..sunday, "daily", "weekly", "monthly", "end_of_work" (lowercase English).
- advance = peshgi/advance/agrim/aguaa money given before work.
- advance_cut_per_day = how much of the advance is deducted per working day.
- site: the place, written in Latin script (e.g. "Kankarbagh, Patna").
- work_type: short English words (e.g. "masonry", "painting", "helper", "cooking", "cleaning").
- leave_allowed_per_month: paid leave days per month (household deals: "mahine mein 2 chhutti" -> 2).
- In a HOUSEHOLD deal: rate_unit is usually "month" (tankhwah/salary/mahina), and advance_cut_per_day
  holds the amount cut from the advance each MONTH. days is usually not said: leave it null.
- evidence: for every non-null field, the exact short phrase from that speaker's transcript
  (copied character-for-character, in its original script) that states the value.

Reply with ONLY a JSON object of this shape:
{"worker": {"rate": int|null, "rate_unit": str|null, "days": int|null, "payday": str|null,
            "advance": int|null, "advance_cut_per_day": int|null, "site": str|null,
            "work_type": str|null, "leave_allowed_per_month": int|null, "evidence": {"<field>": "<quote>"}},
 "other":  { same keys }}"""

FIELD_PROMPT = """A speaker was asked ONE question about a labour deal, for the field "{field}".
Field meaning: {meaning}
Extract only that field from their answer. NEVER guess: if the answer doesn't clearly give it, value is null.
If they clearly say there is none (e.g. "koi peshgi nahi", "no advance"), use 0 for advance / advance_cut_per_day.
Spoken numbers -> integers. Follow the same value conventions:
rate_unit day|week|month|piece; payday monday..sunday|daily|weekly|monthly|end_of_work;
site in Latin script; work_type short English.
Reply with ONLY: {{"field": "{field}", "value": <value or null>, "evidence": "<exact quote or null>"}}"""

FIELD_MEANING = {
    "rate": "wage in rupees (integer) per rate_unit",
    "rate_unit": "per day / week / month / piece",
    "days": "number of days of work (integer)",
    "payday": "when the wage is paid",
    "advance": "advance (peshgi) already given, rupees (integer)",
    "advance_cut_per_day": "rupees deducted from the advance per working day (integer)",
    "site": "where the work is",
    "work_type": "what kind of work",
    "leave_allowed_per_month": "paid leave days allowed per month (integer)",
}


def _norm(s: str) -> str:
    s = unicodedata.normalize("NFC", s).lower()
    s = re.sub(r"[\s।॥.,!?;:'\"()\-–—]+", " ", s)  # incl. danda ।
    return s.strip()


def quote_in_transcript(quote: str | None, transcript: str, threshold: float = 0.8) -> bool:
    if not quote:
        return False
    q, t = _norm(quote), _norm(transcript)
    if not q:
        return False
    if q in t:
        return True
    m = SequenceMatcher(None, t, q, autojunk=False).find_longest_match(0, len(t), 0, len(q))
    return m.size / len(q) >= threshold


def _guard(version: SpeakerVersion, transcript: str, who: str) -> SpeakerVersion:
    data = version.model_dump()
    for f in TERM_FIELDS:
        if data[f] is None:
            continue
        if not quote_in_transcript(version.evidence.get(f), transcript):
            log.warning("dropping %s.%s=%r: evidence %r not found in transcript",
                        who, f, data[f], version.evidence.get(f))
            data[f] = None
            data["evidence"].pop(f, None)
    return SpeakerVersion.model_validate(data)


def extract_deal(worker_text: str, other_text: str, mode: str = "site") -> DealExtraction:
    """mode: 'site' (construction) or 'ghar' (household). Ghar specifics arrive Day 3."""
    user = (f"Setting: {'household work (maid/cook)' if mode == 'ghar' else 'construction site'}\n\n"
            f"WORKER said:\n{worker_text}\n\nOTHER PARTY said:\n{other_text}")
    result = chat_json(
        [{"role": "system", "content": SYSTEM_PROMPT}, {"role": "user", "content": user}],
        DealExtraction,
        mock_fixture="extract_deal_ghar" if mode == "ghar" else "extract_deal",
    )
    return DealExtraction(worker=_guard(result.worker, worker_text, "worker"),
                          other=_guard(result.other, other_text, "other"))


def extract_field(field: str, answer_text: str) -> object | None:
    """Value for one field from a follow-up answer, validated through Terms. None if unclear."""
    if field not in TERM_FIELDS:
        raise ValueError(f"unknown field {field}")
    ans = chat_json(
        [{"role": "system", "content": FIELD_PROMPT.format(field=field, meaning=FIELD_MEANING[field])},
         {"role": "user", "content": answer_text}],
        FieldAnswer,
        mock_fixture=f"field_{field}",
    )
    if ans.value is None or not quote_in_transcript(ans.evidence, answer_text):
        return None
    return getattr(Terms.model_validate({field: ans.value}), field)
