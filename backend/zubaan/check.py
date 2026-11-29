"""Setup check: is everything the backend depends on actually reachable and working?

Runs REAL calls (no cache, no mocks), each with a timing and a plain-language hint on failure:
  config        which settings are present (secrets masked), warns about the wrong Supabase URL
  database      connect to Supabase, tables exist, write + read + delete a test row
  sarvam_tts    Bulbul speaks a short Hindi sentence
  sarvam_stt    Saaras transcribes that same audio back (proves STT + language detection)
  sarvam_llm    the main model (sarvam-105b) returns valid JSON
  llm_fallback  the fallback model returns valid JSON

Use it from the deployed server:  GET /health/deep?token=<CHECK_TOKEN>
or from a shell:                  python -m zubaan.check
"""
from __future__ import annotations

import json
import re
import tempfile
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable
from urllib.parse import urlparse

from .config import get_settings

HINTS = [
    (r"Network is unreachable|No route to host|2a05:|\[.*:.*\]|IPv6", "Render can't reach IPv6. Use Supabase → Connect → 'Session pooler' (host ...pooler.supabase.com, port 5432), not 'Direct connection'."),
    (r"password authentication failed", "Wrong database password, or user isn't 'postgres.<project-ref>' (needed for the pooler). Percent-encode special characters in the password."),
    (r"Tenant or user not found", "Pooler user must be 'postgres.<project-ref>', and the host must be the one shown in Supabase → Connect."),
    (r"could not translate host name|Name or service not known|nodename nor servname", "Database host name is wrong. Copy the Session pooler string again from Supabase → Connect."),
    (r"timeout|timed out", "Timed out. If Supabase is on the Free plan it may be paused: open the project in the dashboard and restore it."),
    (r"SSL", "SSL problem: keep sslmode=require in the URL (the backend adds it if missing)."),
    (r"DATABASE_URL is not set", "Set DATABASE_URL in Render → zubaan-api → Environment."),
    (r"SARVAM_API_KEY is not set", "Set SARVAM_API_KEY in Render → zubaan-api → Environment."),
    (r"\b403\b|invalid_api_key", "Sarvam rejected the API key. Check SARVAM_API_KEY (no quotes, no spaces)."),
    (r"\b429\b|rate", "Sarvam rate limit or credits exhausted. Check your Sarvam dashboard."),
    (r"model.*not|404", "Model name not available on your Sarvam plan. Check LLM_MODEL / LLM_FALLBACK_MODEL."),
    (r"reasoning_effort", "This model doesn't accept reasoning_effort. Set LLM_REASONING_EFFORT=none."),
]


def _hint(err: str) -> str | None:
    for pattern, hint in HINTS:
        if re.search(pattern, err, re.I):
            return hint
    return None


def _mask_db_url(url: str) -> dict:
    if not url:
        return {"set": False}
    u = urlparse(url)
    host = u.hostname or ""
    info = {"set": True, "user": u.username, "host": host, "port": u.port, "database": (u.path or "/").lstrip("/")}
    if host.startswith("db.") and host.endswith(".supabase.co"):
        info["warning"] = "This is the DIRECT host (IPv6-only on Free). Render needs the Session pooler string."
    elif "pooler.supabase.com" in host and u.port == 6543:
        info["note"] = "Transaction pooler (6543) works; Session pooler (5432) is recommended for this backend."
    elif "pooler.supabase.com" in host and not (u.username or "").startswith("postgres."):
        info["warning"] = "Pooler user should be 'postgres.<project-ref>'."
    return info


def _step(name: str, fn: Callable[[], dict]) -> dict:
    t0 = time.perf_counter()
    try:
        detail = fn() or {}
        return {"name": name, "ok": True, "ms": round((time.perf_counter() - t0) * 1000), **detail}
    except Exception as e:  # report, never raise
        err = f"{type(e).__name__}: {e}"[:600]
        return {"name": name, "ok": False, "ms": round((time.perf_counter() - t0) * 1000), "error": err,
                "hint": _hint(err)}


# ── individual checks ───────────────────────────────────────────────────

def check_config() -> dict:
    s = get_settings()
    key = s.sarvam_api_key
    info = {
        "mock": s.mock,
        "database_url": _mask_db_url(s.database_url),
        "sarvam_api_key": {"set": bool(key), "preview": (key[:4] + "…" + key[-2:]) if len(key) > 8 else None},
        "models": {"stt": s.stt_model, "tts": s.tts_model, "llm": s.llm_model, "llm_fallback": s.llm_fallback_model or None},
    }
    problems = []
    if not s.database_url:
        problems.append("DATABASE_URL is not set")
    if not key and not s.mock:
        problems.append("SARVAM_API_KEY is not set")
    if info["database_url"].get("warning"):
        problems.append(info["database_url"]["warning"])
    if problems:
        raise RuntimeError("; ".join(problems))
    return info


def check_database() -> dict:
    import psycopg

    from . import db
    # direct connection first: the pool would hide the real error behind "couldn't get a connection"
    with psycopg.connect(db._url(), connect_timeout=10, prepare_threshold=None) as raw:
        version = raw.execute("SELECT version()").fetchone()[0]
        tables = {r[0] for r in raw.execute(
            "SELECT table_name FROM information_schema.tables WHERE table_schema = 'public'").fetchall()}
    missing = [t for t in db.TABLES if t not in tables]
    if missing:
        db.init()           # create them now; the server normally does this at start-up
    key = f"_check/{uuid.uuid4().hex}"
    payload = b"zubaan-check"
    with db.connect() as con:
        con.execute("INSERT INTO media (key, content_type, data, created_at) VALUES (?, ?, ?, ?)",
                    (key, "application/octet-stream", payload, db.now()))
    got = db.one("SELECT data FROM media WHERE key = ?", key)
    with db.connect() as con:
        con.execute("DELETE FROM media WHERE key = ?", (key,))
    if not got or bytes(got["data"]) != payload:
        raise RuntimeError("write/read round trip returned different data")
    counts = {t: db.one(f"SELECT count(*) AS n FROM {t}")["n"] for t in ("parties", "deals")}
    return {"server": version.split(",")[0], "tables_created_now": missing, "rows": counts, "write_read": "ok"}


_last_tts: dict = {}


def check_tts() -> dict:
    from . import tts
    s = get_settings()
    if s.mock:
        raise RuntimeError("MOCK=true: Sarvam is not being called. Set MOCK=false to test the real API.")
    stamp = datetime.now(timezone.utc).strftime("%H:%M:%S")
    text = f"नमस्ते, ज़ुबान तैयार है। समय {stamp}।"   # the timestamp makes it uncached: a real call every time
    audio = tts._call_api(text, "hi-IN", s.tts_speaker)
    if len(audio) < 1000:
        raise RuntimeError(f"audio too short ({len(audio)} bytes)")
    _last_tts["audio"] = audio
    return {"model": s.tts_model, "speaker": s.tts_speaker, "bytes": len(audio), "text": text}


def check_stt() -> dict:
    from . import stt
    s = get_settings()
    if s.mock:
        raise RuntimeError("MOCK=true: Sarvam is not being called.")
    audio = _last_tts.get("audio")
    if not audio:
        raise RuntimeError("needs the TTS check to pass first (it transcribes that audio)")
    with tempfile.TemporaryDirectory() as tmp:
        p = Path(tmp) / f"check-{uuid.uuid4().hex[:8]}.wav"
        p.write_bytes(audio)
        t = stt.transcribe(p)                       # auto language detection
    if not t.text.strip():
        raise RuntimeError("empty transcript")
    return {"model": s.stt_model, "mode": s.stt_mode, "transcript": t.text, "language": t.sarvam_language,
            "language_ok": t.language == "hi"}


def _llm_ping(base_url: str, model: str) -> dict:
    from . import llm
    nonce = uuid.uuid4().hex[:6]
    msgs = [{"role": "system", "content": "Reply with ONLY a JSON object."},
            {"role": "user", "content": f'Return {{"ok": true, "echo": "{nonce}"}}'}]
    resp = llm._client(base_url).chat.completions.create(model=model, messages=msgs, **llm._params())
    content = resp.choices[0].message.content or ""
    data = llm.parse_json(content)
    if data.get("echo") != nonce:
        raise RuntimeError(f"unexpected reply: {content[:200]}")
    return {"model": model, "base_url": base_url, "reply": data,
            "tokens": getattr(resp.usage, "total_tokens", None)}


def check_llm() -> dict:
    s = get_settings()
    if s.mock:
        raise RuntimeError("MOCK=true: Sarvam is not being called.")
    return _llm_ping(s.llm_base_url, s.llm_model)


def check_llm_fallback() -> dict:
    s = get_settings()
    if s.mock:
        raise RuntimeError("MOCK=true: Sarvam is not being called.")
    if not s.llm_fallback_model:
        return {"skipped": "LLM_FALLBACK_MODEL not set"}
    return _llm_ping(s.llm_fallback_base_url, s.llm_fallback_model)


CHECKS: list[tuple[str, Callable[[], dict]]] = [
    ("config", check_config),
    ("database", check_database),
    ("sarvam_tts", check_tts),
    ("sarvam_stt", check_stt),
    ("sarvam_llm", check_llm),
    ("llm_fallback", check_llm_fallback),
]


def run_all() -> dict:
    _last_tts.clear()
    results = [_step(name, fn) for name, fn in CHECKS]
    return {"ok": all(r["ok"] for r in results), "at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "checks": results}


if __name__ == "__main__":
    report = run_all()
    for r in report["checks"]:
        print(f"{'✅' if r['ok'] else '❌'} {r['name']:13} {r['ms']:>6} ms  " + (r.get("error") or ""))
        if r.get("hint"):
            print(f"   → {r['hint']}")
    print(json.dumps(report, ensure_ascii=False, indent=2, default=str))
    raise SystemExit(0 if report["ok"] else 1)
