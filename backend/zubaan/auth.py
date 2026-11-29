"""Login + per-person access (AUTH_MODE=supabase). With AUTH_MODE=off (default) everything is open.

How it works
  1. The app signs in with Supabase Auth (phone + 6-digit SMS code) and sends
     `Authorization: Bearer <access_token>` with every API call.
  2. We verify that token:
       ES256/RS256 (new asymmetric signing keys) -> public keys from <SUPABASE_URL>/auth/v1/.well-known/jwks.json
       HS256 + SUPABASE_JWT_SECRET (legacy)      -> verified locally
       HS256 without the secret                  -> asked to Supabase (GET /auth/v1/user), cached until expiry
     and check aud="authenticated", iss=<SUPABASE_URL>/auth/v1, expiry.
  3. The token's phone number is matched to a person in `parties` (last 10 digits).
     No match yet -> only /me works, so the app can register them (POST /me).
  4. Access: you see deals where you are the worker or the other side, the people in those deals
     and the people you added, and ledger entries of your deals.
  Audio/PDF/ZIP links carry a signature instead of the header (see signing.py).
"""
from __future__ import annotations

import logging
import re
import threading
import time

import httpx
import jwt
from fastapi import HTTPException, Request

from . import db, signing
from .config import get_settings

log = logging.getLogger("zubaan.auth")

PUBLIC = {"/health", "/ping", "/health/deep", "/docs", "/docs/oauth2-redirect", "/openapi.json", "/redoc"}
SIGNED = re.compile(r"^/media/.+|^/deals/\d+/(proof\.zip|summary\.pdf)$|^/parties/\d+/bocw/certificate\.pdf$")


def enabled() -> bool:
    return get_settings().auth_mode == "supabase"


# ── phone numbers ───────────────────────────────────────────────────────

def normalize_phone(p: str | None) -> str | None:
    """'98123 45678' / '+91-98123-45678' / '919812345678' -> '+919812345678'."""
    digits = re.sub(r"\D", "", p or "")
    if not digits:
        return None
    if len(digits) == 10:
        digits = "91" + digits          # Indian mobile without country code
    return "+" + digits


def party_for_phone(phone: str | None) -> dict | None:
    digits = re.sub(r"\D", "", phone or "")
    if len(digits) < 10:
        return None
    return db.one("SELECT * FROM parties WHERE right(regexp_replace(coalesce(phone, ''), '[^0-9]', '', 'g'), 10) = ? "
                  "ORDER BY id LIMIT 1", digits[-10:])


# ── token verification ──────────────────────────────────────────────────
_jwks_client: jwt.PyJWKClient | None = None
_user_cache: dict[str, tuple[float, dict]] = {}
_lock = threading.Lock()


def _jwks() -> jwt.PyJWKClient:
    global _jwks_client
    if _jwks_client is None:
        url = f"{get_settings().supabase_url}/auth/v1/.well-known/jwks.json"
        _jwks_client = jwt.PyJWKClient(url, cache_keys=True, lifespan=600)   # Supabase caches 10 min too
    return _jwks_client


def verify_token(token: str) -> dict:
    """Returns the token's claims ({sub, phone, ...}) or raises HTTPException(401)."""
    s = get_settings()
    if not s.supabase_url:
        raise HTTPException(500, "AUTH_MODE=supabase but SUPABASE_URL is not set")
    issuer = f"{s.supabase_url}/auth/v1"
    try:
        alg = jwt.get_unverified_header(token).get("alg")
        if alg in ("ES256", "RS256"):
            key = _jwks().get_signing_key_from_jwt(token).key
            return jwt.decode(token, key, algorithms=[alg], audience="authenticated", issuer=issuer)
        if alg == "HS256" and s.supabase_jwt_secret:
            return jwt.decode(token, s.supabase_jwt_secret, algorithms=["HS256"], audience="authenticated", issuer=issuer)
    except jwt.ExpiredSignatureError:
        raise HTTPException(401, "login expired — sign in again")
    except jwt.PyJWTError as e:
        raise HTTPException(401, f"invalid login token ({e})")

    # HS256 without the secret: ask Supabase Auth (slower, so cache until the token expires)
    now = time.time()
    with _lock:
        hit = _user_cache.get(token)
    if hit and hit[0] > now:
        return hit[1]
    r = httpx.get(f"{s.supabase_url}/auth/v1/user", timeout=10,
                  headers={"apikey": s.supabase_publishable_key, "Authorization": f"Bearer {token}"})
    if r.status_code != 200:
        raise HTTPException(401, "invalid login token")
    u = r.json()
    claims = {"sub": u.get("id"), "phone": u.get("phone"), "aud": "authenticated"}
    try:
        exp = float(jwt.decode(token, options={"verify_signature": False}).get("exp", now + 60))
    except jwt.PyJWTError:
        exp = now + 60
    with _lock:
        if len(_user_cache) > 5000:
            _user_cache.clear()
        _user_cache[token] = (min(exp, now + 3600), claims)
    return claims


# ── access rules ────────────────────────────────────────────────────────

def _member(deal_id: int, party_id: int) -> bool:
    d = db.deal(deal_id)
    if not d:
        raise HTTPException(404, f"deal {deal_id} not found")
    return party_id in (d["worker_id"], d["other_id"])


def can_see_party(me: int, other: int) -> bool:
    if me == other:
        return True
    return db.one("SELECT 1 AS x FROM deals WHERE (worker_id = ? AND other_id = ?) OR (worker_id = ? AND other_id = ?) "
                  "LIMIT 1", me, other, other, me) is not None or \
        db.one("SELECT 1 AS x FROM parties WHERE id = ? AND created_by = ?", other, me) is not None


def access(request: Request) -> None:
    """App-wide dependency. Sets request.state.claims / request.state.party."""
    request.state.claims = None
    request.state.party = None
    path = request.url.path
    if path in PUBLIC or request.method == "OPTIONS":
        return
    if SIGNED.match(path) and signing.valid(path, request.query_params.get("exp"), request.query_params.get("sig")):
        return
    if not enabled():
        return

    header = request.headers.get("authorization", "")
    if not header.lower().startswith("bearer "):
        raise HTTPException(401, "login required")
    claims = verify_token(header.split(" ", 1)[1].strip())
    request.state.claims = claims
    party = party_for_phone(claims.get("phone"))
    request.state.party = party
    if path == "/me":
        return
    if party is None:
        raise HTTPException(403, "not_registered: tell us your name first (POST /me)")
    me = party["id"]

    if m := re.match(r"^/deals/(\d+)", path):
        if not _member(int(m.group(1)), me):
            raise HTTPException(403, "this deal belongs to other people")
    elif m := re.match(r"^/parties/(\d+)", path):
        if not can_see_party(me, int(m.group(1))):
            raise HTTPException(403, "not allowed")
    elif m := re.match(r"^/ledger/(\d+)", path):
        e = db.one("SELECT deal_id FROM ledger_entries WHERE id = ?", int(m.group(1)))
        if e and not _member(e["deal_id"], me):
            raise HTTPException(403, "not allowed")


def me(request: Request) -> dict | None:
    """The logged-in person, or None when AUTH_MODE=off."""
    return getattr(request.state, "party", None)


def require_in(request: Request, *party_ids: int) -> None:
    p = me(request)
    if enabled() and p and p["id"] not in party_ids:
        raise HTTPException(403, "you must be one of the two people in the deal")
