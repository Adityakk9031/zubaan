import json
import os

os.environ["MOCK"] = "true"

from zubaan import cache, extract, mismatch, phrases, wages  # noqa: E402
from zubaan.schemas import DealExtraction, SpeakerVersion, Terms  # noqa: E402


def test_merge_missing_and_mismatch():
    ex = DealExtraction(
        worker=SpeakerVersion(rate=600, rate_unit="day", days=10, site="Patna"),
        other=SpeakerVersion(rate=550, rate_unit="day", site="Kankarbagh, Patna"),
    )
    t = mismatch.merge(ex)
    assert t.rate is None and [m.field for m in t.mismatches] == ["rate"]
    assert t.days == 10                       # one side only -> taken
    assert t.site == "Kankarbagh, Patna"      # containment -> more specific kept
    assert set(t.missing_fields) == {"payday", "advance", "advance_cut_per_day", "work_type"}

    t = mismatch.apply_answer(t, "rate", 600)
    assert t.rate == 600 and not t.mismatches


def test_guard_drops_value_without_evidence():
    text = "रोज़ दो सौ कटेगा"
    v = SpeakerVersion(advance_cut_per_day=200, payday="sunday",
                       evidence={"advance_cut_per_day": "रोज़ दो सौ कटेगा", "payday": "रविवार को"})
    g = extract._guard(v, text, "other")
    assert g.advance_cut_per_day == 200 and g.payday is None


def test_payday_normalised():
    assert Terms(payday="Shanivar").payday == "saturday"
    assert Terms(payday="every day").payday == "daily"


def test_full_mock_flow_reaches_seed_terms():
    ex = extract.extract_deal("ମୁଁ ରମେଶ। ଶର୍ମା ଜୀ ମୋତେ ଦିନକୁ ଛଅ ଶହ ଟଙ୍କା ଦେବେ, ଦଶ ଦିନର କାମ। ଶନିବାର ଦିନ ପଇସା ମିଳିବ। "
                              "ଦୁଇ ହଜାର ଟଙ୍କା ଆଗୁଆ ନେଇଛି, ଦିନକୁ ଦୁଇ ଶହ କଟିବ।",
                              "रमेश को रोज़ के साढ़े पाँच सौ रुपये देंगे, दस दिन का काम है। साइट कंकड़बाग, पटना। "
                              "दो हज़ार पेशगी दिया है, रोज़ दो सौ कटेगा।")
    assert ex.other.payday is None  # invented value in fixture was dropped
    t = mismatch.merge(ex)
    assert t.payday == "saturday"
    assert t.missing_fields == ["work_type"] and [m.field for m in t.mismatches] == ["rate"]
    t = mismatch.apply_answer(t, "rate", extract.extract_field("rate", "ठीक है, छह सौ रुपये रोज़ देंगे।"))
    t = mismatch.apply_answer(t, "work_type", extract.extract_field("work_type", "ଚିନା କାମ, ଇଟା ଗୁନ୍ଥିବା।"))
    assert mismatch.is_complete(t)
    assert (t.rate, t.days, t.advance, t.advance_cut_per_day) == (600, 10, 2000, 200)
    for lang in ("hi", "od", "bn", "en"):
        assert "600" in phrases.read_back(t, lang)


def test_min_wage(tmp_path, monkeypatch):
    table = {"bihar": {"names": {"hi": "बिहार"}, "rates": {"unskilled": {"day": 700, "month": None}}}}
    p = tmp_path / "mw.json"
    p.write_text(json.dumps(table))
    monkeypatch.setattr(wages, "_table", lambda: table)
    c = wages.check(600, "day", "bihar")
    assert c.status == "below" and c.minimum == 700
    assert "बिहार" in phrases.min_wage_warning(c, "hi")
    assert wages.check(600, "month", "bihar").status == "not_configured"


def test_cache_key_stable_and_roundtrip(tmp_path, monkeypatch):
    assert cache.make_key("a", b"b", {"x": 1}) == cache.make_key("a", b"b", {"x": 1})
    assert cache.make_key("ab", "c") != cache.make_key("a", "bc")
    monkeypatch.setattr(cache, "_path", lambda ns, k, ext: tmp_path / f"{ns}_{k}.{ext}")
    cache.set_json("t", "k", {"v": 1})
    assert cache.get_json("t", "k") == {"v": 1}
