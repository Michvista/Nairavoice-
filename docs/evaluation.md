# Evaluation

We report numbers from real tests with blind and low vision users, not just
our own tests. Every figure below is filled in from a script or a logged test
session, with the date and the commit it was measured on. Nothing is entered
by hand from memory.

## Targets and results

**Task success: send money alone.** Tester completes the send money journey
with no sighted help, timed. Target: 8 of 10 testers, under 60 seconds.
Result: not yet measured (round 2).

**Task success: first run.** Install to first balance check, alone. Target: 8
of 10, under 3 minutes. Result: not yet measured (round 2).

**Intent accuracy.** Recorded test phrases, 20 per intent per language, from
testers. Target: 90% or more for English and Pidgin, 85% or more for others.
Result on the written seed set (40 phrases, English and Pidgin only):
100%, from `python ml/intent/evaluate.py`. The seed set was written by the
team, so this shows the parser works, not that users will be understood.

**Spoken amount accuracy.** 50 spoken amounts per language. Target: 95% or
more correct, and zero wrong amounts passed without a read back. Result: not
yet measured. Written amount sets in `data/numbers` pass 100% in CI; the
target is 300 rows per language from native speakers.

**Speech to text word error rate.** Same recordings against hand transcripts.
Reported per language, no target. Not yet measured with testers. Live checks
of YarnGPT on 30 Nov 2026, using its own synthetic voices as input:

* "Hello. Please tell me, what is my account balance?" was transcribed
  exactly, and the app understood it.
* "Your balance is fourteen thousand, five hundred naira" came back as "your
  balance is 145 naira": numbers are written as digits and words can drop.
  Every amount is read back in words before the PIN for this reason.
* A short command, "Please, what is my balance?", came back as unrelated
  words. Short commands are the weak spot, so the web app listens with the
  phone's own recogniser for English and Pidgin by default and uses YarnGPT
  for Yoruba, Hausa and Igbo. Users can change this in Settings.
* Undocumented limits found and handled: audio must be at least 2 seconds
  (the web app pads with silence), text to speak must be at least 20
  characters (short replies are padded with pauses), and the speaking route
  requires a voice.
* Speed: about 2 seconds to speak a reply and about 2 seconds to transcribe.

**Naira Eye accuracy.** Held out physical notes plus 50 live tries by
testers. Target: 97% or more on the test set, wrong denomination under 1%.

Result on public data, 28 Nov 2026 (model shipped in the app, float16, 1.9 MB):

* Data: ADEKCURR-DB, 580 photos (CC BY 4.0), each note composited into 5
  synthetic scenes, plus 600 background only images for NOT_A_NOTE. Split by
  physical note: 640 test images from 136 notes the model never saw.
* Top 1 accuracy **94.2%**.
* Confident wrong denomination **1.4%** of single frames, at the 0.86
  threshold chosen on the validation split. Above the 1% target. The app
  also requires three frames in a row to agree before speaking, which lowers
  this further; that effect has not been measured.
* "Not sure" on 16% of single frames.
* An int8 export scored 47% top 1 (versus 67% for its float model in an
  earlier run), so int8 is not shipped.

These scenes are synthetic and the notes are clean, so this is an upper
bound. The real figure comes from live tries by testers with worn notes in
real light.

**Scam Guard.** 200 scam against 200 real messages. Target: recall 90% or
more, false alarms under 5%.

False alarms, measured 28 Nov 2026 on the ExAIS SMS corpus (Federal
University of Agriculture, Abeokuta: real messages from 20 consenting
participants, collected 2014 to 2016). Only messages labelled ham were used;
the corpus labels adverts as spam, so it cannot measure scam recall. Rules
were tuned on users 1 to 10 and then checked on users 11 to 20:

* First check on users 11 to 20, before they were looked at: 18 warnings on
  1,253 real messages, **1.4%**. This is the clean held out figure.
* After fixing the cause seen there (friends texting their own account
  numbers), users 11 to 20: 3 of 1,253, 0.2%. Users 1 to 10: 2 of 775, 0.3%.
  These are no longer held out. Two of the remaining warnings are real
  "you have won" scams that the corpus labels as ham.

Recall: not yet measured. It needs a labelled set of real scam messages.
The corpus is not in this repository: it has no stated licence and contains
participants' phone numbers.

**Latency.** Button release to first audio, on 4G and 3G. Target: under 2.5
seconds on 4G. Result: not yet measured. `POST /v1/voice/command` logs the
time of each step.

**Usability score.** System Usability Scale, read aloud, after round 3.
Target: 75 or more.

**Low end phone.** 2 GB RAM, Android 8 to 10. Target: no crash, Naira Eye
under 300 ms per frame.

## Automated checks in CI

* Backend: unit and API tests on SQLite and PostgreSQL, including the full
  demo journey, idempotent confirm, PIN lockout, limits, expiry, helper
  approval and a balanced ledger.
* Amount sets for every language must pass 100%.
* Android: unit tests for the assistant journeys, alert parsing, note voting
  and the PIN pad; lint; ktlint; instrumented accessibility tests where a
  missing label or an exposed PIN digit fails the build.
* Auditor tests against a fixture screen with planted problems.

## Alert parser on real alerts

Measured 28 Nov 2026 on the 248 bank alerts (GTBank, First Bank, Zenith) in
the same corpus: 244 parsed, 98.4%. The four not parsed are two account
opening notices, which are correctly not treated as alerts, and two that
were fixed afterwards (a kobo only amount written `NGN.45`). Before this check
the parser, written from the format in the build doc, failed on all three
real layouts. Each real layout now has a unit test with made up digits and
names. Access Bank, UBA and the fintech layouts have not yet been checked
against real alerts.
