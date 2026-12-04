"""Pydantic models for deal terms. The LLM must produce exactly these shapes."""
from __future__ import annotations

from enum import Enum

from pydantic import BaseModel, ConfigDict, Field, field_validator

TERM_FIELDS = ("rate", "rate_unit", "days", "payday", "advance", "advance_cut_per_day", "site", "work_type",
               "leave_allowed_per_month")
NUMERIC_FIELDS = {"rate", "days", "advance", "advance_cut_per_day", "leave_allowed_per_month"}
# Fields that must be settled before sealing, per mode. In ghar mode advance_cut_per_day means cut per MONTH.
REQUIRED_FIELDS = {
    "site": ("rate", "rate_unit", "days", "payday", "advance", "advance_cut_per_day", "site", "work_type"),
    "ghar": ("rate", "rate_unit", "payday", "advance", "advance_cut_per_day", "work_type", "leave_allowed_per_month"),
}
TEXT_FIELDS = {"site", "work_type"}

WEEKDAYS = ("monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday")
PAYDAY_SPECIAL = ("daily", "weekly", "monthly", "end_of_work")
_PAYDAY_ALIASES = {
    "mon": "monday", "tue": "tuesday", "tues": "tuesday", "wed": "wednesday", "thu": "thursday",
    "thurs": "thursday", "fri": "friday", "sat": "saturday", "sun": "sunday",
    "somvar": "monday", "mangalvar": "tuesday", "budhvar": "wednesday", "guruvar": "thursday",
    "shukravar": "friday", "shanivar": "saturday", "ravivar": "sunday", "itvar": "sunday",
    "every day": "daily", "roz": "daily", "every week": "weekly", "every month": "monthly",
}


# Same job, many words: normalise so both sides' answers compare equal and are spoken in the local word.
WORK_SYNONYMS = {
    "bricklaying": "masonry", "brick laying": "masonry", "brickwork": "masonry", "brick work": "masonry",
    "mason": "masonry", "masonry work": "masonry", "chinai": "masonry",
    "painter": "painting", "paint work": "painting", "carpenter": "carpentry", "plumber": "plumbing",
    "electrician": "electrical", "electrical work": "electrical", "labour": "helper", "labourer": "helper",
    "laborer": "helper", "helper work": "helper", "digging work": "digging", "excavation": "digging",
    "cook": "cooking", "cleaner": "cleaning", "house cleaning": "cleaning", "domestic work": "household help",
    "maid": "household help",
}


class RateUnit(str, Enum):
    day = "day"
    week = "week"
    month = "month"
    piece = "piece"


class Terms(BaseModel):
    """One deal's terms. None = not said. Never fill a value that wasn't spoken."""
    model_config = ConfigDict(extra="ignore", use_enum_values=True)

    rate: int | None = Field(None, ge=0, description="rupees per rate_unit")
    rate_unit: RateUnit | None = None
    days: int | None = Field(None, ge=0)
    payday: str | None = Field(None, description="monday..sunday | daily | weekly | monthly | end_of_work | free text")
    advance: int | None = Field(None, ge=0, description="peshgi in rupees")
    advance_cut_per_day: int | None = Field(None, ge=0)
    site: str | None = Field(None, description="place, in Latin script")
    work_type: str | None = Field(None, description="kind of work, short English, e.g. masonry")
    leave_allowed_per_month: int | None = Field(None, ge=0, le=31, description="paid leave days per month (ghar)")

    @field_validator("rate", "rate_unit", "days", "advance", "advance_cut_per_day", "leave_allowed_per_month",
                     mode="before")
    @classmethod
    def _blank_is_none(cls, v):
        # "" / "null" / "none" from the model mean "not said"
        if isinstance(v, str) and v.strip().lower() in ("", "null", "none", "n/a", "-"):
            return None
        return v

    @field_validator("payday", mode="before")
    @classmethod
    def _norm_payday(cls, v):
        if v is None:
            return None
        t = str(v).strip().lower().replace("_", " ") if str(v).strip() else None
        if not t:
            return None
        if t.replace(" ", "_") in PAYDAY_SPECIAL:
            return t.replace(" ", "_")
        return _PAYDAY_ALIASES.get(t, t)

    @field_validator("site", "work_type", mode="before")
    @classmethod
    def _strip(cls, v):
        if v is None:
            return None
        t = " ".join(str(v).split())
        if t.lower() in ("", "null", "none", "n/a", "-"):
            return None
        return WORK_SYNONYMS.get(t.lower(), t)


class SpeakerVersion(Terms):
    """What one speaker said, plus a short verbatim quote backing each non-null field."""
    evidence: dict[str, str] = Field(default_factory=dict)

    @field_validator("evidence", mode="before")
    @classmethod
    def _drop_empty_evidence(cls, v):
        # models often write null/"" for fields they had no quote for: just leave those out
        if not isinstance(v, dict):
            return {}
        return {k: str(x) for k, x in v.items() if x not in (None, "")}


class DealExtraction(BaseModel):
    """Raw LLM output: each side's version, extracted independently."""
    model_config = ConfigDict(extra="ignore")
    worker: SpeakerVersion
    other: SpeakerVersion


class Mismatch(BaseModel):
    field: str
    worker_said: str | int | None
    other_said: str | int | None


class DealTerms(Terms):
    """Final merged terms (the module's public output)."""
    missing_fields: list[str] = Field(default_factory=list)
    mismatches: list[Mismatch] = Field(default_factory=list)


class FieldAnswer(BaseModel):
    """LLM output when a speaker answers one follow-up question."""
    model_config = ConfigDict(extra="ignore")
    field: str
    value: str | int | None = None
    evidence: str | None = None
