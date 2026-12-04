"""Regressions found by the live end-to-end run against real Sarvam + Supabase (no DB needed here)."""
from zubaan import consent, phrases
from zubaan.schemas import DealExtraction, SpeakerVersion


def test_model_nulls_and_blanks_do_not_fail_validation():
    # sarvam-105b wrote null evidence and "" for unknown numbers; that used to reject the whole reply
    v = SpeakerVersion.model_validate({"rate": "", "days": "null", "leave_allowed_per_month": "",
                                       "work_type": "none", "evidence": {"site": None, "rate": "", "days": "das din"}})
    assert v.rate is None and v.days is None and v.leave_allowed_per_month is None and v.work_type is None
    assert v.evidence == {"days": "das din"}
    DealExtraction.model_validate({"worker": {"evidence": None}, "other": {}})


def test_work_type_synonyms_compare_equal():
    assert SpeakerVersion(work_type="Bricklaying").work_type == "masonry"
    assert SpeakerVersion(work_type="cook").work_type == "cooking"
    assert SpeakerVersion(work_type="tiling").work_type == "tiling"   # unknown words are kept as said


def test_manzoor_transliterations_count_as_yes():
    assert consent.heard_yes("ହଁ, Manjura, ମୁଁ Ramesh.")
    assert consent.heard_yes("haan manjur")
    assert not consent.heard_yes("nahi, manjur nahi")


def test_overpaid_phrase_exists_in_every_language():
    for lang in ("hi", "od", "bn", "en"):
        text = phrases.say("overpaid", lang, days=1, earned=600, cut=200, paid=500, extra=100)
        assert "100" in text and "-100" not in text
