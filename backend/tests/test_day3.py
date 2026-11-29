import os

import pytest

if not os.getenv("TEST_DATABASE_URL"):
    pytest.skip("set TEST_DATABASE_URL to a throwaway Postgres to run DB tests", allow_module_level=True)

import hashlib
import io
import json
import zipfile
from datetime import date, timedelta

from fastapi.testclient import TestClient

from zubaan import db, ledger, seed
from zubaan.api import app
from zubaan.mock import tone_wav

c = TestClient(app)
WAV = tone_wav()


@pytest.fixture(autouse=True, scope="module")
def fresh():
    seed.seed(reset=True)


def up(deal_id, party_id, kind, purpose=None, field=None):
    data = {"party_id": str(party_id), "kind": kind}
    if purpose:
        data["purpose"] = purpose
    if field:
        data["field"] = field
    r = c.post(f"/deals/{deal_id}/recordings", data=data, files={"file": ("clip.wav", WAV, "audio/wav")})
    assert r.status_code == 200, r.text
    return r.json()


# ── ghar mode ───────────────────────────────────────────────────────────

def test_ghar_balance_monthly_with_leave_rule():
    b = c.get("/deals/3").json()["balance"]
    # 41 days elapsed -> 2 months; 5 leaves vs 4 allowed -> 1 extra day = 200 cut
    assert (b["leave_days"], b["extra_leave_days"], b["leave_deduction"]) == (5, 1, 200)
    assert b["earned"] == 41 * 200 - 200                   # 6000/30 = 200 per day
    assert b["advance_cut"] == 2000 and b["advance_remaining"] == 1000
    assert b["due"] == 8000 - 2000 - 5000
    text = c.get("/deals/3/hisab", params={"party_id": 3}).json()["speech"]["text"]
    assert "বাকি" in text and "ছুটি নিয়মের বেশি" in text   # Bengali for Sunita, with the extra-leave note


def test_ghar_new_deal_flow():
    did = c.post("/deals", json={"worker_id": 3, "other_id": 4, "mode": "ghar"}).json()["id"]
    up(did, 3, "deal"); up(did, 4, "deal")
    r = c.post(f"/deals/{did}/extract").json()
    assert r["deal"]["pending"]["missing_fields"] == []          # days/site not required in ghar mode
    assert [m["field"] for m in r["deal"]["pending"]["mismatches"]] == ["leave_allowed_per_month"]
    r = up(did, 4, "answer", field="leave_allowed_per_month")
    assert r["value"] == 2 and r["deal"]["complete"]
    rb = [p for p in r["prompts"] if p["type"] == "readback"]
    assert "মাসে 2 দিন ছুটি" in rb[0]["speech"]["text"]         # Sunita hears the leave rule in Bengali
    assert "हर महीने पेशगी में से 1000" in rb[1]["speech"]["text"]  # Mrs. Gupta: monthly cut, Hindi
    up(did, 3, "consent", "accept"); up(did, 4, "consent", "accept")
    assert c.post(f"/deals/{did}/seal").json()["deal"]["status"] == "sealed"


# ── BOCW ────────────────────────────────────────────────────────────────

def test_bocw_progress_and_certificate():
    p = c.get("/parties/1/bocw").json()
    assert (p["days"], p["target"], p["eligible"]) == (62, 90, False)
    assert c.get("/parties/1/bocw/certificate.pdf").status_code == 409
    r = c.get("/parties/1/bocw/certificate.pdf", params={"preview": True})
    assert r.status_code == 200 and r.content[:4] == b"%PDF"

    # 28 more confirmed days on the current deal -> 90 -> real certificate
    start = date.today() - timedelta(days=360)   # before both seeded deals: no overlapping dates
    for i in range(28):
        db.insert("ledger_entries", deal_id=2, type="work_day", date=(start + timedelta(days=i)).isoformat(),
                  confirmed_by_other=1, logged_by=2, created_at=db.now())
    p = c.get("/parties/1/bocw").json()
    assert p["days"] == 90 and p["eligible"]
    assert c.get("/parties/1/bocw/certificate.pdf").content[:4] == b"%PDF"


def test_unconfirmed_days_do_not_count_for_bocw():
    before = c.get("/parties/3/bocw").json()["days"]
    c.post("/deals/3/hisab", json={"party_id": 3, "type": "work_day"})   # worker alone -> unconfirmed
    assert c.get("/parties/3/bocw").json()["days"] == before


# ── proof pack ──────────────────────────────────────────────────────────

def test_proof_info_other_party_first():
    p = c.get("/deals/2/proof").json()
    clips = p["consent_clips"]
    assert clips[0]["party_id"] == 2 and clips[0]["purpose"] == "accept"   # Sharma ji's "haan, manzoor" first
    assert p["verify"]["valid"] and p["labourline"]["tel"] == "18001800999"


def test_proof_zip_contents_and_seal_recomputes():
    r = c.get("/deals/2/proof.zip")
    assert r.status_code == 200
    z = zipfile.ZipFile(io.BytesIO(r.content))
    names = set(z.namelist())
    assert {"transcripts.json", "terms.json", "sha256.txt", "summary.pdf", "bsa63_part_a.pdf", "README.txt"} <= names
    audio = [n for n in names if n.startswith("audio/")]
    assert len(audio) == 6

    # anyone can recompute the seal from the pack alone
    transcripts = json.loads(z.read("transcripts.json"))
    terms = json.loads(z.read("terms.json"))["canonical_terms"]
    lines = []
    for t in sorted(transcripts, key=lambda t: t["id"]):
        assert hashlib.sha256(z.read(t["file"])).hexdigest() == t["sha256"]
        lines.append(f"{t['id']}:{t['kind']}:{t['purpose'] or ''}:{t['sha256']}")
    canon = json.dumps(terms, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    lines.append("terms:" + hashlib.sha256(canon.encode()).hexdigest())
    recomputed = hashlib.sha256(("\n".join(lines) + "\n").encode()).hexdigest()
    assert recomputed == c.get("/deals/2").json()["seal_hash"]
    assert z.read("summary.pdf")[:4] == b"%PDF"


def test_ghar_balance_unit():
    deal = {"id": 0, "mode": "ghar", "rate": 3000, "rate_unit": "month", "advance": 0, "advance_cut_per_day": 0,
            "leave_allowed_per_month": 4, "created_at": "2026-11-01T00:00:00+00:00"}
    b = ledger.ghar_balance(deal, [], today=date(2026, 11, 30))
    assert b.earned == 3000 and b.due == 3000
