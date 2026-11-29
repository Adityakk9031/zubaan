"""Day-1 CLI: two audio files in -> JSON terms + mismatches out -> spoken audio files out.

  python -m zubaan.cli deal fixtures/audio/worker_ramesh.wav fixtures/audio/thekedar_sharma.wav
  python -m zubaan.cli deal W.wav T.wav --answer rate=fixtures/audio/answer_rate.wav \\
                                        --answer work_type=fixtures/audio/answer_work_type.wav
  python -m zubaan.cli stt some.wav
  python -m zubaan.cli say "ସବୁ ଠିକ୍ ଅଛି" --lang od --out hello.wav
"""
from __future__ import annotations

import argparse
import json
import logging
import sys
from pathlib import Path

from . import extract, mismatch, phrases, stt, tts, wages
from .config import get_settings
from .languages import NAMES, SUPPORTED


def _hr(title: str) -> None:
    print(f"\n── {title} " + "─" * max(0, 60 - len(title)))


def cmd_deal(a: argparse.Namespace) -> int:
    out = Path(a.out)
    script: list[dict] = []

    def speak(party: str, lang: str, kind: str, text: str) -> None:
        n = sum(1 for s in script if s["party"] == party) + 1
        path = out / "audio" / party / f"{n:02d}_{kind}.wav"
        tts.speak_to_file(text, lang, path)
        script.append({"party": party, "language": lang, "kind": kind, "file": str(path), "text": text})

    # 1. Transcribe both sides (auto language detect unless overridden)
    _hr("1. Speech to text")
    w = stt.transcribe(a.worker_audio, a.worker_lang)
    o = stt.transcribe(a.other_audio, a.other_lang)
    langs = {"worker": a.worker_lang or w.language, "other": a.other_lang or o.language}
    for who, t in (("worker", w), (a.other_role, o)):
        print(f"{who:9} [{NAMES[t.language]}]: {t.text}")

    # 2. Consent notice for each party, in their language (Flow 1)
    for party in ("worker", "other"):
        speak(party, langs[party], "consent", phrases.consent_notice(langs[party]))

    # 3. Extract each side's version, then merge
    _hr("2. Extract terms (LLM -> JSON)")
    ex = extract.extract_deal(w.text, o.text, mode=a.mode)
    terms = mismatch.merge(ex)
    print("worker said:", ex.worker.model_dump(exclude={"evidence"}, exclude_none=True))
    print("other said: ", ex.other.model_dump(exclude={"evidence"}, exclude_none=True))
    print("missing:    ", terms.missing_fields or "none")
    print("mismatches: ", [m.model_dump() for m in terms.mismatches] or "none")

    # 4. Apply follow-up answers given on the command line
    answers = dict(x.split("=", 1) for x in a.answer)
    if answers:
        _hr("3. Follow-up answers")
    for field, audio in answers.items():
        t = stt.transcribe(audio)
        value = extract.extract_field(field, t.text)
        print(f"{field}: '{t.text}' -> {value!r}")
        terms = mismatch.apply_answer(terms, field, value)

    # 5. Voice prompts: ask for missing fields, settle mismatches
    for field in terms.missing_fields:
        for party in ("worker", "other"):
            speak(party, langs[party], f"ask_{field}", phrases.ask_missing(field, langs[party]))
    for m in terms.mismatches:
        for party in ("worker", "other"):
            speak(party, langs[party], f"mismatch_{m.field}", phrases.mismatch_prompt(m, langs[party], a.other_role))

    # 6. Minimum-wage flag
    check = wages.check(terms.rate, terms.rate_unit, a.state)
    for party in ("worker", "other"):
        warn = phrases.min_wage_warning(check, langs[party])
        if warn:
            speak(party, langs[party], "min_wage", warn)

    # 7. Read back final terms (only once nothing is missing or disputed)
    complete = mismatch.is_complete(terms)
    if complete:
        for party in ("worker", "other"):
            speak(party, langs[party], "readback", phrases.read_back(terms, langs[party]))

    result = {
        "complete": complete,
        "terms": terms.model_dump(),
        "versions": {"worker": ex.worker.model_dump(), "other": ex.other.model_dump()},
        "transcripts": {"worker": w.to_dict(), "other": o.to_dict()},
        "languages": langs,
        "min_wage": vars(check),
        "audio": script,
    }
    out.mkdir(parents=True, exist_ok=True)
    (out / "terms.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), "utf-8")

    _hr("Result")
    print(json.dumps(terms.model_dump(), ensure_ascii=False, indent=2))
    print(f"\nminimum wage ({a.state}): {check.status}"
          + ("  <- fill minimum_wages.json from the official notification" if check.status == "not_configured" else ""))
    print("complete:", complete, "" if complete else "(answer the prompts with --answer field=audio.wav)")
    _hr("Audio written")
    for s in script:
        print(f"{s['file']}\n    {s['text']}")
    print(f"\nFull output: {out / 'terms.json'}")
    return 0


def cmd_stt(a: argparse.Namespace) -> int:
    print(json.dumps(stt.transcribe(a.audio, a.lang).to_dict(), ensure_ascii=False, indent=2))
    return 0


def cmd_say(a: argparse.Namespace) -> int:
    print(tts.speak_to_file(a.text, a.lang, a.out))
    return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="zubaan")
    ap.add_argument("-v", "--verbose", action="store_true")
    sub = ap.add_subparsers(dest="cmd", required=True)

    d = sub.add_parser("deal", help="two recordings -> terms JSON + spoken prompts")
    d.add_argument("worker_audio")
    d.add_argument("other_audio")
    d.add_argument("--out", default="out")
    d.add_argument("--mode", choices=["site", "ghar"], default="site")
    d.add_argument("--other-role", choices=["thekedar", "employer", "helper"], default="thekedar")
    d.add_argument("--state", default="bihar", help="key in minimum_wages.json")
    d.add_argument("--worker-lang", choices=SUPPORTED)
    d.add_argument("--other-lang", choices=SUPPORTED)
    d.add_argument("--answer", action="append", default=[], metavar="FIELD=AUDIO",
                   help="settle a missing/mismatched field with a recorded answer (repeatable)")
    d.set_defaults(fn=cmd_deal)

    s = sub.add_parser("stt", help="transcribe one file")
    s.add_argument("audio")
    s.add_argument("--lang", choices=SUPPORTED)
    s.set_defaults(fn=cmd_stt)

    t = sub.add_parser("say", help="speak text to a WAV file")
    t.add_argument("text")
    t.add_argument("--lang", choices=SUPPORTED, default="hi")
    t.add_argument("--out", default="out/say.wav")
    t.set_defaults(fn=cmd_say)

    a = ap.parse_args(argv)
    logging.basicConfig(level=logging.INFO if a.verbose else logging.WARNING, format="%(levelname)s %(message)s")
    if get_settings().mock:
        print("[MOCK=true: fixtures only, no API calls]")
    return a.fn(a)


if __name__ == "__main__":
    sys.exit(main())
