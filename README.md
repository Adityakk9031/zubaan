# Zubaan

Zubaan is a voice-first app. A daily-wage worker and a thekedar (contractor) each say the deal out loud. Zubaan turns that into a shared, sealed hisab (ledger) and the welfare paperwork that goes with it. Everything is spoken back in each person's own language: Hindi, Odia, Bengali or English.

See [DEMO.md](DEMO.md) for the two-phone demo video script.

Everything runs online:

- **Supabase:** the database, which also stores the audio clips.
- **Render:** the backend (free tier, kept awake by a ping job inside the backend) and the app as a website.
- **Your phone:** open the app's link and test.

## Setup (in this order)

### 0. Keys you need

| Key | Where to get it | Goes into |
|---|---|---|
| `DATABASE_URL` | Supabase → **Connect** → **Session pooler** (port 5432) | `backend/.env`, Render zubaan-api |
| `SUPABASE_URL` | Supabase → Project Settings → API (`https://<ref>.supabase.co`) | `backend/.env` + `mobile/.env` (as `EXPO_PUBLIC_SUPABASE_URL`), both Render services |
| `SUPABASE_PUBLISHABLE_KEY` | Supabase → Project Settings → API Keys (`sb_publishable_…`) | `backend/.env` + `mobile/.env` (as `EXPO_PUBLIC_SUPABASE_PUBLISHABLE_KEY`), both Render services |
| `SARVAM_API_KEY` | dashboard.sarvam.ai | `backend/.env`, Render zubaan-api |
| `CHECK_TOKEN`, `SIGNING_SECRET` | any long random strings (`openssl rand -hex 32`). Render generates its own | `backend/.env` (Render: automatic) |
| `EXPO_PUBLIC_API_URL` | the zubaan-api URL after step 3 | `mobile/.env`, Render zubaan-app |

Two `.env` files are already in the repo folders with every key listed and `◀ FILL` markers: [backend/.env](backend/.env) and [mobile/.env](mobile/.env). Both are git-ignored. Never put the Supabase **secret** key (`sb_secret_…`) in the app.

- Supabase URIs: if the database password has `@ # & ? /` or spaces, percent-encode them.
- Never use the "Direct connection" URI (`db.<ref>.supabase.co`). It's IPv6-only on Free, and Render can't reach IPv6.

### 1. Supabase project

1. Create the project and note the database password.
2. Copy the keys from the table above into `backend/.env`.

You don't need to create tables; step 2 does it.

### 2. Fill `backend/.env`, create the tables and seed

1. Fill in the `◀ FILL` values in `backend/.env`.
2. Run the setup script once:

```bash
cd backend && ./scripts/setup_supabase.sh
```

It installs the Python packages, creates the tables in Supabase, adds the demo people and deals (if the database is empty), then runs the System check. The check makes real calls to Supabase and each Sarvam API and prints ✅ or ❌ with a fix hint. Add `--reset` to wipe everything and seed again.

Alternatively, skip this step: on Render, with `SEED_DEMO=true`, the backend creates the tables and seeds on its first start.

### 3. Render

1. Push this repo to GitHub.
2. In Render: **New → Blueprint**, then pick the repo. It creates **zubaan-api** (backend) and **zubaan-app** (the app as a website).
3. On **zubaan-api → Environment**, fill:
   - `DATABASE_URL`
   - `SARVAM_API_KEY`
   - `SUPABASE_URL`
   - `SUPABASE_PUBLISHABLE_KEY`

   `CHECK_TOKEN` and `SIGNING_SECRET` are generated for you. Keep `AUTH_MODE=off` for now.
4. Deploy, then check `https://<zubaan-api>.onrender.com/health`.
5. On **zubaan-app → Environment**, fill:
   - `EXPO_PUBLIC_API_URL` (the zubaan-api URL)
   - `EXPO_PUBLIC_SUPABASE_URL` and `EXPO_PUBLIC_SUPABASE_PUBLISHABLE_KEY`, but **only once step 5 is done**; leave them empty for now.

   Then **Manual Deploy → Clear build cache & deploy**. Every `EXPO_PUBLIC_*` value is built into the app, so redeploy after any change.
6. Open the zubaan-app URL on your phone and allow the microphone.

### 4. Check every connection

In the app: ⚙️ (top right of Home) → **System check**. This screen is reachable even when logged out.

1. **App → Server:** opens automatically.
2. **Login:** shows whether login is on and who is signed in.
3. **Server → Supabase + Sarvam:** paste `CHECK_TOKEN` (copy it from Render → zubaan-api → Environment) and tap **Run full check**. It checks:
   - settings
   - database: write, read, delete
   - text-to-speech
   - speech-to-text of that same audio
   - `sarvam-105b`
   - the fallback LLM

The same check is available at `https://<zubaan-api>.onrender.com/health/deep?token=<CHECK_TOKEN>`. If `DATABASE_URL` or a key is wrong, the backend still starts, so the check can tell you what's broken.

### 5. Turn on phone login (Supabase Auth)

**Why this choice:** for workers who may not read well, phone number + 6-digit code is the easiest login. There's nothing to remember, the screen is just digits on a big keypad, and it all stays in the same Supabase project. Each person then sees only their own deals, and audio, PDF and ZIP links are signed so they only open for people who were given them.

1. **Turn on phone sign-in.** In Supabase go to **Authentication → Sign In / Providers → Phone**, enable it, and choose an SMS provider (Twilio is simplest). Supabase requires a provider to be configured even for test numbers. A free Twilio trial account's SID and auth token are enough to start.
2. **Add test numbers** (no SMS is sent and there's no cost). Under **Test Phone Numbers and OTPs**, add the following:

   ```
   919000000001=123456,919000000002=123456,919000000003=123456,919000000004=123456
   ```

   - These numbers log in as the demo people: Ramesh, Sharma ji, Sunita and Mrs. Gupta.
   - Add your own and your testers' numbers the same way (country code, no `+`).
   - Set **Test OTPs valid until** to a date a few months away.
3. **Check the JWT keys.** In **Project Settings → JWT Keys**:
   - New asymmetric keys (ES256/RS256): nothing to do. The server checks tokens against Supabase's public keys.
   - Legacy HS256 secret: either paste it into `SUPABASE_JWT_SECRET` on zubaan-api, or leave it empty and the server asks Supabase each time, which is slower.
4. **Turn it on in Render:**
   - zubaan-api: `AUTH_MODE=supabase`.
   - zubaan-app: set `EXPO_PUBLIC_SUPABASE_URL` and `EXPO_PUBLIC_SUPABASE_PUBLISHABLE_KEY`, then **Clear build cache & deploy**.
5. **Try it.** Open the app, enter `9000000001`, then code `123456`, and you're Ramesh. A new number goes to a short sign-up screen (name, worker or contractor or employer, language, optional last 4 Aadhaar digits).

**Real SMS to Indian numbers** needs DLT registration (an Indian telecom rule for business SMS: registered sender ID and message template). Do that through your SMS provider before launch, then remove the test numbers.

### 6. Optional: installable Android app

The website is enough for testing. For an APK, put the API and Supabase values into `mobile/eas.json` → `build.preview.env`, then:

```bash
cd mobile && npx eas-cli@latest build --profile preview --platform android
```

## Keep-alive (stops the free backend from sleeping)

Render's free tier puts a service to sleep after about 15 minutes with no traffic. The next request then waits around a minute for it to wake up.

`backend/zubaan/keepalive.py` is a loop that starts with the backend. Every `KEEPALIVE_INTERVAL_SECONDS` (15 by default) it calls the backend's own public URL at `/ping`. Render sets that URL automatically as `RENDER_EXTERNAL_URL`. The call goes through Render's proxy, so it counts as traffic and the service never goes idle.

- `/ping` doesn't touch the database, and its calls are kept out of the logs.
- The loop also runs `SELECT 1` on Supabase every 6 hours, because a Free Supabase project pauses after a week of inactivity.
- **It can only keep the server awake, not wake it.** If Render ever restarts or sleeps the service, the next real request wakes it, and the loop starts again by itself.
- **Free instance hours:** Render's free tier gives 750 instance hours a month per workspace. One always-on service uses about 720–744, so it fits, but a second always-on free service would not.
- **The 15-second interval is more than needed.** Anything under 15 minutes keeps it awake (for example, `KEEPALIVE_INTERVAL_SECONDS=600`).

Settings, all in `render.yaml` / Render's Environment tab:

- `KEEPALIVE_INTERVAL_SECONDS`, default `15`.
- `KEEPALIVE_ENABLED`, default `true`.
- `KEEPALIVE_URL`, which is only needed off Render.

## Where data lives

| What | Where |
|---|---|
| People, deals, recordings' transcripts, hisab entries | Supabase Postgres tables `parties`, `deals`, `recordings`, `ledger_entries` |
| Audio (deal clips, consent "haan", answers, spoken replies) | Supabase Postgres table `media` (BYTEA), served by the API at `/media/<key>` with Range support for iOS |
| STT / LLM / TTS cache, mock SMS outbox | Render's scratch disk, wiped on restart. That only costs a repeat API call |

Audio is kept in the database, not on Render's disk, because the free disk is wiped on every restart and the seal and proof pack need the original clips. A 30-second clip is about 0.2–0.5 MB, so Supabase Free's 500 MB holds roughly a thousand deals. Move audio to Supabase Storage when you outgrow that; only `storage.py` needs to change.

## What the app does

- **Home:** deals with their balances (🔊 says what's due in the worker's language), progress toward the 90 BOCW days, and the Site / Ghar toggle.
- **New deal:** pick both people → each hears the consent notice in their own language and says "haan" → the worker speaks the deal → "pass the phone" → the thekedar speaks → missing details are asked by voice → disagreements are read aloud with both values; tap one or agree out loud → minimum-wage warning (if any) → the terms are read back to each person → each says "haan, manzoor" + their name → the deal is sealed and the seal code is read out (SMS is mocked and shows in the Render log).
- **Deal card:** seal code with a "verified" badge, the terms, and 🔊 per person.
- **Hisab:** voice ("aaj kaam kiya", "500 mile", "2 din chhutti", "peshgi diya 2000", "kitna baaki hai?", "peshgi kitna bacha?") or the same actions as buttons.
  - Entries the other side hasn't confirmed show **कच्चा** (unconfirmed). Whoever needs to confirm sees **पक्का · OK**.
  - A work day is confirmed by the thekedar. Payments, advance and leave are confirmed by the worker.
- **BOCW:** "62/90 दिन", spoken aloud.
  - Before 90 days: a watermarked draft certificate.
  - At 90 days: the pre-filled certificate PDF. It prints only the last 4 Aadhaar digits.
- **Proof:** consent clips with play buttons (other party first) and a ZIP download containing the audio, transcripts, terms, SHA-256 fingerprints, a Hindi + English summary PDF and the BSA §63 Part A template. Plus a "Call India Labourline 1800-1800-999" button.
- **Ghar mode:** household deals with a monthly salary, paid leaves per month and an advance cut each month. Leave over the limit is deducted.

Each recording stops at 28 seconds, because Sarvam's sync speech-to-text takes at most 30 seconds.

## Code map

```
render.yaml                  Render Blueprint (zubaan-api + zubaan-app, free plan)
backend/
  scripts/start.sh           init tables, optional demo seed, uvicorn on $PORT
  scripts/fetch_fonts.sh     Noto fonts for the PDFs (run during the Render build)
  zubaan/
    api.py                   FastAPI app, /ping, /media/<key>, keep-alive start-up
    keepalive.py             the self-ping loop
    auth.py signing.py       phone login (Supabase token check, per-person access) + signed links
    check.py                 System check (Supabase + Sarvam, real calls)
    db.py                    Supabase Postgres (psycopg pool, session pooler, sslmode=require)
    storage.py               audio in the `media` table
    stt.py llm.py extract.py mismatch.py tts.py   Sarvam engine (Saaras v4, sarvam-105b, Bulbul v3)
    deals.py consent.py seal.py ledger.py         Flows 1–3
    bocw.py proof.py documents.py                 Flows 4–5, PDFs
    phrases.py               everything spoken, in hi / od / bn / en
    seed.py                  demo data
  tests/                     engine + keep-alive tests; DB tests need TEST_DATABASE_URL (see below)
mobile/                      Expo SDK 58 + Expo Router, built for the web by Render (or as an APK by EAS)
```

### API (most used)

| Method | Path | What it does |
|---|---|---|
| GET | `/health`, `/ping` | status (instant); keep-alive target |
| GET | `/health/deep?token=` | real calls to Supabase + every Sarvam API |
| GET / POST | `/me` | who is logged in / first-login sign-up `{name, role, language, aadhaar_last4}` |
| GET | `/deals`, `/deals/{id}` | deals with balance, seal code, consent status |
| POST | `/deals` | new draft `{worker_id, other_id, mode}` |
| GET | `/deals/{id}/notice?party_id=` | consent notice speech |
| POST | `/deals/{id}/recordings` | multipart `party_id, kind=deal\|consent\|answer, purpose=notice\|accept, field, file` |
| POST | `/deals/{id}/extract` | both deal recordings → terms + voice prompts |
| POST | `/deals/{id}/settle` | tap fallback `{field, value}` or `{field, skip: true}` |
| GET | `/deals/{id}/readback?party_id=` | terms read aloud in that person's language |
| POST | `/deals/{id}/seal` | needs complete terms + both "haan, manzoor" after the last change |
| GET | `/deals/{id}/verify` | recompute the SHA-256 and compare |
| GET | `/deals/{id}/hisab?party_id=` | balance, entries, spoken balance |
| POST | `/deals/{id}/hisab/voice` | multipart `party_id, file` → command → entry + spoken reply |
| POST | `/deals/{id}/hisab` | the same by tap `{party_id, type, amount}` |
| POST | `/ledger/{entry_id}/confirm` | `{party_id}` (only the side that must confirm) |
| GET | `/parties/{id}/bocw` | confirmed days in the last 12 months + spoken progress |
| GET | `/parties/{id}/bocw/certificate.pdf` | at 90+ days; `?preview=true` gives a watermarked draft before that |
| GET | `/deals/{id}/proof`, `/deals/{id}/proof.zip`, `/deals/{id}/summary.pdf` | proof screen data, ZIP pack, one-page summary |

Every spoken reply comes back as `{text, language, url}`. The app plays `url` and shows `text` as a caption. Interactive docs are at `https://<zubaan-api>.onrender.com/docs`.

## Key decisions

- **STT:** `saaras:v4`, `mode=codemix`, language auto-detected. Recordings are capped at 28 s, and longer WAVs are split.
- **LLM:** `sarvam-105b` via the OpenAI SDK with JSON output. On bad JSON it retries once, then falls back to `deepseekv4.1-flash-1017`, which lives on the v2 API.
- **Each side is extracted separately, then compared in plain Python.** The LLM must quote the words behind each value; any value whose quote isn't in the transcript is dropped and asked for by voice. Nothing is made up.
- **TTS:** `bulbul:v3`, speaker `shubh`, pace 0.9. Numbers are always said twice.
- **Seal:** SHA-256 over every clip plus the canonical terms. The seal code is 8 digits. If the terms change after someone says "haan, manzoor", they must say it again.
- **Balances:**
  - Site deals: days × rate − advance cut − payments.
  - Ghar deals: salary builds up daily (monthly ÷ 30), leave over the limit is deducted at that rate, and the advance is cut monthly.
- **BOCW:** counts only contractor-confirmed days in the last 365 days, and a date worked on two deals counts once.
- **PDFs:** fpdf2 + HarfBuzz with Noto fonts, so Hindi, Odia and Bengali letters join correctly.

## Tests

The engine and keep-alive tests run without any database:

```bash
cd backend && python -m pytest -q
```

The full flow tests (deal → seal → verify, hisab, BOCW, proof ZIP, Ghar) drop and recreate every table, so they only run when `TEST_DATABASE_URL` points at a **separate, throwaway** Postgres, such as a second Supabase project. Never point it at the production `DATABASE_URL`.

## Still to do (yours)

- [ ] Fill `backend/minimum_wages.json` from the Bihar, Odisha and West Bengal notifications. Until then, no minimum-wage warning is spoken.
- [ ] Have a native speaker review the Odia and Bengali text in `backend/zubaan/phrases.py`.
- [ ] Compare the 90-day certificate fields with the current official Bihar BOCW form.
- [ ] Have a lawyer or legal aid check the BSA §63 Part A template against the prescribed form.
- [ ] If `sarvam-105b` rejects `reasoning_effort=low`, set `LLM_REASONING_EFFORT=none` in Render.
- [ ] Set `SEED_DEMO=false` once the demo data is no longer needed.
- [ ] Before launch: DLT registration for SMS in India, then remove the Supabase test phone numbers.
