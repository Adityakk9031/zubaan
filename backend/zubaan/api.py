"""FastAPI app.   uvicorn zubaan.api:app --reload --host 0.0.0.0 --port 8000

Every spoken reply comes back as {"text", "language", "url"}; the app plays `url`
(relative to the API base) and shows `text` as a caption.
"""
from __future__ import annotations

import asyncio
import datetime as dt
import logging
import os
import re
import tempfile
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Literal

from fastapi import Depends, FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, Response
from pydantic import BaseModel, Field

from . import auth, bocw, check, db, deals, keepalive, ledger, phrases, proof, seal, signing, storage
from .config import get_settings
from .languages import SUPPORTED
from .schemas import TERM_FIELDS

log = logging.getLogger("zubaan.api")
STARTUP_ERROR: str | None = None
try:
    db.init()
except Exception as e:   # keep serving so /health and /health/deep can say what's wrong
    STARTUP_ERROR = f"{type(e).__name__}: {e}"[:500]
    log.error("database init failed: %s", STARTUP_ERROR)
logging.getLogger("uvicorn.access").addFilter(keepalive.QuietPings())


@asynccontextmanager
async def lifespan(_: FastAPI):
    """Start the keep-alive loop on Render (free tier sleeps after ~15 min idle)."""
    stop = asyncio.Event()
    task = asyncio.create_task(keepalive.run(stop)) if keepalive.enabled() else None
    yield
    stop.set()
    if task:
        await asyncio.gather(task, return_exceptions=True)


app = FastAPI(title="Zubaan API", version="0.5", lifespan=lifespan, dependencies=[Depends(auth.access)])
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])


@app.get("/ping", include_in_schema=False)
def ping():
    """Cheap keep-alive target: no DB, no logging."""
    return {"ok": True}


@app.get("/media/{key:path}")
def media(key: str, request: Request):
    """Audio from storage (Supabase DB in production). Supports Range, which iOS audio needs."""
    if ".." in key.split("/"):
        raise HTTPException(400, "bad path")
    try:
        data = storage.get(key)
    except FileNotFoundError:
        raise HTTPException(404, "not found")
    ctype, size = storage.content_type(key), len(data)
    headers = {"Accept-Ranges": "bytes", "Cache-Control": "public, max-age=31536000, immutable"}
    m = re.fullmatch(r"bytes=(\d*)-(\d*)", request.headers.get("range", ""))
    if m and (m.group(1) or m.group(2)):
        if m.group(1):
            start = int(m.group(1))
            end = min(int(m.group(2)) if m.group(2) else size - 1, size - 1)
        else:                                   # suffix range: last N bytes
            start, end = max(0, size - int(m.group(2))), size - 1
        if start > end or start >= size:
            return Response(status_code=416, headers={"Content-Range": f"bytes */{size}"})
        headers["Content-Range"] = f"bytes {start}-{end}/{size}"
        return Response(data[start:end + 1], status_code=206, media_type=ctype, headers=headers)
    return Response(data, media_type=ctype, headers=headers)


@app.exception_handler(deals.FlowError)
async def _flow_error(_: Request, e: deals.FlowError):
    return JSONResponse(status_code=409, content={"detail": str(e)})


@app.exception_handler(LookupError)
async def _not_found(_: Request, e: LookupError):
    return JSONResponse(status_code=404, content={"detail": str(e)})


@app.exception_handler(PermissionError)
async def _forbidden(_: Request, e: PermissionError):
    return JSONResponse(status_code=403, content={"detail": str(e)})


@app.exception_handler(FileNotFoundError)
async def _no_fixture(_: Request, e: FileNotFoundError):
    return JSONResponse(status_code=400, content={"detail": str(e)})


async def _save_upload(f: UploadFile) -> tuple[Path, str]:
    suffix = Path(f.filename or "clip.m4a").suffix.lower() or ".m4a"
    fd, tmp = tempfile.mkstemp(suffix=suffix)
    with open(fd, "wb") as out:
        out.write(await f.read())
    return Path(tmp), suffix


def _with_balance(d: dict) -> dict:
    s = deals.summary(d)
    s["balance"] = ledger.balance(d).to_dict()
    return s


# ── misc ────────────────────────────────────────────────────────────────

@app.get("/health")
def health():
    """Instant, never touches the DB (Render's health check must not hang). Details: /health/deep."""
    return {"ok": True, "version": (os.getenv("RENDER_GIT_COMMIT") or "local")[:7],
            "mock": get_settings().mock, "auth": get_settings().auth_mode, "startup_error": STARTUP_ERROR,
            "keepalive": keepalive.target_url() if keepalive.enabled() else None}


@app.get("/health/deep")
def health_deep(token: str = ""):
    """Real calls to Supabase + every Sarvam API (STT, TTS, LLM, fallback). Costs a few credits, so it
    needs ?token=<CHECK_TOKEN> when CHECK_TOKEN is set (Render generates one)."""
    expected = os.getenv("CHECK_TOKEN", "")
    if expected and token != expected:
        raise HTTPException(403, "wrong or missing ?token= (see CHECK_TOKEN in Render → zubaan-api → Environment)")
    return check.run_all()


@app.get("/speak")
def speak(text: str, lang: str = "hi"):
    if lang not in SUPPORTED:
        raise HTTPException(400, f"lang must be one of {SUPPORTED}")
    return deals.speech(text, lang)


# ── parties ─────────────────────────────────────────────────────────────

class PartyIn(BaseModel):
    name: str
    role: Literal["worker", "thekedar", "employer", "helper"]
    phone: str | None = None
    language: Literal["hi", "od", "bn", "en"] = "hi"
    aadhaar_last4: str | None = Field(None, pattern=r"^\d{4}$", description="last 4 digits only, never the full number")


@app.get("/parties")
def list_parties(request: Request):
    me = auth.me(request)
    if not me:
        return db.all_("SELECT * FROM parties ORDER BY role DESC, name")
    # logged in: yourself, people you share a deal with, and people you added
    return db.all_(
        "SELECT * FROM parties p WHERE p.id = ? OR p.created_by = ? OR EXISTS (SELECT 1 FROM deals d WHERE "
        "(d.worker_id = ? AND d.other_id = p.id) OR (d.other_id = ? AND d.worker_id = p.id)) ORDER BY role DESC, name",
        me["id"], me["id"], me["id"], me["id"])


@app.post("/parties")
def create_party(p: PartyIn, request: Request):
    me = auth.me(request)
    values = {**p.model_dump(), "phone": auth.normalize_phone(p.phone), "created_by": me["id"] if me else None}
    pid = db.insert("parties", **values)
    return db.party(pid)


# ── me (login) ──────────────────────────────────────────────────────────

class MeIn(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    role: Literal["worker", "thekedar", "employer", "helper"]
    language: Literal["hi", "od", "bn", "en"] = "hi"
    phone: str | None = None
    aadhaar_last4: str | None = Field(None, pattern=r"^\d{4}$")


@app.get("/me")
def get_me(request: Request):
    """Who is logged in. `party` is null until they register (POST /me); `account` is what Clerk knows."""
    claims = getattr(request.state, "claims", None) or {}
    account = auth.clerk_user(claims["sub"]) if claims.get("sub") else {}
    return {"auth": get_settings().auth_mode, "user_id": claims.get("sub"), "account": account, "party": auth.me(request)}


@app.post("/me")
def register_me(body: MeIn, request: Request):
    """First login: link this Clerk account to a person (thekedar / mazdoor / employer).
    If the phone number matches someone the other side already added (and nobody claimed), that person
    is linked, so their existing deals appear. Otherwise a new person is created."""
    claims = getattr(request.state, "claims", None)
    if not claims:
        raise HTTPException(400, "login is off (AUTH_MODE=off): nothing to register")
    uid = claims["sub"]
    values = body.model_dump(exclude={"phone"}, exclude_none=True)
    phone = auth.normalize_phone(body.phone) or next(iter(auth.clerk_user(uid).get("phones", [])), None)
    existing = auth.me(request)
    if existing:
        db.update("parties", existing["id"], **values, **({"phone": auth.normalize_phone(phone)} if phone else {}))
        return db.party(existing["id"])
    claimable = auth.party_by_phone(phone, unclaimed_only=True) if phone else None
    if claimable:
        db.update("parties", claimable["id"], auth_user_id=uid, **values)
        return db.party(claimable["id"])
    if phone and auth.party_by_phone(phone):
        raise HTTPException(409, "this phone number already belongs to another account")
    return db.party(db.insert("parties", **values, phone=auth.normalize_phone(phone), auth_user_id=uid))


# ── deals ───────────────────────────────────────────────────────────────

class DealIn(BaseModel):
    worker_id: int
    other_id: int
    mode: Literal["site", "ghar"] = "site"
    state: str = "bihar"


@app.get("/deals")
def list_deals(request: Request):
    me = auth.me(request)
    rows = (db.all_("SELECT * FROM deals WHERE worker_id = ? OR other_id = ? ORDER BY id DESC", me["id"], me["id"])
            if me else db.all_("SELECT * FROM deals ORDER BY id DESC"))
    out = [_with_balance(d) for d in rows]
    if me:   # how many entries are waiting for MY confirmation, per deal
        for d in out:
            types = "('work_day')" if d["other_id"] == me["id"] else "('payment','advance','leave')"
            d["needs_my_ok"] = db.one(f"SELECT count(*) AS n FROM ledger_entries WHERE deal_id = ? AND "
                                      f"confirmed_by_other = 0 AND type IN {types}", d["id"])["n"]
    return out


@app.post("/deals")
def create_deal(body: DealIn, request: Request):
    auth.require_in(request, body.worker_id, body.other_id)
    return deals.summary(deals.create(**body.model_dump()))


@app.get("/deals/{deal_id}")
def get_deal(deal_id: int):
    d = deals.get(deal_id)
    out = _with_balance(d)
    out["recordings"] = deals.recordings(deal_id)
    return out


@app.get("/deals/{deal_id}/notice")
def consent_notice(deal_id: int, party_id: int):
    """Flow 1: 'Yeh baat record hogi, sirf aapke hisab ke liye' in that party's language."""
    d = deals.get(deal_id)
    p = db.party(party_id)
    if not p or party_id not in (d["worker_id"], d["other_id"]):
        raise HTTPException(400, "party is not part of this deal")
    return deals.speech(phrases.consent_notice(p["language"]), p["language"])


@app.post("/deals/{deal_id}/recordings")
async def upload_recording(
    deal_id: int,
    party_id: int = Form(...),
    kind: Literal["deal", "consent", "answer"] = Form(...),
    purpose: Literal["notice", "accept"] | None = Form(None),
    field: str | None = Form(None),
    file: UploadFile = File(...),
):
    d = deals.get(deal_id)
    if d["status"] == "sealed":
        raise deals.FlowError("deal is sealed")
    if kind == "consent" and purpose is None:
        raise HTTPException(400, "consent recordings need purpose=notice|accept")
    if kind == "answer" and field not in TERM_FIELDS:
        raise HTTPException(400, f"answer recordings need field in {TERM_FIELDS}")
    tmp, suffix = await _save_upload(file)
    rec = deals.save_recording(d, party_id, kind, tmp, suffix, purpose, field)
    out: dict = {"recording": rec}

    if kind == "consent" and purpose == "notice":
        out |= deals.after_notice(d, rec)
    elif kind == "consent":
        d = deals.get(deal_id)
        out["ok"] = deals.consent.heard_yes(rec["transcript"] or "")
        p = db.party(party_id)
        out["speech"] = deals.speech(phrases.say("consent_ok" if out["ok"] else "consent_retry", p["language"]),
                                     p["language"])
        out["ready_to_seal"] = out["ok"] and all(deals.accept_status(d).values())
    elif kind == "deal":
        out |= deals.after_deal_recording(d, rec)
    else:
        d, value = deals.answer(d, rec, field)
        out["value"] = value
        out["understood"] = value is not None
        if value is None:
            p = db.party(party_id)
            out["speech"] = deals.speech(phrases.say("not_understood", p["language"]), p["language"])
        out["deal"] = deals.summary(d)
        out["prompts"] = deals.prompts(d)
    return out


@app.post("/deals/{deal_id}/extract")
def extract_terms(deal_id: int):
    d = deals.run_extract(deals.get(deal_id))
    return {"deal": deals.summary(d), "prompts": deals.prompts(d)}


@app.get("/deals/{deal_id}/prompts")
def get_prompts(deal_id: int):
    return deals.prompts(deals.get(deal_id))


class SettleIn(BaseModel):
    field: str
    value: int | str | None = None
    skip: bool = False


@app.post("/deals/{deal_id}/settle")
def settle(deal_id: int, body: SettleIn):
    if body.field not in TERM_FIELDS:
        raise HTTPException(400, f"field must be one of {TERM_FIELDS}")
    d = deals.settle(deals.get(deal_id), body.field, body.value, body.skip)
    return {"deal": deals.summary(d), "prompts": deals.prompts(d)}


@app.get("/deals/{deal_id}/readback")
def readback(deal_id: int, party_id: int):
    """Terms read aloud in that party's language (numbers said twice)."""
    d, p = _deal_party(deal_id, party_id)
    return deals.speech(phrases.read_back(deals.terms_of(d), p["language"], d["mode"]), p["language"])


@app.post("/deals/{deal_id}/seal")
def seal_deal(deal_id: int):
    return deals.seal_deal(deals.get(deal_id))


@app.get("/deals/{deal_id}/verify")
def verify(deal_id: int):
    return seal.verify(deals.get(deal_id))


# ── hisab (Flow 3) ──────────────────────────────────────────────────────

def _deal_party(deal_id: int, party_id: int) -> tuple[dict, dict]:
    d = deals.get(deal_id)
    p = db.party(party_id)
    if not p or party_id not in (d["worker_id"], d["other_id"]):
        raise HTTPException(400, "party is not part of this deal")
    return d, p


@app.get("/deals/{deal_id}/hisab")
def hisab(deal_id: int, party_id: int):
    d, p = _deal_party(deal_id, party_id)
    return {"balance": ledger.balance(d).to_dict(), "entries": ledger.entries(deal_id),
            "speech": deals.speech(ledger.balance_text(d, p["language"]), p["language"])}


@app.post("/deals/{deal_id}/hisab/voice")
async def hisab_voice(deal_id: int, party_id: int = Form(...), file: UploadFile = File(...)):
    """'aaj kaam kiya' / '500 mile' / '2 din chhutti' / 'peshgi diya 2000' / 'kitna baaki hai?'"""
    d, p = _deal_party(deal_id, party_id)
    tmp, suffix = await _save_upload(file)
    rec = deals.save_recording(d, party_id, "log", tmp, suffix)
    cmd = ledger.parse(rec["transcript"] or "")
    out = ledger.handle(d, p, cmd, recording_id=rec["id"])
    out["transcript"] = rec["transcript"]
    out["speech"] = deals.speech(out["reply"], p["language"])
    return out


class EntryIn(BaseModel):
    party_id: int
    type: Literal["work_day", "payment", "advance", "leave", "balance", "advance_remaining"]
    amount: int | None = None
    date: dt.date | None = None


@app.post("/deals/{deal_id}/hisab")
def hisab_tap(deal_id: int, body: EntryIn):
    """Tap buttons do exactly what the voice command would."""
    d, p = _deal_party(deal_id, body.party_id)
    if body.type in ("payment", "advance") and not body.amount:
        raise HTTPException(400, "amount required")
    cmd = ledger.Command(ledger.Intent(body.type), body.amount if body.type != "leave" else (body.amount or 1),
                         body.date or dt.date.today(), source="tap")
    out = ledger.handle(d, p, cmd)
    out["speech"] = deals.speech(out["reply"], p["language"])
    return out


class ConfirmIn(BaseModel):
    party_id: int


@app.post("/ledger/{entry_id}/confirm")
def confirm(entry_id: int, body: ConfirmIn):
    e = ledger.confirm_entry(entry_id, body.party_id)
    p = db.party(body.party_id)
    return {"entry": e, "speech": deals.speech(phrases.say("confirmed", p["language"]), p["language"])}


# ── BOCW 90-day certificate (Flow 4) ────────────────────────────────────

def _pdf(data: bytes, name: str) -> Response:
    return Response(data, media_type="application/pdf", headers={"Content-Disposition": f'inline; filename="{name}"'})


@app.get("/parties/{party_id}/bocw")
def bocw_progress(party_id: int):
    p = bocw.progress(party_id)
    for d in p["deals"]:
        d.pop("dates", None)
    lang = p["worker"]["language"]
    text = (phrases.say("bocw_ready", lang, days=p["days"]) if p["eligible"]
            else phrases.say("bocw_progress", lang, days=p["days"], left=p["target"] - p["days"]))
    p["speech"] = deals.speech(text, lang)
    cert = signing.sign(f"/parties/{party_id}/bocw/certificate.pdf")
    p["links"] = {"certificate": cert, "preview": cert + ("&" if "?" in cert else "?") + "preview=true"}
    return p


@app.get("/parties/{party_id}/bocw/certificate.pdf")
def bocw_certificate(party_id: int, preview: bool = False):
    """At 90+ confirmed days. `preview=true` makes a watermarked DRAFT before that."""
    try:
        return _pdf(bocw.certificate_pdf(party_id, preview), f"bocw-90-day-{party_id}.pdf")
    except ValueError as e:
        raise HTTPException(409, str(e))


# ── proof pack (Flow 5) ─────────────────────────────────────────────────

@app.get("/deals/{deal_id}/proof")
def proof_info(deal_id: int):
    out = proof.info(deals.get(deal_id))
    out["links"] = {"zip": signing.sign(f"/deals/{deal_id}/proof.zip"),
                    "summary": signing.sign(f"/deals/{deal_id}/summary.pdf")}
    return out


@app.get("/deals/{deal_id}/proof.zip")
def proof_zip(deal_id: int):
    d = deals.get(deal_id)
    return Response(proof.zip_bytes(d), media_type="application/zip",
                    headers={"Content-Disposition": f'attachment; filename="zubaan-proof-deal-{deal_id}.zip"'})


@app.get("/deals/{deal_id}/summary.pdf")
def summary_pdf(deal_id: int):
    return _pdf(proof.summary_pdf(deals.get(deal_id)), f"zubaan-deal-{deal_id}.pdf")
