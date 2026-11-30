"""Login with Clerk + per-person access (AUTH_MODE=clerk). With AUTH_MODE=off everything is open.

How it works
  1. The app signs in with Clerk (phone + code, email + code, or Google — whatever is enabled in the
     Clerk dashboard) and sends `Authorization: Bearer <Clerk session token>` with every API call.
  2. We verify the token (RS256) with Clerk's public keys: <Frontend API>/.well-known/jwks.json.
     The Frontend API host is read from CLERK_PUBLISHABLE_KEY (pk_test_<base64 host$>), so no extra setting.
     Checked: signature, exp/nbf, iss = Frontend API, and azp ∈ CLERK_AUTHORIZED_PARTIES when that is set.
  3. The Clerk user (`sub`) is linked to ONE person in `parties` (worker / thekedar / employer):
       - already linked                  -> that person
       - Clerk account has a verified phone that matches a person nobody has claimed yet
         (e.g. the thekedar added Ramesh with his number) -> linked automatically, deals show up
       - otherwise the app shows the short sign-up screen (POST /me: name, role, language, phone)
  4. Access: you see deals where you are the worker or the other side, the people in those deals and the
     people you added, and ledger entries of your deals. Audio/PDF/ZIP links are signed (signing.py).
"""
from __future__ import annotations

import base64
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
    return get_settings().auth_mode == "clerk"


# ── phone numbers ───────────────────────────────────────────────────────

def normalize_phone(p: str | None) -> str | None:
    """'98123 45678' / '+91-98123-45678' / '919812345678' -> '+919812345678'."""
    digits = re.sub(r"\D", "", p or "")
    if not digits:
        return None
    if len(digits) == 10:
        digits = "91" + digits          # Indian mobile without country code
    return "+" + digits


def _last10(p: str | None) -> str | None:
    digits = re.sub(r"\D", "", p or "")
    return digits[-10:] if len(digits) >= 10 else None


def party_by_phone(phone: str | None, unclaimed_only: bool = False) -> dict | None:
    last10 = _last10(phone)
    if not last10:
        return None
    extra = " AND auth_user_id IS NULL" if unclaimed_only else ""
    return db.one("SELECT * FROM parties WHERE right(regexp_replace(coalesce(phone, ''), '[^0-9]', '', 'g'), 10) = ?"
                  + extra + " ORDER BY id LIMIT 1", last10)


# ── Clerk ───────────────────────────────────────────────────────────────

def frontend_api() -> str:
    """https://<instance>.clerk.accounts.dev, decoded from the publishable key."""
    pk = get_settings().clerk_publishable_key
    m = re.fullmatch(r"pk_(?:test|live)_(.+)", pk)
    if not m:
        raise HTTPException(500, "AUTH_MODE=clerk but CLERK_PUBLISHABLE_KEY is missing or not pk_test_/pk_live_")
    b64 = m.group(1)
    host = base64.b64decode(b64 + "=" * (-len(b64) % 4)).decode().rstrip("$")
    return f"https://{host}"


_jwks_client: jwt.PyJWKClient | None = None


def _jwks() -> jwt.PyJWKClient:
    global _jwks_client
    if _jwks_client is None:
        _jwks_client = jwt.PyJWKClient(f"{frontend_api()}/.well-known/jwks.json", cache_keys=True, lifespan=3600)
    return _jwks_client


def verify_token(token: str) -> dict:
    """Returns the token's claims ({sub, sid, azp, ...}) or raises HTTPException(401)."""
    try:
        key = _jwks().get_signing_key_from_jwt(token).key
        claims = jwt.decode(token, key, algorithms=["RS256"], issuer=frontend_api(),
                            options={"require": ["exp", "sub"], "verify_aud": False}, leeway=10)
    except jwt.ExpiredSignatureError:
        raise HTTPException(401, "login expired — sign in again")
    except jwt.PyJWTError as e:
        raise HTTPException(401, f"invalid login token ({e})")
    allowed = [p.strip().rstrip("/") for p in get_settings().clerk_authorized_parties.split(",") if p.strip()]
    if allowed and claims.get("azp") and claims["azp"].rstrip("/") not in allowed:
        raise HTTPException(401, "login token is for another site")
    return claims


_user_cache: dict[str, tuple[float, dict]] = {}
_lock = threading.Lock()


def clerk_user(user_id: str) -> dict:
    """Name, verified phone and email of a Clerk user (Backend API, needs CLERK_SECRET_KEY). Cached 10 min."""
    secret = get_settings().clerk_secret_key
    if not secret:
        return {}
    now = time.time()
    with _lock:
        hit = _user_cache.get(user_id)
    if hit and hit[0] > now:
        return hit[1]
    try:
        r = httpx.get(f"https://api.clerk.com/v1/users/{user_id}", headers={"Authorization": f"Bearer {secret}"}, timeout=10)
        r.raise_for_status()
        u = r.json()
    except Exception as e:
        log.warning("Clerk user lookup failed: %s", e)
        return {}
    def verified(items, field):
        return [x.get(field) for x in items or [] if (x.get("verification") or {}).get("status") == "verified"]
    info = {
        "name": " ".join(x for x in (u.get("first_name"), u.get("last_name")) if x) or None,
        "phones": verified(u.get("phone_numbers"), "phone_number"),
        "emails": verified(u.get("email_addresses"), "email_address"),
    }
    with _lock:
        if len(_user_cache) > 5000:
            _user_cache.clear()
        _user_cache[user_id] = (now + 600, info)
    return info


def party_for_user(user_id: str) -> dict | None:
    """The person linked to this Clerk account; auto-links by verified phone if the other side already added them."""
    p = db.one("SELECT * FROM parties WHERE auth_user_id = ?", user_id)
    if p:
        return p
    for phone in clerk_user(user_id).get("phones", []):
        p = party_by_phone(phone, unclaimed_only=True)
        if p:
            db.update("parties", p["id"], auth_user_id=user_id)
            return db.party(p["id"])
    return None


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
    party = party_for_user(claims["sub"])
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
