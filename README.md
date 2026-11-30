# NairaVoice

**Your money, in your language, without asking anyone to read your screen.**

NairaVoice is an Android money assistant that a blind or low vision person can
use alone, by voice, in English, Nigerian Pidgin, Yoruba, Hausa or Igbo.

* **Talk to Pay.** "Send two thousand to Bisi." The app reads back the name as
  the bank holds it, the amount in words and the fee, then waits for the PIN on
  a tactile pad that is never spoken. Also balance, airtime and recent
  transactions.
* **Naira Eye.** Point the camera at a note. The phone says "Five hundred
  naira" and buzzes that note's pattern. Fully offline. Count mode keeps a
  running total.
* **Read My Money.** Bank SMS alerts read in plain words, parsed on the phone.
* **Scam Guard.** "Careful. This message asks for your BVN. Banks never ask
  this by text."
* **Trusted Helper.** A helper the user chooses can request, never approve.
* **Bank App Auditor.** Scores an Android banking app for screen reader
  problems and tells developers how to fix them.

Track 3, Accessible Financial Services. Each user has a NairaVoice wallet;
payments to any Nigerian bank and top ups go through Flutterwave (test mode
for the hackathon, see [docs/payments.md](docs/payments.md)). A built in
sandbox bank is still available for offline demos.

![Architecture](docs/architecture.svg)

## Quick start

You need Docker. No API key is needed: the mock speech provider treats uploaded
audio as text, so the whole flow can be driven from the browser. For real
speech in Nigerian languages, put a YarnGPT key in `backend/.env` (see
`backend/.env.example`).

```sh
git clone https://github.com/Michvista/Nairavoice-.git nairavoice
cd nairavoice
docker compose up
```

* Web app: http://localhost:8000
* Interactive API docs: http://localhost:8000/docs
* Easiest: sign in with **any Nigerian phone number**. You get your own
  test account with ₦50,000 and the starter contacts (two called Bisi, one
  Mama Nkechi), so nobody else can change it.
* Shared demo account: phone `08030000001`, PIN `1357`, balance ₦16,510. It
  resets itself every few hours, and its PIN, contacts and helper cannot be
  changed.

### Try the demo journey from the terminal

```sh
API=http://localhost:8000
OTP=$(curl -s $API/v1/auth/otp -H 'content-type: application/json' \
  -d '{"phone":"08030000001"}' | python3 -c 'import sys,json;print(json.load(sys.stdin)["sandbox_otp"])')
TOKEN=$(curl -s $API/v1/auth/verify -H 'content-type: application/json' \
  -d "{\"phone\":\"08030000001\",\"code\":\"$OTP\"}" | python3 -c 'import sys,json;print(json.load(sys.stdin)["token"])')

# Speak (the mock provider reads the "audio" as text)
printf 'Send two thousand to Bisi' > cmd.txt
curl -s $API/v1/voice/command -H "Authorization: Bearer $TOKEN" -F audio=@cmd.txt
# "I found 2 people called Bisi: Bisi Adeyemi, GTBank, and Bisi Okafor, OPay. Which one?"

# Stage the transfer: nothing moves yet
curl -s $API/v1/transfers -H "Authorization: Bearer $TOKEN" -H 'content-type: application/json' \
  -d '{"account_number":"0234567891","bank_code":"058","amount_kobo":200000}'
# "Send two thousand naira to BISI ADEYEMI at GTBank. Fee ten naira. Enter your PIN."

# Approve with the PIN (use the id from the previous reply)
curl -s $API/v1/transfers/<id>/confirm -H "Authorization: Bearer $TOKEN" \
  -H 'content-type: application/json' -d '{"pin":"1357"}'
# "Done. Two thousand naira sent to BISI ADEYEMI. Your balance is fourteen thousand, five hundred naira."
```

### Live link

See [docs/deploy.md](docs/deploy.md): a Render blueprint deploys the web
app and API together from this repository in a few clicks.

### Web app

A SvelteKit version of the app for demos and for anyone who cannot install
the APK, in `web/`. It is built into the Docker image and served at `/`.

### Android app

```sh
cd android
./gradlew assembleDebug        # app/build/outputs/apk/debug/app-debug.apk
./gradlew assembleDebug -Pnairavoice.apiBaseUrl=https://your-backend.example/
```

The debug build talks to `http://10.0.2.2:8000/`, which is your computer's
`localhost` as seen from the Android emulator. Release APKs are attached to
GitHub releases. The release workflow needs the repository variable
`NAIRAVOICE_API_BASE_URL` and stops if it is missing. To sign with your own
key instead of the debug key, add the secrets `NV_KEYSTORE_BASE64`,
`NV_KEYSTORE_PASSWORD`, `NV_KEY_ALIAS` and `NV_KEY_PASSWORD`.

### Local backend without Docker

```sh
cd backend
pip install -e ".[dev]"
uvicorn nairavoice.main:create_app --factory --reload   # SQLite, seeded on start
pytest
```

## How it works

1. The user holds the lower half of the screen and speaks. The phone records
   16 kHz mono audio only while the button is held and sends it once.
2. The backend transcribes it through a `SpeechProvider`, then the rule based
   parser returns an intent, slots and a confidence score. Amounts are parsed
   to whole kobo in five languages. Anything unclear becomes one short
   question; amounts and recipients are never guessed.
3. Money requests are staged first. The reply carries the read back text. The
   app opens the PIN pad, and only `POST /v1/transfers/{id}/confirm` with the
   right PIN posts money, idempotently, inside one database transaction that
   also checks daily, per minute and helper limits.
4. Every reply that speaks carries a prompt key and text in the user's
   language, so fixed prompts can be cached as audio and errors always say
   what to do next.
5. Naira Eye, alert reading and the PIN pad work with no network at all.

Design decisions and trade offs are written up in
[docs/architecture.md](docs/architecture.md).

## Repository

* `backend/` FastAPI service: `api/`, `intent/`, `numbers/`, `bank/`,
  `payments/`, `speech/`, `scam/`, `helper/`, `auth/`, `prompts/`. Alembic
  migrations, Dockerfile, tests.
* `web/` SvelteKit and Tailwind web app with its own icon set.
* `android/` Kotlin and Jetpack Compose app: `assistant/` (the conversation
  state machine), `voice/`, `nairaeye/`, `sms/`, `pin/`, `ui/`, `data/`.
* `ml/` Naira Eye training, note level splits and TFLite export; intent
  evaluation.
* `auditor/` Bank App Auditor command line tool and HTML report.
* `data/` intent phrase sets and amount test sets per language.
* `docs/` architecture, evaluation, languages, testing protocol, accessibility
  note, changes from testing, weekly updates.

## Status

Working now: the full backend with a Flutterwave test mode wallet and the
sandbox bank, all API endpoints, amount and intent parsing, Scam Guard,
helper mode, the Android app with every voice journey, the web app, Naira
Eye with a trained model, on device alert parsing, the auditor and CI.

Measured so far, with details in [docs/evaluation.md](docs/evaluation.md):

* Naira Eye: 94.2% top 1 on 640 held out images, 1.4% confident wrong
  denomination per frame and 16% "not sure". These are synthetic scenes
  built from public studio photos (ADEKCURR-DB), not live camera tries, and
  the 1.4% is above the 1% target.
* Intent parsing: 100% on a 40 phrase seed set the team wrote, English and
  Pidgin only. This shows the parser works; it does not show real users will
  be understood. The Yoruba, Hausa and Igbo sets have no test phrases yet.
* Alert parsing: 98.4% of 248 real GTBank, First Bank and Zenith alerts.
* Scam Guard: 1.4% false alarms on held out users of a public SMS corpus.
* YarnGPT: tested live. Replies are spoken in about 2 seconds; short spoken
  commands transcribe poorly, so the web app listens with the phone for
  English and Pidgin by default.

Waiting on people, not code, and tracked in [docs/languages.md](docs/languages.md):

* Yoruba, Hausa and Igbo prompts and phrase sets checked by native speakers.
  Machine drafts exist behind a setting and are marked as drafts.
* Live camera tests of Naira Eye with real notes.
* Every task success number, measured with blind and low vision testers.

Before a Play Store release: reading bank alerts uses the `READ_SMS`
permission, which Google Play restricts to default SMS apps and a short list
of exceptions. The APK on GitHub releases is fine for testing. A store build
would need Play's approval for that permission, or alerts shared into the
app instead of read from the inbox.

## Licence

MIT. See [LICENSE](LICENSE).
