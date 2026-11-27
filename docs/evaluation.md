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
Reported per language, no target. Result: not yet measured (needs provider
keys, week 1).

**Naira Eye accuracy.** Held out physical notes plus 50 live tries by
testers. Target: 97% or more on the test set, wrong denomination under 1%.
Result: not yet measured (photo collection starts week 1).

**Scam Guard.** 200 scam against 200 real messages. Target: recall 90% or
more, false alarms under 5%. Result: not yet measured. Unit tests cover each
rule and real alert formats that must stay low risk.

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
