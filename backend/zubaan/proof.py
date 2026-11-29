"""Flow 5: proof pack.

ZIP contents:
  audio/                 every deal / consent / answer clip (the sealed files, unchanged)
  transcripts.json       who said what, language, file, SHA-256
  terms.json             canonical terms (exactly what was hashed) + parties
  sha256.txt             the seal manifest, the seal hash, and how to re-check it
  summary.pdf            one page, Hindi + English
  bsa63_part_a.pdf       pre-filled template: Section 63 BSA certificate, Part A
  README.txt
"""
from __future__ import annotations

import hashlib
import io
import json
import zipfile
from pathlib import Path

from . import db, deals, ledger, seal, storage
from .documents import LABOURLINE, ZPdf
from .phrases import P, WEEKDAY_INDEX, WORK_TYPES

LABOURLINE_TEL = "18001800999"


def info(d: dict) -> dict:
    """Deal card + seal + consent clips (other party first, then the worker)."""
    w, o = deals.parties(d)
    recs = deals.recordings(d["id"])
    consents = [r for r in recs if r["kind"] == "consent"]
    consents.sort(key=lambda r: (0 if r["party_id"] == o["id"] else 1, 0 if r["purpose"] == "accept" else 1, r["id"]))
    names = {w["id"]: w, o["id"]: o}
    for r in recs:
        r["party"] = names.get(r["party_id"])
    return {"deal": deals.summary(d), "verify": seal.verify(d), "consent_clips": consents,
            "recordings": recs, "balance": ledger.balance(d).to_dict(),
            "labourline": {"label": LABOURLINE, "tel": LABOURLINE_TEL}}


def _sealed(d: dict) -> list[dict]:
    w, o = deals.parties(d)
    names = {w["id"]: w["name"], o["id"]: o["name"]}
    out = []
    for r in seal.sealed_recordings(d["id"]):
        out.append({**r, "party": names.get(r["party_id"]), "file": f"audio/{Path(r['audio_path']).name}",
                    "sha256": seal.file_sha256(r["audio_path"])})
    return out


def _payday(p: str | None) -> str | None:
    if not p:
        return None
    if p in WEEKDAY_INDEX:
        i = WEEKDAY_INDEX[p]
        return f"{P['hi']['weekday'][i]} · {P['en']['weekday'][i]}"
    return f"{P['hi']['payday_special'].get(p, p)} · {P['en']['payday_special'].get(p, p)}"


def summary_pdf(d: dict) -> bytes:
    w, o = deals.parties(d)
    t = deals.terms_of(d)
    b = ledger.balance(d)
    code = seal.seal_code(d["seal_hash"]) if d["seal_hash"] else "— (draft)"
    unit = {"day": "प्रति दिन · per day", "week": "प्रति सप्ताह · per week", "month": "प्रति माह · per month",
            "piece": "प्रति नग · per piece"}.get(t.rate_unit or "", "")
    work = t.work_type and (f"{t.work_type} · {WORK_TYPES.get(t.work_type.casefold(), {}).get('hi', '')}".strip(" ·"))

    pdf = ZPdf("Zubaan · सौदे का सबूत · Deal proof", f"Deal #{d['id']} · {d['mode']} · seal {code}")
    pdf.h2("दोनों पक्ष · Parties")
    pdf.rows([
        ("मज़दूर · Worker", f"{w['name']}  ({w['language']}, {w.get('phone') or '—'})"),
        ("ठेकेदार / मालिक · Thekedar / employer", f"{o['name']}  ({o['language']}, {o.get('phone') or '—'})"),
    ])
    pdf.h2("शर्तें · Terms")
    rows = [
        ("मज़दूरी · Wage", f"Rs {t.rate} {unit}" if t.rate is not None else None),
        ("दिन · Days", t.days),
        ("पैसे का दिन · Payday", _payday(t.payday)),
        ("पेशगी · Advance", f"Rs {t.advance}" if t.advance is not None else None),
        ("कटौती · Advance cut" + (" / month" if d["mode"] == "ghar" else " / day"),
         f"Rs {t.advance_cut_per_day}" if t.advance_cut_per_day is not None else None),
        ("जगह · Site", t.site),
        ("काम · Work", work),
    ]
    if d["mode"] == "ghar" or t.leave_allowed_per_month is not None:
        rows.append(("छुट्टी / माह · Paid leave / month", t.leave_allowed_per_month))
    pdf.rows(rows)

    pdf.h2("सील · Seal")
    pdf.rows([("सील कोड · Seal code", code), ("SHA-256", d["seal_hash"] or "—"),
              ("बना · Created", d["created_at"][:19].replace("T", " ") + " UTC")])

    pdf.h2("हिसाब (आज तक) · Hisab (to date)")
    pdf.rows([
        ("काम के दिन (पक्के) · Days worked (confirmed)", f"{b.days_worked} ({b.days_confirmed})"),
        ("बने · Earned", f"Rs {b.earned}" if b.earned is not None else None),
        ("मिले · Paid", f"Rs {b.paid}"),
        ("पेशगी बची · Advance left", f"Rs {b.advance_remaining}"),
        ("बाकी · Due", f"Rs {b.due}" if b.due is not None else None),
    ])

    pdf.h2("सहमति रिकॉर्डिंग · Consent recordings")
    for r in _sealed(d):
        if r["kind"] != "consent":
            continue
        pdf.para(f"{r['party']} · {r['purpose']} · {r['created_at'][:19].replace('T', ' ')} UTC · “{r['transcript'] or ''}”", 9)
    pdf.boxed("मदद चाहिए? / Need help?  " + LABOURLINE + "  (मुफ़्त · toll-free)")
    return pdf.bytes()


def bsa63_part_a_pdf(d: dict) -> bytes:
    """Template only; the prescribed wording is in the Schedule to the Bharatiya Sakshya Adhiniyam, 2023."""
    recs = _sealed(d)
    pdf = ZPdf("Certificate — Section 63, Bharatiya Sakshya Adhiniyam, 2023",
               "Part A (to be filled by the party producing the electronic record) · TEMPLATE")
    pdf.boxed("TEMPLATE, NOT LEGAL ADVICE. The exact form and wording of this certificate are prescribed in the "
              "Schedule to the Bharatiya Sakshya Adhiniyam, 2023. Copy the details below into the prescribed form "
              f"and get it checked by a lawyer or free legal aid ({LABOURLINE}).\n"
              "यह केवल नमूना है। निर्धारित फ़ॉर्म में भरकर वकील / मुफ़्त कानूनी सहायता से जाँच करवाएँ।")
    pdf.h2("1. Person producing the record")
    pdf.rows([("Full name", "______________________________"),
              ("Parent / spouse name", "______________________________"),
              ("Address", "______________________________"),
              ("Relation to the record", "Party to the deal (worker / contractor / employer)")])
    pdf.h2("2. The electronic record (pre-filled)")
    pdf.rows([("Description", f"Audio recordings and agreed terms of Zubaan deal #{d['id']}"),
              ("Created with", "Zubaan app on a mobile phone; stored on the Zubaan server"),
              ("Device make / model", "______________________________"),
              ("Seal code / hash algorithm", f"{seal.seal_code(d['seal_hash']) if d['seal_hash'] else '—'} / SHA-256"),
              ("Seal hash (whole pack)", d["seal_hash"] or "—")])
    pdf.font(8.5, True)
    pdf.cell(0, 6, "Files and SHA-256 values", new_x="LMARGIN", new_y="NEXT")
    pdf.font(7.5)
    for r in recs:
        pdf.multi_cell(0, 4.2, pdf.t(f"{r['file']}  ·  {r['party']}  ·  {r['kind']}/{r['purpose'] or '-'}  ·  {r['sha256']}"),
                       new_x="LMARGIN", new_y="NEXT")
    pdf.multi_cell(0, 4.2, f"terms.json  ·  {hashlib.sha256(seal.canonical_terms(d).encode()).hexdigest()}",
                   new_x="LMARGIN", new_y="NEXT")
    pdf.h2("3. Statements (tick and complete)")
    for line in [
        "[  ] The device was in my lawful control and used regularly during the period of creation.",
        "[  ] The record was produced in the ordinary course of using the device and the app.",
        "[  ] The device worked properly during that period (or: details of any problem: ____________ ).",
        "[  ] The copies produced are true reproductions of the original records (hashes above match).",
    ]:
        pdf.para(line, 9.5)
    pdf.ln(6)
    pdf.signature("Signature", "Name, date, time, place")
    return pdf.bytes()


def zip_bytes(d: dict) -> bytes:
    recs = _sealed(d)
    w, o = deals.parties(d)
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for r in recs:
            z.writestr(r["file"], storage.get(r["audio_path"]))
        z.writestr("transcripts.json", json.dumps([
            {k: r[k] for k in ("id", "party", "kind", "purpose", "language", "transcript", "file", "sha256", "created_at")}
            for r in recs], ensure_ascii=False, indent=2))
        z.writestr("terms.json", json.dumps({
            "canonical_terms": json.loads(seal.canonical_terms(d)),
            "parties": {"worker": w, "other": o}, "status": d["status"],
            "seal_code": seal.seal_code(d["seal_hash"]) if d["seal_hash"] else None,
        }, ensure_ascii=False, indent=2))
        z.writestr("sha256.txt", (
            "Zubaan seal\n===========\n"
            f"seal_hash: {d['seal_hash'] or '(not sealed)'}\n"
            f"seal_code: {seal.seal_code(d['seal_hash']) if d['seal_hash'] else '-'}\n\n"
            "Manifest (one line per recording: id:kind:purpose:sha256(file), then terms:sha256(canonical terms JSON)).\n"
            "seal_hash = SHA-256 of this manifest text exactly as below (each line ends with \\n).\n"
            "canonical terms JSON = terms.json -> canonical_terms, serialised with sorted keys, no spaces, UTF-8.\n\n"
            + seal.manifest(d)))
        z.writestr("summary.pdf", summary_pdf(d))
        z.writestr("bsa63_part_a.pdf", bsa63_part_a_pdf(d))
        z.writestr("README.txt", (
            f"Zubaan proof pack — deal #{d['id']} ({w['name']} / {o['name']})\n\n"
            "audio/            original recordings (deal, consent 'haan', answers)\n"
            "transcripts.json  what was heard in each recording\n"
            "terms.json        the agreed terms\n"
            "sha256.txt        fingerprints: recompute them to show nothing was changed\n"
            "summary.pdf       one-page summary (Hindi + English)\n"
            "bsa63_part_a.pdf  template for the Section 63 BSA certificate, Part A\n\n"
            f"Help: {LABOURLINE}\n"))
    return buf.getvalue()
