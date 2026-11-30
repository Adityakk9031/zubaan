import base64
import time

import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import rsa
from fastapi import HTTPException
from starlette.requests import Request

from zubaan import auth, signing
from zubaan.config import get_settings

HOST = "ultimate-guppy-4805.clerk.accounts.dev"
PK = "pk_test_" + base64.b64encode(f"{HOST}$".encode()).decode().rstrip("=")
ISS = f"https://{HOST}"


@pytest.fixture
def settings(monkeypatch):
    s = get_settings()
    for k, v in {"clerk_publishable_key": PK, "clerk_secret_key": "", "clerk_authorized_parties": "",
                 "signing_secret": "test-secret", "auth_mode": "clerk"}.items():
        monkeypatch.setattr(type(s), k, property(lambda self, v=v: v), raising=False)
    monkeypatch.setattr(auth, "_jwks_client", None)
    return s


@pytest.fixture
def rsa_key(monkeypatch):
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)

    class FakeJwks:
        def get_signing_key_from_jwt(self, _):
            return type("K", (), {"key": key.public_key()})()

    monkeypatch.setattr(auth, "_jwks", lambda: FakeJwks())
    return key


def _claims(**over):
    now = int(time.time())
    return {"sub": "user_123", "sid": "sess_1", "iss": ISS, "azp": "https://zubaan-app.onrender.com",
            "iat": now, "nbf": now - 5, "exp": now + 60, **over}


def _req(path: str, query: str = "", headers: dict | None = None) -> Request:
    raw = [(k.lower().encode(), v.encode()) for k, v in (headers or {}).items()]
    return Request({"type": "http", "method": "GET", "path": path, "query_string": query.encode(), "headers": raw})


def test_frontend_api_from_publishable_key(settings):
    assert auth.frontend_api() == ISS


def test_phone_normalising():
    assert auth.normalize_phone("98123 45678") == "+919812345678"
    assert auth.normalize_phone("+91-98123-45678") == "+919812345678"
    assert auth.normalize_phone("") is None


def test_valid_clerk_token(settings, rsa_key):
    assert auth.verify_token(jwt.encode(_claims(), rsa_key, algorithm="RS256"))["sub"] == "user_123"


def test_rejects_expired_wrong_issuer_wrong_key(settings, rsa_key):
    with pytest.raises(HTTPException) as e:
        auth.verify_token(jwt.encode(_claims(exp=int(time.time()) - 60), rsa_key, algorithm="RS256"))
    assert "expired" in e.value.detail
    with pytest.raises(HTTPException):
        auth.verify_token(jwt.encode(_claims(iss="https://evil.clerk.accounts.dev"), rsa_key, algorithm="RS256"))
    other = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    with pytest.raises(HTTPException):
        auth.verify_token(jwt.encode(_claims(), other, algorithm="RS256"))


def test_authorized_parties(settings, rsa_key, monkeypatch):
    monkeypatch.setattr(type(settings), "clerk_authorized_parties",
                        property(lambda self: "https://zubaan-app.onrender.com, http://localhost:8081"))
    auth.verify_token(jwt.encode(_claims(), rsa_key, algorithm="RS256"))
    with pytest.raises(HTTPException):
        auth.verify_token(jwt.encode(_claims(azp="https://phishing.example"), rsa_key, algorithm="RS256"))


def test_signed_links(settings):
    url = signing.sign("/media/deals/2/00009_deal.wav")
    path, q = url.split("?")
    params = dict(x.split("=") for x in q.split("&"))
    assert signing.valid(path, params["exp"], params["sig"])
    assert not signing.valid("/media/deals/3/00009_deal.wav", params["exp"], params["sig"])
    assert not signing.valid(path, str(int(params["exp"]) + 1), params["sig"])


def test_access_public_signed_and_protected_paths(settings):
    auth.access(_req("/health"))
    auth.access(_req("/ping"))
    path, q = signing.sign("/media/tts/abc.wav").split("?")
    auth.access(_req(path, q))
    for p in ("/media/tts/abc.wav", "/deals"):
        with pytest.raises(HTTPException) as e:
            auth.access(_req(p))
        assert e.value.status_code == 401


def test_access_open_when_auth_off(settings, monkeypatch):
    monkeypatch.setattr(type(settings), "auth_mode", property(lambda self: "off"))
    auth.access(_req("/deals"))
