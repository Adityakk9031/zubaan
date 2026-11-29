"""Seed demo data.   python -m zubaan.seed --reset

Ramesh (worker, Odia) + Sharma ji (thekedar, Hindi)
  Deal 1 (older, sealed, fully paid): Rs 550/day, 55 confirmed work days
  Deal 2 (current, sealed): Rs 600/day, 10 days, Saturday payday, Rs 2000 advance cut Rs 200/day
         7 confirmed days + 1 day Ramesh logged alone (unconfirmed) + 1 leave + Rs 2000 paid
  => 62 confirmed work days in the last 12 months (BOCW bar)
Sunita (cook, Bengali) + Mrs. Gupta (employer, Hindi): ghar deal, Rs 6000/month, 2 paid leaves/month
Consent clips are short tones with fixture transcripts; both deals are really sealed (hash verifies).
"""
from __future__ import annotations

import argparse
import json
from datetime import date, datetime, timedelta, timezone

from . import db, seal, storage
from .mock import tone_wav


def _ts(d: date, hour: int = 9) -> str:
    return datetime(d.year, d.month, d.day, hour, tzinfo=timezone.utc).isoformat(timespec="microseconds")


def _workdays(start: date, n: int) -> list[date]:
    out, d = [], start
    while len(out) < n:
        if d.weekday() != 6:  # no Sundays
            out.append(d)
        d += timedelta(days=1)
    return out


def _recording(deal_id: int, party_id: int, kind: str, purpose: str | None, transcript: str, lang: str,
               when: date, hour: int) -> int:
    rid = db.insert("recordings", deal_id=deal_id, party_id=party_id, kind=kind, purpose=purpose,
                    audio_path="", transcript=transcript, language=lang, created_at=_ts(when, hour))
    key = f"deals/{deal_id}/{rid:05d}_{kind}{'_' + purpose if purpose else ''}.wav"
    storage.put(key, tone_wav(seconds=0.8, freq=330 + 40 * (rid % 5)))
    db.update("recordings", rid, audio_path=key)
    return rid


YES = {"hi": ("हाँ", "हाँ, मंज़ूर। मैं {name}।"), "od": ("ହଁ", "ହଁ, ମଞ୍ଜୁର। ମୁଁ {name}।"),
       "bn": ("হ্যাঁ", "হ্যাঁ, মঞ্জুর। আমি {name}।"), "en": ("yes", "Yes, agreed. I am {name}.")}


def _sealed_deal(worker: int, other: int, start: date, terms: dict, w_text: str, o_text: str,
                 mode: str = "site") -> int:
    wp, op = db.party(worker), db.party(other)
    wl, ol = wp["language"], op["language"]
    did = db.insert("deals", mode=mode, worker_id=worker, other_id=other, state="bihar", status="draft",
                    pending_json=json.dumps({"missing_fields": [], "mismatches": []}),
                    created_at=_ts(start, 8), updated_at=_ts(start, 8), **terms)
    _recording(did, worker, "consent", "notice", YES[wl][0], wl, start, 8)
    _recording(did, other, "consent", "notice", YES[ol][0], ol, start, 8)
    _recording(did, worker, "deal", None, w_text, wl, start, 8)
    _recording(did, other, "deal", None, o_text, ol, start, 8)
    db.update("deals", did, updated_at=_ts(start, 8))
    _recording(did, worker, "consent", "accept", YES[wl][1].format(name=wp["name"]), wl, start, 9)
    _recording(did, other, "consent", "accept", YES[ol][1].format(name=op["name"]), ol, start, 9)
    db.update("deals", did, status="sealed", seal_hash=seal.compute_hash(db.deal(did)))
    return did


def _entry(deal_id: int, type_: str, d: date, logged_by: int, confirmed: bool, amount: int | None = None) -> None:
    db.insert("ledger_entries", deal_id=deal_id, type=type_, amount=amount, date=d.isoformat(),
              confirmed_by_other=int(confirmed), logged_by=logged_by, created_at=_ts(d, 18))


def seed(reset: bool = False) -> None:
    if reset:
        db.reset()
    db.init()
    if db.one("SELECT id FROM parties LIMIT 1"):
        print("already seeded (use --reset)")
        return
    today = date.today()
    ramesh = db.insert("parties", name="Ramesh", role="worker", phone="+919000000001", language="od",
                       aadhaar_last4="4821")
    sharma = db.insert("parties", name="Sharma ji", role="thekedar", phone="+919000000002", language="hi")

    # Deal 1: older job, done and paid
    d1_start = today - timedelta(days=150)
    d1 = _sealed_deal(ramesh, sharma, d1_start,
                      dict(rate=550, rate_unit="day", days=55, payday="saturday", advance=0, advance_cut_per_day=0,
                           site="Boring Road, Patna", work_type="helper"),
                      "ଦିନକୁ ପାଞ୍ଚ ଶହ ପଚାଶ ଟଙ୍କା, ପଞ୍ଚାବନ ଦିନ।", "रोज़ साढ़े पाँच सौ, पचपन दिन का काम।")
    for d in _workdays(d1_start, 55):
        _entry(d1, "work_day", d, sharma, True)
    _entry(d1, "payment", d1_start + timedelta(days=70), ramesh, True, 550 * 55)

    # Deal 2: current job (the spec's seed deal)
    d2_start = today - timedelta(days=9)
    d2 = _sealed_deal(ramesh, sharma, d2_start,
                      dict(rate=600, rate_unit="day", days=10, payday="saturday", advance=2000, advance_cut_per_day=200,
                           site="Kankarbagh, Patna", work_type="masonry"),
                      "ମୁଁ ରମେଶ। ଶର୍ମା ଜୀ ମୋତେ ଦିନକୁ ଛଅ ଶହ ଟଙ୍କା ଦେବେ, ଦଶ ଦିନର କାମ। ଶନିବାର ଦିନ ପଇସା ମିଳିବ। "
                      "ଦୁଇ ହଜାର ଟଙ୍କା ଆଗୁଆ ନେଇଛି, ଦିନକୁ ଦୁଇ ଶହ କଟିବ।",
                      "रमेश को रोज़ के छह सौ रुपये देंगे, दस दिन का काम है। साइट कंकड़बाग, पटना। "
                      "दो हज़ार पेशगी दिया है, रोज़ दो सौ कटेगा।")
    days = [d2_start + timedelta(days=i) for i in range(9)]   # d2_start .. yesterday
    leave_day = days[3]
    worked = [d for d in days if d != leave_day]              # 8 days
    for d in worked[:-1]:
        _entry(d2, "work_day", d, sharma, True)               # 7 confirmed by Sharma ji
    _entry(d2, "work_day", worked[-1], ramesh, False)          # yesterday: Ramesh alone, unconfirmed
    _entry(d2, "leave", leave_day, ramesh, True, 1)
    _entry(d2, "payment", days[5], ramesh, True, 2000)

    # Deal 3: ghar mode — Sunita (cook, Bengali) for Mrs. Gupta (Hindi), monthly salary
    sunita = db.insert("parties", name="Sunita", role="worker", phone="+919000000003", language="bn",
                       aadhaar_last4="1937")
    gupta = db.insert("parties", name="Mrs. Gupta", role="employer", phone="+919000000004", language="hi")
    d3_start = today - timedelta(days=40)
    d3 = _sealed_deal(sunita, gupta, d3_start,
                      dict(rate=6000, rate_unit="month", days=None, payday="monthly", advance=3000,
                           advance_cut_per_day=1000, site="Rajendra Nagar, Patna", work_type="cooking",
                           leave_allowed_per_month=2),
                      "আমি সুনীতা। মাসে ছয় হাজার টাকা মাইনে, রান্নার কাজ। মাসে দুই দিন ছুটি।",
                      "सुनीता को महीने के छह हज़ार देंगे, खाना बनाने का काम। महीने में दो छुट्टी।", mode="ghar")
    for i in (5, 12, 19, 26, 33):                              # 5 leaves; 4 allowed over 2 months -> 1 extra
        _entry(d3, "leave", d3_start + timedelta(days=i), sunita, True, 1)
    _entry(d3, "payment", d3_start + timedelta(days=30), sunita, True, 5000)

    print(f"seeded: Ramesh={ramesh}, Sharma ji={sharma}, Sunita={sunita}, Mrs. Gupta={gupta}; deals {d1}, {d2}, {d3}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--reset", action="store_true", help="delete the database first")
    seed(ap.parse_args().reset)
