# Getting a live link

The web app and the API ship as one Docker image, so one deploy gives one
link: the web app at `/`, the API under `/v1`, and the API explorer at
`/docs`. The Android APK points at the same link.

## Render (free, about ten minutes)

1. Sign in at render.com with your GitHub account.
2. Choose **New**, then **Blueprint**, and pick the `Nairavoice-` repository.
   Render reads `render.yaml` and creates two things: the `nairavoice` web
   service and the `nairavoicedb` Postgres database.
3. Render asks for three secrets: `NV_SPEECH_API_KEY` (YarnGPT),
   `NV_FLUTTERWAVE_SECRET_KEY` and `NV_FLUTTERWAVE_WEBHOOK_HASH`. All can be
   left empty. Without a YarnGPT key the app uses the phone's own voice;
   without a Flutterwave key it uses the built in sandbox bank, with pretend
   money and the same starter contacts. The log says which key is missing.
   Add the keys later in the **Environment** tab. Render stores them, never
   the repo.
4. Press **Apply**. The first build takes about ten minutes. Your link is
   shown at the top of the service page, in the form
   `https://nairavoice.onrender.com` (Render adds a suffix if the name is
   taken).
5. Open the link, choose a language, and sign in with the demo account:
   phone `08030000001`, PIN `1357`.

### Nigerian voices

The blueprint uses YarnGPT. Check `NV_SPEECH_API_KEY` is set in the
service's **Environment** tab. Without it the app still works, using the
phone's own voice and speech recognition. Optionally choose voices per
language with `NV_SPEECH_VOICES`, for example `{"en": "umar", "yo": "idera"}`.
Voices available: umar, osagie, mary, adaora, zainab, adam, idera, emma, wura,
jude, chinenye and more (GET /api/v1/voices on YarnGPT lists them).

### Real payment rails (Flutterwave test mode)

The blueprint runs NairaVoice wallets with Flutterwave for payments to other
banks. Add your Flutterwave test secret key and webhook hash in the
Environment tab. Step by step: [payments.md](payments.md).

### Things to know about the free plan

* The service sleeps after about 15 minutes without visits, and the next
  visit takes up to a minute to wake it. Open the link a few minutes before
  any demo.
* The free database expires after 30 days. For the final demo either upgrade
  it or create a new one from the blueprint.
* `NV_USE_DRAFT_PROMPTS` is `true` in the blueprint so the demo can speak
  the Yoruba, Hausa and Igbo drafts. Every such reply is marked as a draft.
  Set it to `false` once native speakers have reviewed the prompts.

## Point the Android app at the live link

```sh
cd android
./gradlew assembleRelease -Pnairavoice.apiBaseUrl=https://your-link.onrender.com/
```

Or tag a release (`git tag v0.1.0 && git push --tags`) after setting the
repository variable `NAIRAVOICE_API_BASE_URL` to the link: the release
workflow builds the APK and attaches it to the GitHub release.

## Anywhere else

Any host that runs a Dockerfile works the same way (Railway, Fly.io, a VPS).
Set `NV_DATABASE_URL` to a Postgres URL; `postgres://` and `postgresql://`
forms are both accepted. The container listens on `$PORT`, or 8000.

To run the whole thing on your own computer: `docker compose up`, then open
http://localhost:8000.
