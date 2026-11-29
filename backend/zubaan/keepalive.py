"""Keep-alive "cron" that runs inside the backend.

Render's free tier puts a web service to sleep after ~15 minutes without inbound traffic.
While the server is up, this loop calls its OWN public URL (RENDER_EXTERNAL_URL/ping, which Render
sets automatically) every KEEPALIVE_INTERVAL_SECONDS. The call goes through Render's proxy, so it
counts as traffic and the service never idles long enough to sleep.

It also runs `SELECT 1` against the database every few hours, so a Supabase Free project
(paused after a week of inactivity) stays active even on quiet weeks.

Env:
  KEEPALIVE_ENABLED            default true (only runs when a URL is known)
  KEEPALIVE_URL                override; default RENDER_EXTERNAL_URL (set by Render)
  KEEPALIVE_INTERVAL_SECONDS   default 15
  KEEPALIVE_DB_EVERY_SECONDS   default 21600 (6 h)
"""
from __future__ import annotations

import asyncio
import logging
import os
import time

import httpx

from . import db

log = logging.getLogger("zubaan.keepalive")


def target_url() -> str | None:
    base = (os.getenv("KEEPALIVE_URL") or os.getenv("RENDER_EXTERNAL_URL") or "").strip().rstrip("/")
    return f"{base}/ping" if base else None


def enabled() -> bool:
    return os.getenv("KEEPALIVE_ENABLED", "true").strip().lower() not in {"0", "false", "no", "off"} and bool(target_url())


async def run(stop: asyncio.Event | None = None) -> None:
    url = target_url()
    interval = max(5.0, float(os.getenv("KEEPALIVE_INTERVAL_SECONDS", "15")))
    db_every = float(os.getenv("KEEPALIVE_DB_EVERY_SECONDS", str(6 * 3600)))
    stop = stop or asyncio.Event()
    last_db = 0.0
    log.info("keep-alive: pinging %s every %.0fs", url, interval)
    async with httpx.AsyncClient(timeout=10) as client:
        while not stop.is_set():
            try:
                r = await client.get(url, headers={"User-Agent": "zubaan-keepalive"})
                if r.status_code >= 400:
                    log.warning("keep-alive ping got HTTP %s", r.status_code)
            except Exception as e:                      # network blips must never kill the loop
                log.warning("keep-alive ping failed: %s", e)
            if time.monotonic() - last_db >= db_every:
                try:
                    await asyncio.to_thread(db.ping)
                    last_db = time.monotonic()
                except Exception as e:
                    log.warning("keep-alive db ping failed: %s", e)
            try:
                await asyncio.wait_for(stop.wait(), timeout=interval)
            except asyncio.TimeoutError:
                pass


class QuietPings(logging.Filter):
    """Keep `GET /ping` out of the access log (it would be 5,760 lines a day)."""

    def filter(self, record: logging.LogRecord) -> bool:
        return "/ping" not in record.getMessage()
