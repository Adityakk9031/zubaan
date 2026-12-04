"""Hisab: voice commands -> ledger entries, and balances.

Who has to confirm what ("confirmed_by_other"):
  work_day          -> helps the worker  -> confirmed when the thekedar/employer logs or confirms it
  payment/advance/leave -> help the other side -> confirmed when the worker logs or confirms it
A worker can always log alone; the entry is timestamped and marked unconfirmed.

Commands are parsed by fast rules first (digits + keywords in hi/od/bn/en);
only if the rules can't tell does the LLM get asked.
"""
from __future__ import annotations

import math
import re
import unicodedata
from dataclasses import asdict, dataclass
from datetime import date, timedelta
from enum import Enum

from pydantic import BaseModel, ConfigDict

from . import db, phrases
from .config import get_settings
from .llm import chat_json

# ── parsing ─────────────────────────────────────────────────────────────


class Intent(str, Enum):
    work_day = "work_day"
    payment = "payment"
    advance = "advance"
    leave = "leave"
    balance = "balance"
    advance_remaining = "advance_remaining"
    unknown = "unknown"


@dataclass
class Command:
    intent: Intent
    amount: int | None = None     # rupees, or days for leave
    when: date | None = None
    source: str = "rules"         # rules | llm

    def to_dict(self) -> dict:
        d = asdict(self)
        d["intent"] = self.intent.value
        d["when"] = self.when.isoformat() if self.when else None
        return d


ADVANCE = ("peshgi", "पेशगी", "advance", "एडवांस", "adwans", "agrim", "ଆଗୁଆ", "অগ্রিম", "অ্যাডভান্স")
REMAIN = ("bacha", "bachi", "बचा", "बची", "बचे", "baaki", "baki", "बाकी", "बाक़ी", "ବାକି", "বাকি",
          "left", "remaining", "kitna", "कितना", "कितनी", "କେତେ", "কত")
BALANCE = ("baaki", "baki", "बाकी", "बाक़ी", "ବାକି", "বাকি", "balance", "due", "hisab", "हिसाब", "ହିସାବ", "হিসাব")
LEAVE = ("chhutti", "chutti", "छुट्टी", "छुट्टि", "ଛୁଟି", "ছুটি", "leave", "holiday")
WORK = ("kaam kiya", "kam kiya", "काम किया", "काम की", "haaziri", "हाज़िरी", "हाजिरी", "ହାଜିରା",
        "କାମ କଲି", "କାମ କରିଛି", "କାମ କଲେ", "কাজ করেছি", "কাজ করলাম", "কাজ করেছে", "worked", "work done")
PAY = ("mile", "mila", "मिले", "मिला", "diye", "diya", "दिए", "दिये", "दिया", "paid", "got", "received",
       "ପାଇଲି", "ମିଳିଲା", "ପାଇଛି", "ଦେଲି", "ଦେଲେ", "পেলাম", "পেয়েছি", "দিলাম", "দিয়েছি", "দিল")
YESTERDAY = {"kal", "कल", "ଗତକାଲି", "କାଲି", "গতকাল", "কাল", "yesterday"}  # whole words only

_DIGITS = str.maketrans("०१२३४५६७८९୦୧୨୩୪୫୬୭୮୯০১২৩৪৫৬৭৮৯", "0123456789" * 3)

# small number-word parser: units + "sau/hundred" + "hazaar/thousand"
_UNITS = {
    # hindi (latin + devanagari)
    "ek": 1, "do": 2, "teen": 3, "char": 4, "chaar": 4, "paanch": 5, "panch": 5, "chhe": 6, "che": 6,
    "saat": 7, "aath": 8, "nau": 9, "das": 10, "bees": 20, "pachas": 50, "pachaas": 50,
    "एक": 1, "दो": 2, "तीन": 3, "चार": 4, "पाँच": 5, "पांच": 5, "छह": 6, "छः": 6, "छे": 6, "सात": 7,
    "आठ": 8, "नौ": 9, "दस": 10, "बीस": 20, "पचास": 50,
    # odia
    "ଏକ": 1, "ଦୁଇ": 2, "ତିନି": 3, "ଚାରି": 4, "ପାଞ୍ଚ": 5, "ଛଅ": 6, "ସାତ": 7, "ଆଠ": 8, "ନଅ": 9, "ଦଶ": 10,
    "କୋଡ଼ିଏ": 20, "ପଚାଶ": 50,
    # bengali
    "এক": 1, "দুই": 2, "তিন": 3, "চার": 4, "পাঁচ": 5, "ছয়": 6, "সাত": 7, "আট": 8, "নয়": 9, "দশ": 10,
    "কুড়ি": 20, "পঞ্চাশ": 50,
    # english
    "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9,
    "ten": 10, "twenty": 20, "fifty": 50,
}
_HUNDRED = ("sau", "सौ", "ଶହ", "শো", "শ", "hundred")
_THOUSAND = ("hazaar", "hazar", "हज़ार", "हजार", "ହଜାର", "হাজার", "thousand")


def _norm(text: str) -> str:
    t = unicodedata.normalize("NFC", text).lower().translate(_DIGITS)
    t = re.sub(r"(?<=\d),(?=\d{3})", "", t)          # 2,000 -> 2000
    t = re.sub(r"[₹।?!.,;:'\"]", " ", t)
    return " " + " ".join(t.split()) + " "


def _has(t: str, words: tuple[str, ...]) -> bool:
    return any(w in t for w in words)


def _words_number(t: str) -> int | None:
    total, cur, seen = 0, 0, False
    for tok in t.split():
        # bengali joins hundreds: "পাঁচশো"
        for h in ("শো",):
            if tok.endswith(h) and tok[: -len(h)] in _UNITS:
                cur += _UNITS[tok[: -len(h)]] * 100; seen = True; tok = ""
        if not tok:
            continue
        if tok in _UNITS:
            cur += _UNITS[tok]; seen = True
        elif tok in _HUNDRED:
            cur = (cur or 1) * 100; seen = True
        elif tok in _THOUSAND:
            total += (cur or 1) * 1000; cur = 0; seen = True
    return total + cur if seen else None


def _number(t: str) -> int | None:
    m = re.search(r"\d+", t)
    if m:
        return int(m.group())
    return _words_number(t)


def parse_rules(text: str, today: date | None = None) -> Command:
    today = today or date.today()
    t = _norm(text)
    n = _number(t)
    when = today - timedelta(days=1) if YESTERDAY & set(t.split()) else today

    if _has(t, ADVANCE):
        if n is not None and not _has(t, ("bacha", "bachi", "बचा", "बची", "बचे", "left", "remaining")):
            return Command(Intent.advance, n, when)
        return Command(Intent.advance_remaining)
    if _has(t, LEAVE):
        return Command(Intent.leave, n or 1, when)
    if _has(t, WORK):
        return Command(Intent.work_day, None, when)
    if _has(t, BALANCE):
        return Command(Intent.balance)
    if n is not None and _has(t, PAY):
        return Command(Intent.payment, n, when)
    return Command(Intent.unknown)


class _LLMCommand(BaseModel):
    model_config = ConfigDict(extra="ignore")
    intent: Intent
    amount: int | None = None
    yesterday: bool = False


LLM_PROMPT = """Classify a short spoken hisab (work ledger) command from an Indian daily-wage worker or contractor.
Intents: work_day (worked today), payment (money paid/received, amount required), advance (advance/peshgi given,
amount required), leave (days off; amount = number of days), balance (how much is still owed),
advance_remaining (how much advance is left), unknown.
Never guess an amount that was not said: use null. Spoken numbers -> integers.
Reply ONLY with JSON: {"intent": "...", "amount": int|null, "yesterday": bool}"""


def parse(text: str, today: date | None = None) -> Command:
    cmd = parse_rules(text, today)
    if cmd.intent != Intent.unknown or get_settings().mock or not text.strip():
        return cmd
    try:
        r = chat_json([{"role": "system", "content": LLM_PROMPT}, {"role": "user", "content": text}],
                      _LLMCommand, mock_fixture="ledger_command")
    except Exception:
        return cmd
    if r.intent in (Intent.payment, Intent.advance) and r.amount is None:
        return Command(Intent.unknown)
    today = today or date.today()
    when = today - timedelta(days=1) if r.yesterday else today
    return Command(r.intent, r.amount if r.intent != Intent.leave else (r.amount or 1), when, "llm")


# ── entries ─────────────────────────────────────────────────────────────

def _is_worker(deal: dict, party_id: int) -> bool:
    return deal["worker_id"] == party_id


def needs_confirmation_from(deal: dict, entry_type: str) -> int:
    """Party id whose confirmation makes this entry confirmed."""
    return deal["other_id"] if entry_type == "work_day" else deal["worker_id"]


def add_entry(deal: dict, type_: str, party_id: int, when: date, amount: int | None = None,
              recording_id: int | None = None, note: str | None = None) -> tuple[dict, str]:
    """Returns (entry, outcome) where outcome is logged | confirmed | already."""
    confirmed = party_id == needs_confirmation_from(deal, type_)
    if type_ == "work_day":
        existing = db.one("SELECT * FROM ledger_entries WHERE deal_id=? AND type='work_day' AND date=?",
                          deal["id"], when.isoformat())
        if existing:
            if confirmed and not existing["confirmed_by_other"]:
                db.update("ledger_entries", existing["id"], confirmed_by_other=1)
                return db.one("SELECT * FROM ledger_entries WHERE id=?", existing["id"]), "confirmed"
            return existing, "already"
    eid = db.insert("ledger_entries", deal_id=deal["id"], type=type_, amount=amount, date=when.isoformat(),
                    confirmed_by_other=int(confirmed), recording_id=recording_id, logged_by=party_id,
                    note=note, created_at=db.now())
    return db.one("SELECT * FROM ledger_entries WHERE id=?", eid), "logged"


def confirm_entry(entry_id: int, party_id: int) -> dict:
    e = db.one("SELECT * FROM ledger_entries WHERE id=?", entry_id)
    if not e:
        raise LookupError("entry not found")
    deal = db.deal(e["deal_id"])
    if party_id != needs_confirmation_from(deal, e["type"]):
        raise PermissionError("this party can't confirm this entry")
    db.update("ledger_entries", entry_id, confirmed_by_other=1)
    return db.one("SELECT * FROM ledger_entries WHERE id=?", entry_id)


def entries(deal_id: int) -> list[dict]:
    return db.all_("SELECT * FROM ledger_entries WHERE deal_id=? ORDER BY date DESC, id DESC", deal_id)


# ── balance ─────────────────────────────────────────────────────────────

@dataclass
class Balance:
    days_worked: int
    days_confirmed: int
    days_unconfirmed: int
    leave_days: int
    earned: int | None
    advance_total: int
    advance_cut: int
    advance_remaining: int
    paid: int
    due: int | None
    due_confirmed_only: int | None
    extra_leave_days: int = 0      # ghar: leave beyond the monthly allowance
    leave_deduction: int = 0       # ghar: rupees cut for those days

    def to_dict(self) -> dict:
        return asdict(self)


def _compute(deal: dict, rows: list[dict], days: int) -> tuple[int | None, int, int]:
    rate, unit = deal.get("rate"), deal.get("rate_unit")
    if rate is None:
        earned = None
    elif unit == "day":
        earned = rate * days
    elif unit == "week":
        earned = round(rate * days / 6)       # 6-day week
    else:
        earned = None                         # monthly (ghar mode) arrives Day 3
    adv_total = (deal.get("advance") or 0) + sum(r["amount"] or 0 for r in rows if r["type"] == "advance")
    cut = min(adv_total, (deal.get("advance_cut_per_day") or 0) * days)
    return earned, adv_total, cut


def _start_date(deal: dict) -> date:
    return date.fromisoformat(deal["created_at"][:10])


def ghar_balance(deal: dict, rows: list[dict], today: date | None = None) -> Balance:
    """Household (monthly salary): salary accrues per calendar day (rate/30); leave beyond
    leave_allowed_per_month x months is deducted; advance is cut once per month."""
    today = today or date.today()
    rate = deal.get("rate") or 0
    elapsed = max(0, (today - _start_date(deal)).days + 1)
    months = max(1, math.ceil(elapsed / 30)) if elapsed else 0
    leaves = sum(r["amount"] or 1 for r in rows if r["type"] == "leave")
    allowed = (deal.get("leave_allowed_per_month") or 0) * months
    extra = max(0, leaves - allowed)
    per_day = rate / 30
    deduction = round(per_day * extra)
    earned = round(per_day * elapsed) - deduction
    adv_total = (deal.get("advance") or 0) + sum(r["amount"] or 0 for r in rows if r["type"] == "advance")
    cut = min(adv_total, (deal.get("advance_cut_per_day") or 0) * months)
    paid = sum(r["amount"] or 0 for r in rows if r["type"] == "payment")
    worked = max(0, elapsed - leaves)
    due = earned - cut - paid
    return Balance(days_worked=worked, days_confirmed=worked, days_unconfirmed=0, leave_days=leaves,
                   earned=earned, advance_total=adv_total, advance_cut=cut, advance_remaining=adv_total - cut,
                   paid=paid, due=due, due_confirmed_only=due, extra_leave_days=extra, leave_deduction=deduction)


def balance(deal: dict) -> Balance:
    rows = entries(deal["id"])
    if deal.get("mode") == "ghar" and deal.get("rate_unit") == "month":
        return ghar_balance(deal, rows)
    work = [r for r in rows if r["type"] == "work_day"]
    confirmed = sum(1 for r in work if r["confirmed_by_other"])
    paid = sum(r["amount"] or 0 for r in rows if r["type"] == "payment")
    earned, adv_total, cut = _compute(deal, rows, len(work))
    earned_c, _, cut_c = _compute(deal, rows, confirmed)
    return Balance(
        days_worked=len(work), days_confirmed=confirmed, days_unconfirmed=len(work) - confirmed,
        leave_days=sum(r["amount"] or 1 for r in rows if r["type"] == "leave"),
        earned=earned, advance_total=adv_total, advance_cut=cut, advance_remaining=adv_total - cut,
        paid=paid,
        due=None if earned is None else earned - cut - paid,
        due_confirmed_only=None if earned_c is None else earned_c - cut_c - paid,
    )


# ── voice command -> action + spoken reply ──────────────────────────────

def handle(deal: dict, party: dict, cmd: Command, recording_id: int | None = None) -> dict:
    lang = party["language"]
    is_worker = _is_worker(deal, party["id"])
    entry, outcome, parts = None, None, []

    if cmd.intent in (Intent.work_day, Intent.payment, Intent.advance, Intent.leave):
        when = cmd.when or date.today()
        entry, outcome = add_entry(deal, cmd.intent.value, party["id"], when, cmd.amount, recording_id)
        if outcome == "already":
            parts.append(phrases.say("already", lang))
        elif outcome == "confirmed":
            parts.append(phrases.say("confirmed", lang))
        else:
            if cmd.intent == Intent.work_day:
                parts.append(phrases.say("logged_work" if when == date.today() else "logged_work_date",
                                         lang, date=when.strftime("%d/%m")))
            elif cmd.intent == Intent.payment:
                parts.append(phrases.say("logged_payment_got" if is_worker else "logged_payment_gave", lang, n=cmd.amount))
            elif cmd.intent == Intent.advance:
                parts.append(phrases.say("logged_advance", lang, n=cmd.amount))
            else:
                parts.append(phrases.say("logged_leave", lang, n=cmd.amount))
            if not entry["confirmed_by_other"]:
                parts.append(phrases.say("ask_confirm_other" if is_worker else "ask_confirm_worker", lang))
    elif cmd.intent == Intent.balance:
        parts.append(balance_text(deal, lang))
    elif cmd.intent == Intent.advance_remaining:
        parts.append(phrases.say("advance_left", lang, left=balance(deal).advance_remaining))
    else:
        parts.append(phrases.say("not_understood", lang))

    return {"command": cmd.to_dict(), "entry": entry, "outcome": outcome,
            "reply": " ".join(parts), "language": lang, "balance": balance(deal).to_dict()}


def balance_text(deal: dict, lang: str) -> str:
    b = balance(deal)
    if b.due is None:
        return phrases.say("advance_left", lang, left=b.advance_remaining)
    if b.due < 0:   # paid more than earned so far
        text = phrases.say("overpaid", lang, days=b.days_worked, earned=b.earned, cut=b.advance_cut,
                           paid=b.paid, extra=-b.due)
    else:
        text = phrases.say("balance", lang, days=b.days_worked, earned=b.earned, cut=b.advance_cut,
                           paid=b.paid, due=b.due)
    if b.days_unconfirmed:
        text += " " + phrases.say("unconfirmed_note", lang, n=b.days_unconfirmed)
    if b.extra_leave_days:
        text += " " + phrases.say("ghar_leave_note", lang, n=b.extra_leave_days, amt=b.leave_deduction)
    return text
