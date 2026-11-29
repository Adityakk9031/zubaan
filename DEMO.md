# Demo video: one deal, two phones

**Phone A** belongs to the thekedar, **Sharma ji**. **Phone B** belongs to the mazdoor, **Ramesh**. A third phone films both screens.

The deal is recorded on Phone A, with the phone passed between them. Within about 5 seconds it appears on Phone B with the same seal code. After that, each side logs the hisab on their own phone and confirms what the other logged.

## Before recording (one time)

1. Deploy on Render and run **System check** until it's all ✅ (see README, steps 3–4).
2. **Turn on login** (README, step 5). This is what gives each phone its own profile:
   - In Supabase, go to Authentication → Sign In / Providers → Phone and enable it (any SMS provider; a Twilio trial is fine).
   - Under **Test Phone Numbers and OTPs**, add `919000000001=123456,919000000002=123456`.
   - On Render, set `AUTH_MODE=supabase` on zubaan-api.
   - On Render, set `EXPO_PUBLIC_SUPABASE_URL` and `EXPO_PUBLIC_SUPABASE_PUBLISHABLE_KEY` on zubaan-app, then **Clear build cache & deploy**.
3. On both phones, open the zubaan-app URL and add it to the home screen (Share → Add to Home Screen), so it looks like an app.
4. Log in on each phone:
   - **Phone A:** number `9000000002`, code `123456` → Sharma ji.
   - **Phone B:** number `9000000001`, code `123456` → Ramesh.
5. Allow the microphone on Phone A and turn the volume up on both phones.

Without login (`AUTH_MODE=off`), both phones show everything. The sync still works, but there are no separate profiles.

## Shot list

| # | Phone | Action | What the viewer sees |
|---|---|---|---|
| 1 | B | Home | "नमस्ते, Ramesh", Ramesh's existing deals, and **62/90** labour-card progress. The green **● लाइव** shows it's syncing |
| 2 | A | Home → **नया सौदा · New deal** | Sharma ji is already selected; pick **Ramesh** → **Start** |
| 3 | A | Hand the phone to Ramesh | The consent notice plays **in Odia**; Ramesh says "हँ" |
| 4 | A | Ramesh taps the mic and says the deal in Odia: rate, days, payday, advance | "Pass the phone to Sharma ji" screen |
| 5 | A | Sharma ji: consent in Hindi → says his version, e.g. a different rate | The terms appear as icons |
| 6 | A | Zubaan asks for the missing item and reads out the mismatch **in both languages** | Tap one of the two values, or both agree out loud |
| 7 | A | Read-back to each person in their language, with every number said twice | Each says "हाँ, मंज़ूर" + name |
| 8 | A | Sealed | Big green seal code, read out in Odia and Hindi |
| 9 | **B** | Do nothing, just wait about 5 seconds | **The new deal appears on Ramesh's phone** with "पक्का · दोनों फ़ोन पर" and the same seal code |
| 10 | B | Open the deal → **सबूत · Proof** → play the first clip | Sharma ji's own voice saying "हाँ, मंज़ूर" |
| 11 | B | **हिसाब** → **आज काम · Worked** | Odia reply: "today's work noted, get the thekedar to confirm"; the entry shows **कच्चा** (unconfirmed) |
| 12 | **A** | Open that deal's Hisab | A red **"1 waiting for your OK"** banner; tap **पक्का · OK** |
| 13 | **B** | Wait | The entry turns into a green ✓ |
| 14 | A | **पैसा दिया · Paid** → ₹500 | Phone B shows "waiting for your OK"; Ramesh confirms |
| 15 | B and A | Tap the 🔊 on **कितना बाकी?** (how much is due) | The same balance, spoken in **Odia** on B and **Hindi** on A |
| 16 | B | Home → the labour-card card → **Preview draft PDF** | The pre-filled 90-day certificate |
| 17 | B | Proof → **Download proof pack** | The ZIP: audio, transcripts, SHA-256, a Hindi + English PDF and the BSA §63 template |

## Tips

- **Speaking:** speak clearly, 5–20 seconds per turn. Each recording stops by itself at 28 seconds.
- **Saying the deal:** mention rate, days, payday and advance. Anything missing is asked by voice, which looks good in the video.
- **Sound:** iPhone Safari only plays sound after a tap. If a prompt is silent, tap the 🔊 next to its text.
- **Sync speed:** the backend is kept awake (keep-alive), so screens update within about 5 seconds. If Render just redeployed, open the app once a minute before recording.
- **Resetting the demo data afterwards:**

```bash
cd backend && ./scripts/setup_supabase.sh --reset
```
