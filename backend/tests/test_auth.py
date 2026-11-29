import time

import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import ec
from fastapi import HTTPException
from starlette.requests import Request

from zubaan import auth, signing
from zubaan.config import get_settings

REF = "https://abcd.supabase.co"


@pytest.fixture
def settings(monkeypatch):
    s = get_settings()
    for k, v in {"supabase_url": REF, "supabase_jwt_secret": "", "signing_secret": "test-secret",
                 "auth_mode": "supabase"}.items():
        monkeypatch.setattr(type(s), k, property(lambda self, v=v: v), raising=False)
    return s


def _req(path: str, query: str = "", headers: dict | None = None) -> Request:
    raw = [(k.lower().encode(), v.encode()) for k, v in (headers or {}).items()]
    return Request({"type": "http", "method": "GET", "path": path, "query_string": query.encode(), "headers": raw})


def test_phone_normalising():
    assert auth.normalize_phone("98123 45678") == "+919812345678"
    assert auth.normalize_phone("+91-98123-45678") == "+919812345678"
    assert auth.normalize_phone("919812345678") == "+919812345678"
    assert auth.normalize_phone("") is None


def test_signed_links(settings):
    url = signing.sign("/media/deals/2/00009_deal.wav")
    path, q = url.split("?")
    params = dict(x.split("=") for x in q.split("&"))
    assert signing.valid(path, params["exp"], params["sig"])
    assert not signing.valid("/media/deals/3/00009_deal.wav", params["exp"], params["sig"])   # other file
    assert not signing.valid(path, str(int(params["exp"]) + 1), params["sig"])                # tampered expiry
    assert not signing.valid(path, str(int(time.time()) - 10), signing._sig(path, int(time.time()) - 10))  # expired


def test_es256_token_via_jwks(settings, monkeypatch):
    key = ec.generate_private_key(ec.SECP256R1())

    class FakeJwks:
        def get_signing_key_from_jwt(self, _):
            return type("K", (), {"key": key.public_key()})()

    monkeypatch.setattr(auth, "_jwks", lambda: FakeJwks())
    claims = {"sub": "u1", "phone": "919000000001", "aud": "authenticated", "iss": f"{REF}/auth/v1",
              "exp": int(time.time()) + 600}
    tok = jwt.encode(claims, key, algorithm="ES256", headers={"kid": "k1"})
    assert auth.verify_token(tok)["phone"] == "919000000001"

    with pytest.raises(HTTPException) as e:          # wrong audience
        auth.verify_token(jwt.encode({**claims, "aud": "anon"}, key, algorithm="ES256"))
    assert e.value.status_code == 401
    with pytest.raises(HTTPException) as e:          # expired
        auth.verify_token(jwt.encode({**claims, "exp": int(time.time()) - 5}, key, algorithm="ES256"))
    assert "expired" in e.value.detail
    other = ec.generate_private_key(ec.SECP256R1())  # signed by someone else
    with pytest.raises(HTTPException):
        auth.verify_token(jwt.encode(claims, other, algorithm="ES256"))


def test_hs256_with_legacy_secret(settings, monkeypatch):
    monkeypatch.setattr(type(settings), "supabase_jwt_secret", property(lambda self: "legacy-secret-" + "x" * 32))
    claims = {"sub": "u2", "phone": "919000000002", "aud": "authenticated", "iss": f"{REF}/auth/v1",
              "exp": int(time.time()) + 600}
    assert auth.verify_token(jwt.encode(claims, "legacy-secret-" + "x" * 32, algorithm="HS256"))["sub"] == "u2"
    with pytest.raises(HTTPException):
        auth.verify_token(jwt.encode(claims, "wrong-secret-" + "y" * 32, algorithm="HS256"))


def test_access_public_signed_and_protected_paths(settings):
    auth.access(_req("/health"))                         # public: no login needed
    auth.access(_req("/ping"))
    url = signing.sign("/media/tts/abc.wav")
    path, q = url.split("?")
    auth.access(_req(path, q))                           # valid signature: no login needed
    with pytest.raises(HTTPException) as e:
        auth.access(_req("/media/tts/abc.wav"))          # unsigned media with login on
    assert e.value.status_code == 401
    with pytest.raises(HTTPException) as e:
        auth.access(_req("/deals"))                      # API without a token
    assert e.value.status_code == 401


def test_access_open_when_auth_off(settings, monkeypatch):
    monkeypatch.setattr(type(settings), "auth_mode", property(lambda self: "off"))
    auth.access(_req("/deals"))                          # AUTH_MODE=off: open
    auth.access(_req("/media/tts/abc.wav"))
