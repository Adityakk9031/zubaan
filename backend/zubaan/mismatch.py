"""Merge two spoken versions into one set of terms: missing fields + mismatches.

Deterministic (no LLM): what each side said is compared field by field.
- both None              -> missing
- one side only          -> take it
- both, equal            -> take it
- both, different        -> mismatch (value left None until settled)
Text fields (site, work_type) match if equal ignoring case, or one contains the other.
"""
from __future__ import annotations

from .schemas import REQUIRED_FIELDS, TERM_FIELDS, TEXT_FIELDS, DealExtraction, DealTerms, Mismatch, Terms


def _same(field: str, a, b) -> tuple[bool, object]:
    if field in TEXT_FIELDS:
        x, y = str(a).casefold(), str(b).casefold()
        if x == y:
            return True, a
        if x in y or y in x:
            return True, a if len(x) >= len(y) else b  # keep the more specific one
        return False, None
    return a == b, a


def merge(extraction: DealExtraction, mode: str = "site") -> DealTerms:
    """Only fields required for this mode count as missing; extra fields are kept if said."""
    required = REQUIRED_FIELDS.get(mode, REQUIRED_FIELDS["site"])
    w, o = extraction.worker.model_dump(), extraction.other.model_dump()
    values: dict = {}
    missing: list[str] = []
    mismatches: list[Mismatch] = []
    for f in TERM_FIELDS:
        a, b = w.get(f), o.get(f)
        if a is None and b is None:
            values[f] = None
            if f in required:
                missing.append(f)
        elif a is None or b is None:
            values[f] = a if a is not None else b
        else:
            ok, v = _same(f, a, b)
            if ok:
                values[f] = v
            else:
                values[f] = None
                mismatches.append(Mismatch(field=f, worker_said=a, other_said=b))
    return DealTerms(**values, missing_fields=missing, mismatches=mismatches)


def apply_answer(terms: DealTerms, field: str, value) -> DealTerms:
    """Settle a missing field or a mismatch with an agreed value."""
    if value is None:
        return terms
    data = terms.model_dump()
    data[field] = getattr(Terms.model_validate({field: value}), field)
    data["missing_fields"] = [f for f in terms.missing_fields if f != field]
    data["mismatches"] = [m for m in data["mismatches"] if m["field"] != field]
    return DealTerms.model_validate(data)


def is_complete(terms: DealTerms) -> bool:
    return not terms.missing_fields and not terms.mismatches
