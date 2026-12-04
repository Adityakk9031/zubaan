"""Deal flow (Flows 1 + 2) on top of the Day-1 engine. Used by the API; no HTTP here.

draft:  notice consent (both) -> deal recordings (both) -> extract -> answer prompts
        -> read-back -> accept consent (both) -> seal
"""
from __future__ import annotations

import json
import shutil
import tempfile
from pathlib import Path

from . import consent, db, extract, mismatch, phrases, seal, sms, storage, stt, tts, wages
from .cache import make_key
from .schemas import DealTerms, Mismatch


class FlowError(ValueError):
    """A step was done out of order; message is safe to show."""


# ── speech helper ───────────────────────────────────────────────────────

def speech(text: str, lang: str) -> dict:
    """TTS -> storage key tts/<hash>.wav (generated once, then reused). Returns {text, language, url}."""
    key = f"tts/{make_key('speech', text, lang)[:32]}.wav"
    if not storage.exists(key):
        storage.put(key, tts.synthesize(text, lang))
    return {"text": text, "language": lang, "url": storage.url(key)}


# ── reading ─────────────────────────────────────────────────────────────

def get(deal_id: int) -> dict:
    d = db.deal(deal_id)
    if not d:
        raise LookupError(f"deal {deal_id} not found")
    return d


def parties(d: dict) -> tuple[dict, dict]:
    return db.party(d["worker_id"]), db.party(d["other_id"])


def terms_of(d: dict) -> DealTerms:
    p = d.get("pending") or {}
    return DealTerms(**db.deal_terms(d), missing_fields=p.get("missing_fields", []),
                     mismatches=[Mismatch(**m) for m in p.get("mismatches", [])])


def recordings(deal_id: int) -> list[dict]:
    rows = db.all_("SELECT * FROM recordings WHERE deal_id=? ORDER BY id", deal_id)
    for r in rows:
        r["url"] = storage.url(r["audio_path"])
    return rows


def accept_status(d: dict) -> dict[int, bool]:
    """party_id -> has said 'haan, manzoor' since the terms last changed."""
    rows = db.all_("SELECT * FROM recordings WHERE deal_id=? AND kind='consent' AND purpose='accept' "
                   "AND created_at > ?", d["id"], d["updated_at"])
    ok = {d["worker_id"]: False, d["other_id"]: False}
    for r in rows:
        if consent.heard_yes(r["transcript"] or ""):
            ok[r["party_id"]] = True
    return ok


def notice_status(d: dict) -> dict[int, bool]:
    rows = db.all_("SELECT * FROM recordings WHERE deal_id=? AND kind='consent' AND purpose='notice'", d["id"])
    ok = {d["worker_id"]: False, d["other_id"]: False}
    for r in rows:
        if consent.heard_yes(r["transcript"] or ""):
            ok[r["party_id"]] = True
    return ok


def summary(d: dict) -> dict:
    w, o = parties(d)
    out = {**d, "worker": w, "other": o}
    out["seal_code"] = seal.seal_code(d["seal_hash"]) if d.get("seal_hash") else None
    out["complete"] = mismatch.is_complete(terms_of(d))
    out["notice_given"] = {str(k): v for k, v in notice_status(d).items()}
    out["accepted"] = {str(k): v for k, v in accept_status(d).items()}
    return out


# ── writing ─────────────────────────────────────────────────────────────

def create(worker_id: int, other_id: int, mode: str = "site", state: str = "bihar") -> dict:
    w, o = db.party(worker_id), db.party(other_id)
    if not w or not o:
        raise FlowError("unknown party")
    if w["role"] != "worker":
        raise FlowError("first party must be a worker")
    now = db.now()
    did = db.insert("deals", mode=mode, worker_id=worker_id, other_id=other_id, state=state,
                    status="draft", created_at=now, updated_at=now)
    return get(did)


def _require_draft(d: dict) -> None:
    if d["status"] == "sealed":
        raise FlowError("deal is sealed; terms can't change")


def _store_terms(d: dict, terms: DealTerms, versions: dict | None = None) -> dict:
    pending = d.get("pending") or {}
    pending.update(missing_fields=terms.missing_fields, mismatches=[m.model_dump() for m in terms.mismatches])
    if versions is not None:
        pending["versions"] = versions
    cols = {k: getattr(terms, k) for k in db.TERM_COLUMNS}
    db.update("deals", d["id"], **cols, pending_json=json.dumps(pending, ensure_ascii=False), updated_at=db.now())
    return get(d["id"])


def _mock_fixture(d: dict, party: dict, kind: str, purpose: str | None, field: str | None) -> str:
    if kind == "consent":
        return f"consent_{purpose}_{party['language']}"
    if kind == "deal":
        if d["mode"] == "ghar":
            return "worker_sunita" if party["id"] == d["worker_id"] else "employer_gupta"
        return "worker_ramesh" if party["id"] == d["worker_id"] else "thekedar_sharma"
    if kind == "answer":
        return f"answer_{field}"
    return "ledger_default"


def save_recording(d: dict, party_id: int, kind: str, src: Path, suffix: str,
                   purpose: str | None = None, field: str | None = None) -> dict:
    """Transcribe an uploaded file, keep it in storage (Supabase DB in production), store the row."""
    party = db.party(party_id)
    if party_id not in (d["worker_id"], d["other_id"]):
        raise FlowError("party is not part of this deal")
    rid = db.insert("recordings", deal_id=d["id"], party_id=party_id, kind=kind, purpose=purpose,
                    audio_path="", created_at=db.now())
    name = f"{rid:05d}_{kind}{'_' + purpose if purpose else ''}{'_' + field if field else ''}{suffix}"
    key = f"deals/{d['id']}/{name}"
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp) / name
        shutil.move(str(src), work)
        # Short clips ("haan", one answer, one hisab command) are too short for reliable language detection
        # (a 2-second Odia "haan, manzoor" came back as Kannada), so pass the speaker's known language.
        # Deal descriptions are long enough to auto-detect, which also allows code-mixed speech.
        hint = party["language"] if kind in ("consent", "answer", "log") else None
        t = stt.transcribe(work, language=hint, fixture=_mock_fixture(d, party, kind, purpose, field))
        storage.put(key, work.read_bytes())
    db.update("recordings", rid, audio_path=key, transcript=t.text, language=t.language)
    return db.one("SELECT * FROM recordings WHERE id=?", rid)


def after_notice(d: dict, rec: dict) -> dict:
    party = db.party(rec["party_id"])
    ok = consent.heard_yes(rec["transcript"] or "")
    reply = phrases.say("consent_ok" if ok else "consent_retry", party["language"])
    if ok:
        reply += " " + phrases.say("speak_deal", party["language"])
    return {"ok": ok, "speech": speech(reply, party["language"])}


def after_deal_recording(d: dict, rec: dict) -> dict:
    """Worker done -> tell them to pass the phone (in worker's language)."""
    w, o = parties(d)
    if rec["party_id"] == w["id"]:
        return {"speech": speech(phrases.say("pass_phone", w["language"], name=o["name"]), w["language"])}
    return {"speech": None}


def latest_deal_recording(d: dict, party_id: int) -> dict | None:
    return db.one("SELECT * FROM recordings WHERE deal_id=? AND party_id=? AND kind='deal' ORDER BY id DESC LIMIT 1",
                  d["id"], party_id)


def run_extract(d: dict) -> dict:
    _require_draft(d)
    wr, orr = latest_deal_recording(d, d["worker_id"]), latest_deal_recording(d, d["other_id"])
    if not wr or not orr:
        raise FlowError("both parties must record the deal first")
    ex = extract.extract_deal(wr["transcript"] or "", orr["transcript"] or "", mode=d["mode"])
    terms = mismatch.merge(ex, mode=d["mode"])
    return _store_terms(d, terms, versions={"worker": ex.worker.model_dump(), "other": ex.other.model_dump()})


def answer(d: dict, rec: dict, field: str) -> tuple[dict, object]:
    _require_draft(d)
    value = extract.extract_field(field, rec["transcript"] or "")
    if value is None:
        return d, None
    return _store_terms(d, mismatch.apply_answer(terms_of(d), field, value)), value


def settle(d: dict, field: str, value, skip: bool = False) -> dict:
    """Tap fallback: set a value directly, or mark a field as 'not part of this deal'."""
    _require_draft(d)
    t = terms_of(d)
    if skip:
        t = DealTerms.model_validate({**t.model_dump(),
                                      "missing_fields": [f for f in t.missing_fields if f != field]})
    else:
        t = mismatch.apply_answer(t, field, value)
    return _store_terms(d, t)


def prompts(d: dict) -> list[dict]:
    """What to say next, in order. Each item: {type, field, party_id, speech}."""
    w, o = parties(d)
    t = terms_of(d)
    out: list[dict] = []
    for f in t.missing_fields:          # ask the worker; either may answer
        out.append({"type": "ask", "field": f, "party_id": w["id"],
                    "speech": speech(phrases.ask_missing(f, w["language"], d["mode"]), w["language"])})
    for m in t.mismatches:              # read both values to both parties
        for p in (w, o):
            out.append({"type": "mismatch", "field": m.field, "party_id": p["id"],
                        "speech": speech(phrases.mismatch_prompt(m, p["language"], o["role"]), p["language"])})
    if mismatch.is_complete(t):
        check = wages.check(t.rate, t.rate_unit, d.get("state") or "bihar")
        for p in (w, o):
            warn = phrases.min_wage_warning(check, p["language"])
            if warn:
                out.append({"type": "min_wage", "field": "rate", "party_id": p["id"], "speech": speech(warn, p["language"])})
        accepted = accept_status(d)
        for p in (w, o):
            if not accepted[p["id"]]:
                out.append({"type": "readback", "field": None, "party_id": p["id"],
                            "speech": speech(phrases.read_back(t, p["language"], d["mode"]), p["language"])})
    return out


def seal_deal(d: dict) -> dict:
    _require_draft(d)
    if not mismatch.is_complete(terms_of(d)):
        raise FlowError("terms still have missing fields or mismatches")
    if not all(accept_status(d).values()):
        raise FlowError("both parties must say 'haan, manzoor' after the final read-back")
    h = seal.compute_hash(d)
    db.update("deals", d["id"], status="sealed", seal_hash=h)
    d = get(d["id"])
    code = seal.seal_code(h)
    w, o = parties(d)
    rate = f"Rs {d['rate']}/{d['rate_unit']}" if d["rate"] is not None else ""  # SMS stays ASCII
    for p in (w, o):
        sms.send(p["phone"], f"Zubaan: deal #{d['id']} {w['name']} - {o['name']} sealed. {rate}. Seal code {code}.")
    spoken = seal.spoken_code(code)
    return {"deal": summary(d), "seal_code": code,
            "speech": {str(p["id"]): speech(phrases.say("sealed", p["language"], code=spoken), p["language"])
                       for p in (w, o)}}
