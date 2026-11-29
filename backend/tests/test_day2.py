import os

import pytest

if not os.getenv("TEST_DATABASE_URL"):
    pytest.skip("set TEST_DATABASE_URL to a throwaway Postgres to run DB tests", allow_module_level=True)

from datetime import date

from fastapi.testclient import TestClient

from zubaan import ledger, seed
from zubaan.api import app
from zubaan.mock import tone_wav

seed.seed(reset=True)
c = TestClient(app)
WAV = tone_wav()


def up(deal_id, party_id, kind, purpose=None, field=None, path=None):
    data = {"party_id": str(party_id), "kind": kind}
    if purpose:
        data["purpose"] = purpose
    if field:
        data["field"] = field
    url = path or f"/deals/{deal_id}/recordings"
    r = c.post(url, data=data, files={"file": ("clip.wav", WAV, "audio/wav")})
    assert r.status_code == 200, r.text
    return r.json()


def test_seed_balances_and_bocw_days():
    deals = {d["id"]: d for d in c.get("/deals").json()}
    b = deals[2]["balance"]
    # 8 days logged x 600 = 4800, cut 8 x 200 = 1600, paid 2000 -> 1200 due
    assert (b["days_worked"], b["days_confirmed"], b["earned"], b["advance_cut"], b["paid"], b["due"]) == \
           (8, 7, 4800, 1600, 2000, 1200)
    assert b["advance_remaining"] == 400 and b["due_confirmed_only"] == 800
    assert deals[1]["balance"]["due"] == 0
    assert deals[2]["seal_code"] and c.get("/deals/2/verify").json()["valid"]


def test_full_new_deal_flow():
    d = c.post("/deals", json={"worker_id": 1, "other_id": 2}).json()
    did = d["id"]
    assert c.get(f"/deals/{did}/notice", params={"party_id": 1}).json()["url"].startswith("/media/tts/")

    for pid in (1, 2):
        assert up(did, pid, "consent", "notice")["ok"]
    r = up(did, 1, "deal")
    assert "Sharma ji" in r["speech"]["text"]          # pass the phone
    up(did, 2, "deal")

    r = c.post(f"/deals/{did}/extract").json()
    assert r["deal"]["pending"]["missing_fields"] == ["work_type"]
    assert [m["field"] for m in r["deal"]["pending"]["mismatches"]] == ["rate"]
    types = [p["type"] for p in r["prompts"]]
    assert types == ["ask", "mismatch", "mismatch"]

    # sealing too early is refused
    assert c.post(f"/deals/{did}/seal").status_code == 409

    r = up(did, 2, "answer", field="rate")
    assert r["value"] == 600
    r = up(did, 1, "answer", field="work_type")
    assert r["deal"]["complete"] and [p["type"] for p in r["prompts"]] == ["readback", "readback"]
    assert "600" in r["prompts"][0]["speech"]["text"]

    for pid in (1, 2):
        last = up(did, pid, "consent", "accept")
    assert last["ready_to_seal"]
    s = c.post(f"/deals/{did}/seal").json()
    assert s["deal"]["status"] == "sealed" and len(s["seal_code"]) == 9
    assert c.get(f"/deals/{did}/verify").json()["valid"]
    # sealed terms can't change
    assert c.post(f"/deals/{did}/settle", json={"field": "rate", "value": 1}).status_code == 409


def test_terms_change_invalidates_earlier_accept():
    did = c.post("/deals", json={"worker_id": 1, "other_id": 2}).json()["id"]
    up(did, 1, "deal"); up(did, 2, "deal")
    c.post(f"/deals/{did}/extract")
    c.post(f"/deals/{did}/settle", json={"field": "rate", "value": 600})
    c.post(f"/deals/{did}/settle", json={"field": "work_type", "skip": True})
    up(did, 1, "consent", "accept"); up(did, 2, "consent", "accept")
    c.post(f"/deals/{did}/settle", json={"field": "work_type", "value": "masonry"})  # change after accept
    assert c.post(f"/deals/{did}/seal").status_code == 409


def test_hisab_voice_and_confirm():
    r = up(2, 1, "log", path="/deals/2/hisab/voice")        # mock: "आज काम किया" by Ramesh
    assert r["command"]["intent"] == "work_day" and r["entry"]["confirmed_by_other"] is False
    eid = r["entry"]["id"]
    assert c.post(f"/ledger/{eid}/confirm", json={"party_id": 1}).status_code == 403  # worker can't self-confirm
    assert c.post(f"/ledger/{eid}/confirm", json={"party_id": 2}).json()["entry"]["confirmed_by_other"]

    r = c.post("/deals/2/hisab", json={"party_id": 2, "type": "payment", "amount": 500}).json()
    assert r["entry"]["confirmed_by_other"] is False   # thekedar's payment claim needs worker's ok
    r = c.get("/deals/2/hisab", params={"party_id": 1}).json()
    assert "बाकी" not in r["speech"]["text"] and "ବାକି" in r["speech"]["text"]   # Odia for Ramesh


def test_rule_parser():
    t = date(2026, 11, 27)
    cases = {
        "aaj kaam kiya": ("work_day", None),
        "आज काम किया": ("work_day", None),
        "500 mile": ("payment", 500),
        "पाँच सौ मिले": ("payment", 500),
        "2 din chhutti": ("leave", 2),
        "peshgi diya 2000": ("advance", 2000),
        "दो हज़ार पेशगी दिया": ("advance", 2000),
        "kitna baaki hai?": ("balance", None),
        "peshgi kitna bacha?": ("advance_remaining", None),
        "ଆଜି କାମ କଲି": ("work_day", None),
        "৫০০ টাকা পেলাম": ("payment", 500),
        "কত বাকি আছে": ("balance", None),
    }
    for text, (intent, amount) in cases.items():
        cmd = ledger.parse_rules(text, t)
        assert (cmd.intent.value, cmd.amount) == (intent, amount), text
    assert ledger.parse_rules("kal kaam kiya", t).when == date(2026, 11, 26)
