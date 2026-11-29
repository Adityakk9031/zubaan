"""Minimum-wage check against minimum_wages.json (values filled in by hand from official notifications)."""
from __future__ import annotations

import json
from dataclasses import dataclass
from functools import lru_cache

from .config import get_settings


@dataclass
class WageCheck:
    status: str            # "below" | "ok" | "not_configured" | "unknown_state" | "no_rate"
    state: str
    minimum: int | None = None
    rate: int | None = None
    unit: str | None = None


@lru_cache(maxsize=1)
def _table() -> dict:
    return json.loads(get_settings().minimum_wages_path.read_text("utf-8"))


def state_name(state: str, lang: str) -> str:
    names = _table().get(state, {}).get("names", {})
    return names.get(lang) or names.get("en") or state


def check(rate: int | None, rate_unit: str | None, state: str, category: str = "unskilled") -> WageCheck:
    table = _table()
    if state not in table or state.startswith("_"):
        return WageCheck("unknown_state", state)
    if rate is None or rate_unit not in ("day", "month"):
        return WageCheck("no_rate", state, rate=rate, unit=rate_unit)
    minimum = table[state].get("rates", {}).get(category, {}).get(rate_unit)
    if minimum is None:
        return WageCheck("not_configured", state, rate=rate, unit=rate_unit)
    return WageCheck("below" if rate < minimum else "ok", state, int(minimum), rate, rate_unit)
