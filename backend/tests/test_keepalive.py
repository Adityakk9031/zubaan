import asyncio
import logging

import httpx

from zubaan import keepalive


def test_target_and_enabled(monkeypatch):
    monkeypatch.delenv("KEEPALIVE_URL", raising=False)
    monkeypatch.delenv("RENDER_EXTERNAL_URL", raising=False)
    monkeypatch.setenv("KEEPALIVE_ENABLED", "true")
    assert keepalive.target_url() is None and not keepalive.enabled()   # off unless a URL is known

    monkeypatch.setenv("RENDER_EXTERNAL_URL", "https://zubaan-api.onrender.com/")   # Render sets this
    assert keepalive.target_url() == "https://zubaan-api.onrender.com/ping" and keepalive.enabled()

    monkeypatch.setenv("KEEPALIVE_ENABLED", "false")
    assert not keepalive.enabled()


def test_loop_pings_repeatedly_and_survives_errors(monkeypatch):
    monkeypatch.setenv("KEEPALIVE_URL", "https://example.test")
    monkeypatch.setenv("KEEPALIVE_INTERVAL_SECONDS", "5")
    monkeypatch.setenv("KEEPALIVE_DB_EVERY_SECONDS", "999999")
    calls = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(str(request.url))
        if len(calls) == 1:
            raise httpx.ConnectError("blip")          # first ping fails; loop must carry on
        return httpx.Response(200, json={"ok": True})

    real = httpx.AsyncClient
    monkeypatch.setattr(keepalive.httpx, "AsyncClient", lambda **kw: real(transport=httpx.MockTransport(handler), **kw))
    monkeypatch.setattr(keepalive.db, "ping", lambda: True)
    monkeypatch.setattr(keepalive, "max", lambda a, b: 0.01, raising=False)  # don't wait 5 s per tick in tests

    async def go():
        stop = asyncio.Event()
        task = asyncio.create_task(keepalive.run(stop))
        await asyncio.sleep(0.2)
        stop.set()
        await task

    asyncio.run(go())
    assert len(calls) >= 3 and all(c == "https://example.test/ping" for c in calls)


def test_ping_lines_kept_out_of_access_log():
    f = keepalive.QuietPings()
    rec = lambda msg: logging.LogRecord("uvicorn.access", logging.INFO, "", 0, msg, None, None)
    assert not f.filter(rec('1.2.3.4 - "GET /ping HTTP/1.1" 200'))
    assert f.filter(rec('1.2.3.4 - "GET /deals HTTP/1.1" 200'))
