"""Everything Zubaan says aloud, per language (hi / od / bn / en).

Numbers are written as digits; Bulbul reads them in the target language.
Every number is said twice ("600 ... 600 — sahi hai?") so it's easy to catch.

NOTE: Odia and Bengali strings should be reviewed by a native speaker before field use.
"""
from __future__ import annotations

from .schemas import TERM_FIELDS, DealTerms, Mismatch
from .wages import WageCheck, state_name

P: dict[str, dict] = {
    "hi": {
        "consent": "यह बात रिकॉर्ड होगी, सिर्फ़ आपके हिसाब के लिए। ठीक है तो 'हाँ' बोलिए।",
        "ask": {
            "rate": "मज़दूरी कितनी है? कितने रुपये?",
            "rate_unit": "पैसा रोज़ के हिसाब से है, या महीने के हिसाब से?",
            "days": "कितने दिन का काम है?",
            "payday": "पैसा किस दिन मिलेगा?",
            "advance": "कोई पेशगी दी है? कितनी?",
            "advance_cut_per_day": "पेशगी में से रोज़ कितना कटेगा?",
            "site": "काम कहाँ है? साइट का नाम बताइए।",
            "work_type": "काम क्या है? जैसे चिनाई, मिट्टी, पेंट?",
            "leave_allowed_per_month": "महीने में कितनी छुट्टी मिलेगी, बिना पैसा कटे?",
        },
        "label": {
            "rate": "मज़दूरी", "rate_unit": "हिसाब", "days": "दिन", "payday": "पैसे का दिन",
            "advance": "पेशगी", "advance_cut_per_day": "रोज़ की कटौती", "site": "जगह", "work_type": "काम", "leave_allowed_per_month": "छुट्टी का नियम",
        },
        "role": {"worker": "मज़दूर", "thekedar": "ठेकेदार", "employer": "मालिक", "helper": "हेल्पर"},
        "mismatch": "{label} पर दो बातें हैं। {r1} ने कहा: {v1}। {r2} ने कहा: {v2}। आप दोनों मिलकर एक बात बताइए।",
        "money": "{n} रुपये", "count_days": "{n} दिन",
        "unit": {"day": "रोज़ के", "week": "हफ़्ते के", "month": "महीने के", "piece": "हर नग के"},
        "unit_word": {"day": "रोज़", "week": "हफ़्ता", "month": "महीना", "piece": "नग"},
        "weekday": ["सोमवार", "मंगलवार", "बुधवार", "गुरुवार", "शुक्रवार", "शनिवार", "रविवार"],
        "payday_special": {"daily": "रोज़", "weekly": "हर हफ़्ते", "monthly": "हर महीने", "end_of_work": "काम ख़त्म होने पर"},
        "rb_intro": "अब सौदा ध्यान से सुनिए।",
        "rb_rate": "मज़दूरी {rate} रुपये {unit}। {rate} — सही है?",
        "rb_rate_nounit": "मज़दूरी {rate} रुपये। {rate} — सही है?",
        "rb_days": "{days} दिन का काम। {days} दिन — सही है?",
        "rb_payday": "पैसा मिलेगा: {payday}।",
        "rb_advance": "पेशगी {advance} रुपये। {advance} — सही है?",
        "rb_cut": "हर दिन पेशगी में से {cut} रुपये कटेंगे। {cut} — सही है?",
        "rb_site": "जगह: {site}।",
        "rb_work": "काम: {work}।",
        "rb_leave": "महीने में {n} छुट्टी, बिना पैसा कटे। {n} — सही है?",
        "rb_cut_month": "हर महीने पेशगी में से {cut} रुपये कटेंगे। {cut} — सही है?",
        "ask_cut_month": "पेशगी में से हर महीने कितना कटेगा?",
        "rb_outro": "सब सही है, तो बोलिए 'हाँ, मंज़ूर' और अपना नाम।",
        "min_wage": "ध्यान दीजिए: यह रेट {state} के न्यूनतम वेतन से कम है। न्यूनतम वेतन {min} रुपये है। {min}।",
    },
    "od": {
        "consent": "ଏହି କଥା ରେକର୍ଡ ହେବ, କେବଳ ଆପଣଙ୍କ ହିସାବ ପାଇଁ। ଠିକ୍ ଅଛି ତ 'ହଁ' କୁହନ୍ତୁ।",
        "ask": {
            "rate": "ମଜୁରି କେତେ? କେତେ ଟଙ୍କା?",
            "rate_unit": "ପଇସା ଦିନ ହିସାବରେ, ନା ମାସ ହିସାବରେ?",
            "days": "କେତେ ଦିନର କାମ?",
            "payday": "ପଇସା କେଉଁ ଦିନ ମିଳିବ?",
            "advance": "କିଛି ଆଗୁଆ ପଇସା ମିଳିଛି କି? କେତେ?",
            "advance_cut_per_day": "ଆଗୁଆରୁ ଦିନକୁ କେତେ କଟିବ?",
            "site": "କାମ କେଉଁଠି? ସାଇଟ୍‌ର ନାଁ କୁହନ୍ତୁ।",
            "work_type": "କି କାମ? ଯେମିତି ଚିନା କାମ, ମାଟି କାମ, ରଙ୍ଗ?",
            "leave_allowed_per_month": "ମାସକୁ କେତେ ଦିନ ଛୁଟି ମିଳିବ, ଦରମା ନ କଟି?",
        },
        "label": {
            "rate": "ମଜୁରି", "rate_unit": "ହିସାବ", "days": "ଦିନ", "payday": "ପଇସା ଦିନ",
            "advance": "ଆଗୁଆ", "advance_cut_per_day": "ଦିନକୁ କଟା", "site": "ଜାଗା", "work_type": "କାମ", "leave_allowed_per_month": "ଛୁଟି ନିୟମ",
        },
        "role": {"worker": "ଶ୍ରମିକ", "thekedar": "ଠିକାଦାର", "employer": "ମାଲିକ", "helper": "ହେଲ୍ପର"},
        "mismatch": "{label} ବିଷୟରେ ଦୁଇଟି କଥା ଅଛି। {r1} କହିଲେ: {v1}। {r2} କହିଲେ: {v2}। ଦୁହେଁ ମିଶି ଗୋଟିଏ କଥା କୁହନ୍ତୁ।",
        "money": "{n} ଟଙ୍କା", "count_days": "{n} ଦିନ",
        "unit": {"day": "ଦିନକୁ", "week": "ସପ୍ତାହକୁ", "month": "ମାସକୁ", "piece": "ଖଣ୍ଡ ପିଛା"},
        "unit_word": {"day": "ଦିନ", "week": "ସପ୍ତାହ", "month": "ମାସ", "piece": "ଖଣ୍ଡ"},
        "weekday": ["ସୋମବାର", "ମଙ୍ଗଳବାର", "ବୁଧବାର", "ଗୁରୁବାର", "ଶୁକ୍ରବାର", "ଶନିବାର", "ରବିବାର"],
        "payday_special": {"daily": "ପ୍ରତିଦିନ", "weekly": "ପ୍ରତି ସପ୍ତାହ", "monthly": "ପ୍ରତି ମାସ", "end_of_work": "କାମ ସରିଲେ"},
        "rb_intro": "ଏବେ ଚୁକ୍ତି ଧ୍ୟାନ ଦେଇ ଶୁଣନ୍ତୁ।",
        "rb_rate": "ମଜୁରି {unit} {rate} ଟଙ୍କା। {rate} — ଠିକ୍ ତ?",
        "rb_rate_nounit": "ମଜୁରି {rate} ଟଙ୍କା। {rate} — ଠିକ୍ ତ?",
        "rb_days": "{days} ଦିନର କାମ। {days} ଦିନ — ଠିକ୍ ତ?",
        "rb_payday": "ପଇସା ମିଳିବ: {payday}।",
        "rb_advance": "ଆଗୁଆ {advance} ଟଙ୍କା। {advance} — ଠିକ୍ ତ?",
        "rb_cut": "ପ୍ରତିଦିନ ଆଗୁଆରୁ {cut} ଟଙ୍କା କଟିବ। {cut} — ଠିକ୍ ତ?",
        "rb_site": "ଜାଗା: {site}।",
        "rb_work": "କାମ: {work}।",
        "rb_leave": "ମାସକୁ {n} ଦିନ ଛୁଟି, ଦରମା କଟିବ ନାହିଁ। {n} — ଠିକ୍ ତ?",
        "rb_cut_month": "ପ୍ରତି ମାସ ଆଗୁଆରୁ {cut} ଟଙ୍କା କଟିବ। {cut} — ଠିକ୍ ତ?",
        "ask_cut_month": "ଆଗୁଆରୁ ମାସକୁ କେତେ କଟିବ?",
        "rb_outro": "ସବୁ ଠିକ୍ ଥିଲେ କୁହନ୍ତୁ 'ହଁ, ମଞ୍ଜୁର' ଏବଂ ଆପଣଙ୍କ ନାଁ।",
        "min_wage": "ଧ୍ୟାନ ଦିଅନ୍ତୁ: ଏହି ମଜୁରି {state}ର ସର୍ବନିମ୍ନ ମଜୁରିଠାରୁ କମ୍। ସର୍ବନିମ୍ନ ମଜୁରି {min} ଟଙ୍କା। {min}।",
    },
    "bn": {
        "consent": "এই কথা রেকর্ড হবে, শুধু আপনার হিসাবের জন্য। ঠিক থাকলে 'হ্যাঁ' বলুন।",
        "ask": {
            "rate": "মজুরি কত? কত টাকা?",
            "rate_unit": "টাকা রোজের হিসাবে, না মাসের হিসাবে?",
            "days": "কত দিনের কাজ?",
            "payday": "টাকা কোন দিন পাবেন?",
            "advance": "কোনো অগ্রিম দেওয়া হয়েছে? কত?",
            "advance_cut_per_day": "অগ্রিম থেকে রোজ কত কাটা হবে?",
            "site": "কাজ কোথায়? সাইটের নাম বলুন।",
            "work_type": "কী কাজ? যেমন গাঁথনি, মাটির কাজ, রং?",
            "leave_allowed_per_month": "মাসে কত দিন ছুটি পাবেন, মাইনে না কেটে?",
        },
        "label": {
            "rate": "মজুরি", "rate_unit": "হিসাব", "days": "দিন", "payday": "টাকার দিন",
            "advance": "অগ্রিম", "advance_cut_per_day": "রোজের কাটা", "site": "জায়গা", "work_type": "কাজ", "leave_allowed_per_month": "ছুটির নিয়ম",
        },
        "role": {"worker": "শ্রমিক", "thekedar": "ঠিকাদার", "employer": "মালিক", "helper": "হেল্পার"},
        "mismatch": "{label} নিয়ে দুটো কথা আছে। {r1} বললেন: {v1}। {r2} বললেন: {v2}। দুজনে মিলে একটা কথা বলুন।",
        "money": "{n} টাকা", "count_days": "{n} দিন",
        "unit": {"day": "রোজ", "week": "সপ্তাহে", "month": "মাসে", "piece": "প্রতি পিস"},
        "unit_word": {"day": "রোজ", "week": "সপ্তাহ", "month": "মাস", "piece": "পিস"},
        "weekday": ["সোমবার", "মঙ্গলবার", "বুধবার", "বৃহস্পতিবার", "শুক্রবার", "শনিবার", "রবিবার"],
        "payday_special": {"daily": "প্রতিদিন", "weekly": "প্রতি সপ্তাহে", "monthly": "প্রতি মাসে", "end_of_work": "কাজ শেষ হলে"},
        "rb_intro": "এবার চুক্তিটা মন দিয়ে শুনুন।",
        "rb_rate": "মজুরি {unit} {rate} টাকা। {rate} — ঠিক তো?",
        "rb_rate_nounit": "মজুরি {rate} টাকা। {rate} — ঠিক তো?",
        "rb_days": "{days} দিনের কাজ। {days} দিন — ঠিক তো?",
        "rb_payday": "টাকা পাবেন: {payday}।",
        "rb_advance": "অগ্রিম {advance} টাকা। {advance} — ঠিক তো?",
        "rb_cut": "প্রতিদিন অগ্রিম থেকে {cut} টাকা কাটা হবে। {cut} — ঠিক তো?",
        "rb_site": "জায়গা: {site}।",
        "rb_work": "কাজ: {work}।",
        "rb_leave": "মাসে {n} দিন ছুটি, মাইনে কাটা হবে না। {n} — ঠিক তো?",
        "rb_cut_month": "প্রতি মাসে অগ্রিম থেকে {cut} টাকা কাটা হবে। {cut} — ঠিক তো?",
        "ask_cut_month": "অগ্রিম থেকে মাসে কত কাটা হবে?",
        "rb_outro": "সব ঠিক থাকলে বলুন 'হ্যাঁ, মঞ্জুর' আর আপনার নাম।",
        "min_wage": "খেয়াল করুন: এই মজুরি {state}-এর ন্যূনতম মজুরির চেয়ে কম। ন্যূনতম মজুরি {min} টাকা। {min}।",
    },
    "en": {
        "consent": "This conversation will be recorded, only for your own accounts. Say 'yes' if that is okay.",
        "ask": {
            "rate": "What is the wage? How many rupees?",
            "rate_unit": "Is the wage per day, or per month?",
            "days": "How many days of work?",
            "payday": "On which day will the money be paid?",
            "advance": "Was any advance given? How much?",
            "advance_cut_per_day": "How much will be cut from the advance each day?",
            "site": "Where is the work? Tell the site name.",
            "work_type": "What is the work? For example masonry, digging, painting?",
            "leave_allowed_per_month": "How many days of leave a month, without a pay cut?",
        },
        "label": {
            "rate": "the wage", "rate_unit": "the wage period", "days": "the days", "payday": "the payday",
            "advance": "the advance", "advance_cut_per_day": "the daily cut", "site": "the place", "work_type": "the work", "leave_allowed_per_month": "the leave rule",
        },
        "role": {"worker": "The worker", "thekedar": "The contractor", "employer": "The employer", "helper": "The helper"},
        "mismatch": "There are two answers for {label}. {r1} said: {v1}. {r2} said: {v2}. Please agree on one together.",
        "money": "{n} rupees", "count_days": "{n} days",
        "unit": {"day": "per day", "week": "per week", "month": "per month", "piece": "per piece"},
        "unit_word": {"day": "day", "week": "week", "month": "month", "piece": "piece"},
        "weekday": ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"],
        "payday_special": {"daily": "every day", "weekly": "every week", "monthly": "every month", "end_of_work": "when the work ends"},
        "rb_intro": "Now listen carefully to the deal.",
        "rb_rate": "Wage: {rate} rupees {unit}. {rate} — is that right?",
        "rb_rate_nounit": "Wage: {rate} rupees. {rate} — is that right?",
        "rb_days": "{days} days of work. {days} days — is that right?",
        "rb_payday": "Money will be paid: {payday}.",
        "rb_advance": "Advance: {advance} rupees. {advance} — is that right?",
        "rb_cut": "Each day {cut} rupees will be cut from the advance. {cut} — is that right?",
        "rb_site": "Place: {site}.",
        "rb_work": "Work: {work}.",
        "rb_leave": "{n} days of paid leave a month. {n} — is that right?",
        "rb_cut_month": "Each month {cut} rupees will be cut from the advance. {cut} — is that right?",
        "ask_cut_month": "How much will be cut from the advance each month?",
        "rb_outro": "If everything is right, say 'yes, agreed' and your name.",
        "min_wage": "Please note: this rate is below the minimum wage of {state}. The minimum is {min} rupees. {min}.",
    },
}

# Local names for common work types (LLM gives short English; unknown ones are spoken as-is)
WORK_TYPES = {
    "masonry":    {"hi": "चिनाई", "od": "ଚିନା କାମ", "bn": "গাঁথনি"},
    "helper":     {"hi": "हेल्पर", "od": "ହେଲ୍ପର", "bn": "হেল্পার"},
    "painting":   {"hi": "पेंट का काम", "od": "ରଙ୍ଗ କାମ", "bn": "রঙের কাজ"},
    "digging":    {"hi": "मिट्टी का काम", "od": "ମାଟି କାମ", "bn": "মাটির কাজ"},
    "carpentry":  {"hi": "बढ़ई का काम", "od": "ବଢ଼େଇ କାମ", "bn": "ছুতোরের কাজ"},
    "plumbing":   {"hi": "प्लंबिंग", "od": "ପ୍ଲମ୍ବିଂ", "bn": "প্লাম্বিং"},
    "electrical": {"hi": "बिजली का काम", "od": "ବିଜୁଳି କାମ", "bn": "ইলেকট্রিকের কাজ"},
    "cooking":    {"hi": "खाना बनाना", "od": "ରୋଷେଇ", "bn": "রান্না"},
    "cleaning":   {"hi": "साफ़-सफ़ाई", "od": "ସଫେଇ", "bn": "সাফাই"},
    "household help": {"hi": "घर का काम", "od": "ଘର କାମ", "bn": "ঘরের কাজ"},
}

WEEKDAY_INDEX = {d: i for i, d in enumerate(("monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"))}


def _p(lang: str) -> dict:
    return P.get(lang, P["hi"])


def consent_notice(lang: str) -> str:
    return _p(lang)["consent"]


def ask_missing(field: str, lang: str, mode: str = "site") -> str:
    if mode == "ghar" and field == "advance_cut_per_day":
        return _p(lang)["ask_cut_month"]
    return _p(lang)["ask"][field]


def say_value(field: str, value, lang: str) -> str:
    p = _p(lang)
    if value is None:
        return "—"
    if field in ("rate", "advance", "advance_cut_per_day"):
        return p["money"].format(n=value)
    if field in ("days", "leave_allowed_per_month"):
        return p["count_days"].format(n=value)
    if field == "rate_unit":
        return p["unit_word"].get(value, str(value))
    if field == "payday":
        if value in WEEKDAY_INDEX:
            return p["weekday"][WEEKDAY_INDEX[value]]
        return p["payday_special"].get(value, str(value))
    if field == "work_type":
        return WORK_TYPES.get(str(value).casefold(), {}).get(lang, str(value))
    return str(value)


def mismatch_prompt(m: Mismatch, lang: str, other_role: str = "thekedar") -> str:
    p = _p(lang)
    return p["mismatch"].format(
        label=p["label"][m.field], r1=p["role"]["worker"], v1=say_value(m.field, m.worker_said, lang),
        r2=p["role"][other_role], v2=say_value(m.field, m.other_said, lang),
    )


def read_back(t: DealTerms, lang: str, mode: str = "site") -> str:
    p = _p(lang)
    parts = [p["rb_intro"]]
    if t.rate is not None:
        if t.rate_unit:
            parts.append(p["rb_rate"].format(rate=t.rate, unit=p["unit"][t.rate_unit]))
        else:
            parts.append(p["rb_rate_nounit"].format(rate=t.rate))
    if t.days is not None:
        parts.append(p["rb_days"].format(days=t.days))
    if t.payday:
        parts.append(p["rb_payday"].format(payday=say_value("payday", t.payday, lang)))
    if t.advance is not None:
        parts.append(p["rb_advance"].format(advance=t.advance))
    if t.advance_cut_per_day is not None:
        parts.append(p["rb_cut_month" if mode == "ghar" else "rb_cut"].format(cut=t.advance_cut_per_day))
    if t.leave_allowed_per_month is not None:
        parts.append(p["rb_leave"].format(n=t.leave_allowed_per_month))
    if t.site:
        parts.append(p["rb_site"].format(site=t.site))
    if t.work_type:
        parts.append(p["rb_work"].format(work=say_value("work_type", t.work_type, lang)))
    parts.append(p["rb_outro"])
    return " ".join(parts)


def min_wage_warning(check: WageCheck, lang: str) -> str | None:
    if check.status != "below":
        return None
    return _p(lang)["min_wage"].format(state=state_name(check.state, lang), min=check.minimum)


assert all(set(P[l]["ask"]) == set(TERM_FIELDS) for l in P), "every language must ask every field"
assert all(set(P[l]) == set(P["hi"]) for l in P), "every language must have every phrase"


# ── Day 2: hisab, consent, seal ─────────────────────────────────────────
H: dict[str, dict[str, str]] = {
    "hi": {
        "logged_work": "आज का काम लिख लिया।",
        "logged_work_date": "{date} का काम लिख लिया।",
        "ask_confirm_other": "ठेकेदार से पक्का करवाइए।",
        "ask_confirm_worker": "मज़दूर से पक्का करवाइए।",
        "confirmed": "पक्का हो गया।",
        "already": "यह दिन पहले से लिखा है।",
        "logged_payment_got": "{n} रुपये मिले, लिख लिया। {n}।",
        "logged_payment_gave": "{n} रुपये दिए, लिख लिया। {n}।",
        "logged_advance": "{n} रुपये पेशगी लिख ली। {n}।",
        "logged_leave": "{n} दिन छुट्टी लिख ली।",
        "overpaid": "{days} दिन काम हुआ। {earned} रुपये बने। पेशगी में से {cut} रुपये कटे। {paid} रुपये मिल चुके। यानी {extra} रुपये ज़्यादा मिल चुके हैं, अभी कुछ बाकी नहीं। {extra}।",
        "balance": "{days} दिन काम हुआ। {earned} रुपये बने। पेशगी में से {cut} रुपये कटे। {paid} रुपये मिल चुके। बाकी {due} रुपये। {due}।",
        "unconfirmed_note": "इनमें {n} दिन अभी पक्के नहीं हैं।",
        "advance_left": "पेशगी में से {left} रुपये अभी बाकी हैं। {left}।",
        "not_understood": "समझ नहीं आया। फिर से बोलिए, जैसे 'आज काम किया', या '500 मिले'।",
        "pass_phone": "अब फ़ोन {name} को दीजिए।",
        "speak_deal": "अब सौदा अपनी ज़ुबान में बोलिए: कितने रुपये, कितने दिन, पैसा कब मिलेगा, पेशगी।",
        "sealed": "सौदा पक्का हो गया। सील कोड है: {code}।",
        "consent_ok": "धन्यवाद।",
        "consent_retry": "'हाँ' सुनाई नहीं दिया। फिर से बोलिए।",
        "ghar_leave_note": "{n} छुट्टी नियम से ज़्यादा हुईं, {amt} रुपये कटे।",
        "bocw_progress": "90 में से {days} दिन पक्के हो गए। {left} दिन और चाहिए, फिर लेबर कार्ड का प्रमाण पत्र बनेगा।",
        "bocw_ready": "{days} दिन पूरे! लेबर कार्ड के लिए 90 दिन का प्रमाण पत्र तैयार है।",
    },
    "od": {
        "logged_work": "ଆଜିର କାମ ଲେଖିଲି।",
        "logged_work_date": "{date}ର କାମ ଲେଖିଲି।",
        "ask_confirm_other": "ଠିକାଦାରଙ୍କୁ ପକ୍କା କରାନ୍ତୁ।",
        "ask_confirm_worker": "ଶ୍ରମିକଙ୍କୁ ପକ୍କା କରାନ୍ତୁ।",
        "confirmed": "ପକ୍କା ହେଲା।",
        "already": "ଏହି ଦିନ ଆଗରୁ ଲେଖା ହୋଇଛି।",
        "logged_payment_got": "{n} ଟଙ୍କା ମିଳିଲା, ଲେଖିଲି। {n}।",
        "logged_payment_gave": "{n} ଟଙ୍କା ଦେଲେ, ଲେଖିଲି। {n}।",
        "logged_advance": "{n} ଟଙ୍କା ଆଗୁଆ ଲେଖିଲି। {n}।",
        "logged_leave": "{n} ଦିନ ଛୁଟି ଲେଖିଲି।",
        "overpaid": "{days} ଦିନ କାମ ହେଲା। {earned} ଟଙ୍କା ହେଲା। ଆଗୁଆରୁ {cut} ଟଙ୍କା କଟିଲା। {paid} ଟଙ୍କା ମିଳିସାରିଛି। ଅର୍ଥାତ {extra} ଟଙ୍କା ଅଧିକ ମିଳିସାରିଛି, ଏବେ କିଛି ବାକି ନାହିଁ। {extra}।",
        "balance": "{days} ଦିନ କାମ ହେଲା। {earned} ଟଙ୍କା ହେଲା। ଆଗୁଆରୁ {cut} ଟଙ୍କା କଟିଲା। {paid} ଟଙ୍କା ମିଳିସାରିଛି। ବାକି {due} ଟଙ୍କା। {due}।",
        "unconfirmed_note": "ଏଥିରୁ {n} ଦିନ ଏଯାଏଁ ପକ୍କା ହୋଇନି।",
        "advance_left": "ଆଗୁଆରୁ ଆଉ {left} ଟଙ୍କା ବାକି ଅଛି। {left}।",
        "not_understood": "ବୁଝିପାରିଲି ନାହିଁ। ପୁଣି କୁହନ୍ତୁ, ଯେମିତି 'ଆଜି କାମ କଲି', କିମ୍ବା '500 ମିଳିଲା'।",
        "pass_phone": "ଏବେ ଫୋନ୍ {name}ଙ୍କୁ ଦିଅନ୍ତୁ।",
        "speak_deal": "ଏବେ ଚୁକ୍ତି ନିଜ ଭାଷାରେ କୁହନ୍ତୁ: କେତେ ଟଙ୍କା, କେତେ ଦିନ, ପଇସା କେବେ, ଆଗୁଆ।",
        "sealed": "ଚୁକ୍ତି ପକ୍କା ହେଲା। ସିଲ୍ କୋଡ୍: {code}।",
        "consent_ok": "ଧନ୍ୟବାଦ।",
        "consent_retry": "'ହଁ' ଶୁଣିପାରିଲି ନାହିଁ। ପୁଣି କୁହନ୍ତୁ।",
        "ghar_leave_note": "{n} ଦିନ ଛୁଟି ନିୟମଠୁ ଅଧିକ, {amt} ଟଙ୍କା କଟିଲା।",
        "bocw_progress": "90 ମଧ୍ୟରୁ {days} ଦିନ ପକ୍କା ହେଲାଣି। ଆଉ {left} ଦିନ ଦରକାର, ତା'ପରେ ଲେବର କାର୍ଡ ପ୍ରମାଣପତ୍ର ମିଳିବ।",
        "bocw_ready": "{days} ଦିନ ପୂରା! ଲେବର କାର୍ଡ ପାଇଁ 90 ଦିନର ପ୍ରମାଣପତ୍ର ପ୍ରସ୍ତୁତ।",
    },
    "bn": {
        "logged_work": "আজকের কাজ লিখে নিলাম।",
        "logged_work_date": "{date} তারিখের কাজ লিখে নিলাম।",
        "ask_confirm_other": "ঠিকাদারকে দিয়ে পাকা করিয়ে নিন।",
        "ask_confirm_worker": "শ্রমিককে দিয়ে পাকা করিয়ে নিন।",
        "confirmed": "পাকা হল।",
        "already": "এই দিন আগেই লেখা আছে।",
        "logged_payment_got": "{n} টাকা পেয়েছেন, লিখে নিলাম। {n}।",
        "logged_payment_gave": "{n} টাকা দিলেন, লিখে নিলাম। {n}।",
        "logged_advance": "{n} টাকা অগ্রিম লিখে নিলাম। {n}।",
        "logged_leave": "{n} দিন ছুটি লিখে নিলাম।",
        "overpaid": "{days} দিন কাজ হয়েছে। {earned} টাকা হয়েছে। অগ্রিম থেকে {cut} টাকা কাটা গেছে। {paid} টাকা পেয়ে গেছেন। মানে {extra} টাকা বেশি পেয়ে গেছেন, এখন কিছু বাকি নেই। {extra}।",
        "balance": "{days} দিন কাজ হয়েছে। {earned} টাকা হয়েছে। অগ্রিম থেকে {cut} টাকা কাটা গেছে। {paid} টাকা পেয়ে গেছেন। বাকি {due} টাকা। {due}।",
        "unconfirmed_note": "এর মধ্যে {n} দিন এখনও পাকা হয়নি।",
        "advance_left": "অগ্রিম থেকে এখনও {left} টাকা বাকি। {left}।",
        "not_understood": "বুঝতে পারিনি। আবার বলুন, যেমন 'আজ কাজ করেছি', বা '500 পেলাম'।",
        "pass_phone": "এবার ফোনটা {name}-কে দিন।",
        "speak_deal": "এবার নিজের ভাষায় চুক্তিটা বলুন: কত টাকা, কত দিন, টাকা কবে, অগ্রিম।",
        "sealed": "চুক্তি পাকা হল। সিল কোড: {code}।",
        "consent_ok": "ধন্যবাদ।",
        "consent_retry": "'হ্যাঁ' শুনতে পাইনি। আবার বলুন।",
        "ghar_leave_note": "{n} দিন ছুটি নিয়মের বেশি, {amt} টাকা কাটা হয়েছে।",
        "bocw_progress": "90-এর মধ্যে {days} দিন পাকা হয়েছে। আরও {left} দিন লাগবে, তারপর লেবার কার্ডের সার্টিফিকেট হবে।",
        "bocw_ready": "{days} দিন পূর্ণ! লেবার কার্ডের জন্য 90 দিনের সার্টিফিকেট তৈরি।",
    },
    "en": {
        "logged_work": "Today's work is noted.",
        "logged_work_date": "Work on {date} is noted.",
        "ask_confirm_other": "Ask the contractor to confirm it.",
        "ask_confirm_worker": "Ask the worker to confirm it.",
        "confirmed": "Confirmed.",
        "already": "This day is already noted.",
        "logged_payment_got": "Got {n} rupees, noted. {n}.",
        "logged_payment_gave": "Paid {n} rupees, noted. {n}.",
        "logged_advance": "Advance of {n} rupees noted. {n}.",
        "logged_leave": "{n} days of leave noted.",
        "overpaid": "{days} days worked. {earned} rupees earned. {cut} rupees cut from the advance. {paid} rupees already paid. That is {extra} rupees more than earned so far, so nothing is due now. {extra}.",
        "balance": "{days} days worked. {earned} rupees earned. {cut} rupees cut from the advance. {paid} rupees already paid. {due} rupees still due. {due}.",
        "unconfirmed_note": "{n} of these days are not confirmed yet.",
        "advance_left": "{left} rupees of the advance are still left. {left}.",
        "not_understood": "Sorry, I did not understand. Say something like 'worked today', or 'got 500'.",
        "pass_phone": "Now give the phone to {name}.",
        "speak_deal": "Now say the deal in your own words: how many rupees, how many days, when paid, any advance.",
        "sealed": "The deal is sealed. Seal code: {code}.",
        "consent_ok": "Thank you.",
        "consent_retry": "I did not hear 'yes'. Please say it again.",
        "ghar_leave_note": "{n} leave days over the rule, {amt} rupees cut.",
        "bocw_progress": "{days} of 90 days confirmed. {left} more days are needed for the labour card certificate.",
        "bocw_ready": "{days} days done! The 90-day certificate for the labour card is ready.",
    },
}


def say(key: str, lang: str, **kw) -> str:
    return H.get(lang, H["hi"])[key].format(**kw)


assert all(set(H[l]) == set(H["hi"]) for l in H), "every language must have every hisab phrase"
