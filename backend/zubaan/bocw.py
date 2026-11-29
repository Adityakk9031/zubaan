"""Flow 4: BOCW 90-day work certificate.

Counts CONFIRMED work days for a worker across all their deals in the last 12 months
(a date worked on two deals counts once). At 90+ a pre-filled certificate PDF can be made.

The fields follow what the Bihar BOCW Welfare Board's 90-day certificate asks for. The layout is
ours, not the official form: the PDF says so and asks the user to check it before submitting.
"""
from __future__ import annotations

from datetime import date, timedelta

from . import db, seal
from .documents import ZPdf
from .phrases import WORK_TYPES

TARGET = 90


def progress(worker_id: int, today: date | None = None) -> dict:
    today = today or date.today()
    since = today - timedelta(days=365)
    worker = db.party(worker_id)
    if not worker:
        raise LookupError("worker not found")
    rows = db.all_(
        "SELECT e.date, e.deal_id FROM ledger_entries e JOIN deals d ON d.id = e.deal_id "
        "WHERE d.worker_id=? AND e.type='work_day' AND e.confirmed_by_other=1 AND e.date BETWEEN ? AND ? "
        "ORDER BY e.date", worker_id, since.isoformat(), today.isoformat())
    dates = sorted({r["date"] for r in rows})
    by_deal: dict[int, list[str]] = {}
    for r in rows:
        by_deal.setdefault(r["deal_id"], []).append(r["date"])
    deals = []
    for did, ds in by_deal.items():
        d = db.deal(did)
        other = db.party(d["other_id"])
        deals.append({"deal_id": did, "other": other["name"], "site": d["site"], "work_type": d["work_type"],
                      "mode": d["mode"], "days": len(set(ds)), "first": min(ds), "last": max(ds),
                      "seal_code": seal.seal_code(d["seal_hash"]) if d["seal_hash"] else None, "dates": sorted(set(ds))})
    return {"worker": worker, "days": len(dates), "target": TARGET, "eligible": len(dates) >= TARGET,
            "first": dates[0] if dates else None, "last": dates[-1] if dates else None,
            "window": {"from": since.isoformat(), "to": today.isoformat()}, "deals": deals}


def _work_label(w: str | None) -> str:
    if not w:
        return "—"
    hi = WORK_TYPES.get(w.casefold(), {}).get("hi")
    return f"{w} · {hi}" if hi else w


def certificate_pdf(worker_id: int, preview: bool = False) -> bytes:
    p = progress(worker_id)
    if not p["eligible"] and not preview:
        raise ValueError(f"only {p['days']} of {TARGET} confirmed days")
    w = p["worker"]
    site_deals = [d for d in p["deals"] if d["mode"] == "site"] or p["deals"]

    pdf = ZPdf("90 दिन कार्य प्रमाण पत्र · 90-Day Work Certificate",
               "भवन एवं अन्य सन्निर्माण कर्मकार (BOCW) · Building & Other Construction Worker")
    if not p["eligible"]:
        pdf.watermark(f"DRAFT  {p['days']}/{TARGET}")

    pdf.boxed("यह फ़ॉर्म बिहार BOCW कल्याण बोर्ड के 90-दिन प्रमाण पत्र में माँगी गई जानकारी से पहले से भरा गया है। "
              "जमा करने से पहले मौजूदा सरकारी फ़ॉर्म से मिलान करें।\n"
              "Pre-filled with the details asked for in the Bihar BOCW Welfare Board 90-day certificate. "
              "This is not the official form: check it against the current official format before submitting.")

    pdf.h2("श्रमिक · Worker")
    pdf.rows([
        ("नाम · Name", w["name"]),
        ("आधार (अंतिम 4 अंक) · Aadhaar (last 4 only)", f"XXXX XXXX {w.get('aadhaar_last4') or '____'}"),
        ("मोबाइल · Mobile", w.get("phone")),
    ])

    pdf.h2("काम का ब्योरा · Work details")
    pdf.rows([
        ("कार्य स्थल · Work site(s)", "; ".join(dict.fromkeys(d["site"] or "—" for d in site_deals))),
        ("काम का प्रकार · Type of work", "; ".join(dict.fromkeys(_work_label(d["work_type"]) for d in site_deals))),
        ("ठेकेदार / नियोजक · Contractor / employer", "; ".join(dict.fromkeys(d["other"] for d in site_deals))),
        ("अवधि · Period", f"{p['first'] or '—'}  →  {p['last'] or '—'}"),
        ("पिछले 12 महीनों में कुल दिन · Total days in last 12 months", f"{p['days']}"),
        ("Zubaan सील कोड · Zubaan seal codes", ", ".join(d["seal_code"] for d in p["deals"] if d["seal_code"]) or "—"),
    ])

    pdf.h2("प्रमाणन · Certification")
    pdf.para("मैं प्रमाणित करता/करती हूँ कि ऊपर लिखे श्रमिक ने ऊपर दी गई अवधि में मेरे अधीन / हमारे सदस्य के रूप में "
             f"{p['days']} दिन निर्माण कार्य किया।")
    pdf.para(f"I certify that the worker named above did {p['days']} days of construction work under me / as our "
             "member during the period shown.", color=(80, 74, 64))
    pdf.ln(4)
    y = pdf.get_y()
    pdf.signature("ठेकेदार / नियोजक · Contractor / Employer", "नाम, मोबाइल, तारीख · Name, mobile, date")
    pdf.signature("या पंजीकृत ट्रेड यूनियन · or Registered Trade Union", "नाम, पंजीकरण सं., मुहर · Name, reg. no., seal")
    pdf.set_xy(pdf.l_margin, y + 36)
    pdf.signature("श्रमिक के हस्ताक्षर / अंगूठा · Worker signature / thumb", "")

    # appendix: every confirmed date, grouped by deal
    pdf.add_page()
    pdf.h2("परिशिष्ट: पक्के कार्य दिवस · Annexure: confirmed work days")
    for d in p["deals"]:
        pdf.font(10, True)
        pdf.multi_cell(0, 6, pdf.t(f"{d['other']} · {d['site'] or '—'} · {d['days']} दिन/days"
                                   + (f" · seal {d['seal_code']}" if d["seal_code"] else "")),
                       new_x="LMARGIN", new_y="NEXT")
        pdf.font(8.5, False, (80, 74, 64))
        pdf.multi_cell(0, 4.6, pdf.t(", ".join(x[5:] for x in d["dates"])), new_x="LMARGIN", new_y="NEXT")
        pdf.ln(2)
    return pdf.bytes()
