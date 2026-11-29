"""Seal a deal: SHA-256 over every audio file (deal + consent clips) and the terms JSON.

Manifest (what is hashed, in this order):
  for each recording sorted by id:  "<id>:<kind>:<purpose>:<sha256 of file bytes>\n"
  then:                              "terms:<sha256 of canonical terms JSON>\n"
seal_hash = sha256(manifest). Anyone with the files can recompute it.
Seal code = 8 digits from the hash, e.g. "4821-0937" (digits are easier to read aloud).
"""
from __future__ import annotations

import hashlib
import json

from . import db, storage


def canonical_terms(deal: dict) -> str:
    terms = db.deal_terms(deal)
    terms.update(mode=deal["mode"], worker_id=deal["worker_id"], other_id=deal["other_id"])
    return json.dumps(terms, sort_keys=True, ensure_ascii=False, separators=(",", ":"))


def file_sha256(key: str) -> str:
    """SHA-256 of a stored recording (works for local files and Supabase-stored blobs)."""
    return hashlib.sha256(storage.get(key)).hexdigest()


def sealed_recordings(deal_id: int) -> list[dict]:
    return db.all_("SELECT * FROM recordings WHERE deal_id=? AND kind IN ('deal','consent','answer') ORDER BY id",
                   deal_id)


def manifest(deal: dict) -> str:
    lines = [f"{r['id']}:{r['kind']}:{r['purpose'] or ''}:{file_sha256(r['audio_path'])}"
             for r in sealed_recordings(deal["id"])]
    lines.append("terms:" + hashlib.sha256(canonical_terms(deal).encode("utf-8")).hexdigest())
    return "\n".join(lines) + "\n"


def compute_hash(deal: dict) -> str:
    return hashlib.sha256(manifest(deal).encode("utf-8")).hexdigest()


def seal_code(seal_hash: str) -> str:
    n = int(seal_hash[:16], 16) % 100_000_000
    s = f"{n:08d}"
    return f"{s[:4]}-{s[4:]}"


def spoken_code(code: str) -> str:
    """'4821-0937' -> '4 8 2 1, 0 9 3 7' so TTS reads digit by digit."""
    return ", ".join(" ".join(part) for part in code.split("-"))


def verify(deal: dict) -> dict:
    if not deal.get("seal_hash"):
        return {"sealed": False, "valid": False}
    try:
        now = compute_hash(deal)
    except FileNotFoundError as e:
        return {"sealed": True, "valid": False, "error": f"missing file: {e.filename}"}
    return {"sealed": True, "valid": now == deal["seal_hash"], "seal_hash": deal["seal_hash"],
            "recomputed": now, "seal_code": seal_code(deal["seal_hash"])}
