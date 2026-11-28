# Architecture

![Architecture](architecture.svg)

The phone does everything that must work offline or must stay private. The
backend handles speech access, the money rules and the ledger. Every outside
service sits behind an interface we own, so a provider changes in one class and
one setting.

## Components

**Android app** (`android/`)

* `assistant/Assistant.kt` is the conversation: a state machine over
  `Mode` (idle, choose amount, choose recipient, confirm, second confirm,
  enter PIN, helper setup, menu). It is pure Kotlin and depends on ports
  (`NairaVoiceApi`, `AssistantOutput`, `EarphoneDetector`, `MessageSource`,
  `LocalPrompts`), so every journey is unit tested with fakes.
* `ui/` is Compose: one hold to talk target filling the lower half, a fixed
  3 by 4 PIN pad, Naira Eye, and the onboarding screens. Two high contrast
  palettes (yellow on black, white on black). Text in `sp` so system font
  size up to 200% is respected.
* `nairaeye/` runs an int8 MobileNetV3 model with TFLite and a `FrameVoter`
  that speaks only when three frames agree.
* `sms/` parses bank alerts on the device.
* `voice/` wraps Android text to speech, the recorder, haptics and the
  earphone check.

**Backend** (`backend/nairavoice/`)

* `api/` versioned HTTP routes, request and response schemas, presenters
  that turn domain objects into spoken text.
* `numbers/` amount extraction and amount to words.
* `intent/` rule based intent parser with trigger sets in YAML per language.
* `payments/` the rules that decide whether money may move.
* `bank/` the `BankAdapter` port, `SandboxBank` and an example open banking
  adapter.
* `speech/` the `SpeechProvider` port and providers.
* `scam/`, `helper/`, `auth/`, `prompts/`.

## Decisions

**Ports and adapters at every outside boundary.** `BankAdapter` and
`SpeechProvider` are protocols. The payment service never imports the sandbox.
Swapping in a real bank means one new class and `NV_BANK_ADAPTER`. The app
never talks to a speech provider or a bank, so API keys never ship in the APK.

**The sandbox is a real ledger, not a stub.** `SandboxBank` keeps a double
entry ledger: every posting is a pair of entries that sum to zero, checked by
a test. Balances have a database check constraint against going negative.
Transfers are staged then posted, as with a real switch, so the payment
service is written against realistic behaviour.

**Money is whole kobo, everywhere.** `BigInteger` columns, integer fields
named `*_kobo` in the API, `Decimal` while parsing. No float touches money.

**Two step payments with idempotent confirm.** `POST /v1/transfers` stages
and returns the read back. `POST /v1/transfers/{id}/confirm` checks the PIN
and posts. The payment row is locked `FOR UPDATE`; a completed payment returns
the same result on every retry, so a flaky 3G retry can never pay twice. The
sandbox locks the accounts involved in a fixed order (by id) so two transfers
can never deadlock.

**Limits are checked at confirm time, in the posting transaction.** Daily
limit (reset at midnight Lagos time), a per minute rate limit, the second
confirmation above the user's own limit, and helper limits. Checking at stage
time alone would let two staged payments pass together.

**The PIN never leaves the pad except to be checked.** It is hashed with
Argon2 on the server, never logged, never stored on the phone and never
spoken. Three wrong tries lock it for ten minutes. A failed attempt is
persisted even though the request fails: domain errors carry a
`persist_changes` flag that the unit of work honours.

**The transaction boundary is the request.** One SQLAlchemy session per
request commits on success and rolls back on error, and the dependency is
scoped so the commit happens before the response is sent. A client never sees
success for a write that failed.

**Append only audit.** Every money and helper action writes an
`audit_events` row. On PostgreSQL a trigger rejects UPDATE and DELETE on the
audit table and on the sandbox ledger.

**Rules first for intents, and never for amounts by a model.** The parser is
deterministic and explainable. Confidence is a transparent heuristic. A
learned classifier may later sit behind the same interface, but amounts and
recipients always come from the deterministic extractors, and anything with
two readings ("one fifty") is asked, never guessed.

**Speech is configuration.** `NV_SPEECH_PROVIDER` picks `mock` or `yarngpt`.
The mock treats audio bytes as text, which gives judges and CI the whole flow
with no key. The YarnGPT adapter follows its published API: speech to text is
an uploaded job that the backend polls, and text to speech uses the streaming
route that returns audio directly. Every YarnGPT failure (bad key, no credit,
rate limit, outage) becomes "no network" for the user, and the app falls back
to its menu and on device speech. Provider calls run off the event loop so a
slow transcription never blocks other requests. Spitch and 9jaLingo remain
placeholders that report themselves unavailable rather than guess at an API.

**Every reply speaks, every error says what next.** Responses carry
`speech: {key, text, language, fallback}`. Errors map to a prompt (wrong PIN,
locked, insufficient funds, no network). The prompt catalogue endpoint marks
which prompts are fixed, so the app can cache them as audio and spend no data.

**Private by default.** No audio is stored. Alert text is parsed on the phone.
Naira Eye images never leave it. The only message text uploaded is one the
user explicitly asks Scam Guard to check, and it is not stored. The session
token is excluded from backups.

**One round trip per command.** `POST /v1/voice/command` transcribes and
parses together and logs the time of each step against the 2.5 second target.

## Deliberate differences from the build doc

* **Removing a helper needs no PIN.** The doc table marks it as needing one.
  Taking access away must always be instant, including when the helper is in
  the room. Adding a helper still needs the PIN.
* **The name enquiry endpoint is `POST /v1/transfers/enquiry`.**
* **Onboarding before sign in uses taps and a large keypad, not speech.**
  Transcription needs a signed in session so the speech budget cannot be
  abused anonymously. Language is chosen by tap count (spoken) or large
  buttons (TalkBack), the phone number on a large keypad.
* **The sandbox returns the sign in code in the response**
  (`NV_EXPOSE_SANDBOX_OTP`). On a pilot build this is replaced by an SMS
  gateway and the SMS Retriever API on the phone.

## API

Full, interactive reference at `/docs` on any running backend. All endpoints
except `/v1/auth/*`, `/v1/prompts/*` and `/healthz` need a bearer token.

* `POST /v1/auth/otp`, `POST /v1/auth/verify`, `POST /v1/auth/logout`
* `GET /v1/users/me`, `PATCH /v1/users/me`, `PUT /v1/users/me/pin`
* `POST /v1/speech/transcribe`, `POST /v1/speech/synthesize`
* `POST /v1/intent/parse`, `POST /v1/voice/command`
* `GET /v1/accounts/me/balance`, `GET /v1/accounts/me/transactions?limit=5`
* `GET /v1/banks`, `GET /v1/beneficiaries`, `POST /v1/beneficiaries`,
  `DELETE /v1/beneficiaries/{id}`
* `POST /v1/transfers/enquiry`, `POST /v1/transfers`, `POST /v1/airtime`,
  `GET /v1/transfers/pending`, `POST /v1/transfers/{id}/confirm`,
  `POST /v1/transfers/{id}/cancel`
* `POST /v1/messages/check`
* `POST /v1/helpers`, `GET /v1/helpers`, `DELETE /v1/helpers/{id}`,
  `GET /v1/helpers/log`
* `GET /v1/helping`, `GET /v1/helping/{helper_id}/balance`,
  `POST /v1/helping/{helper_id}/transfers`
* `GET /v1/prompts/{language}`

## Configuration

All settings are environment variables with the `NV_` prefix; see
`backend/.env.example` and `backend/nairavoice/config.py`. No secret is ever
committed.

## Data model

Application tables: `users`, `otp_challenges`, `sessions` (only a SHA256 of
each token), `beneficiaries`, `payments`, `helpers`, `helper_actions`,
`audit_events`. Sandbox bank tables, reached only through `SandboxBank`:
`sandbox_banks`, `sandbox_accounts`, `sandbox_ledger_entries`,
`sandbox_transfers`. A user points at their account by bank code and account
number only, exactly as with a real bank.
