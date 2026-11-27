# Changelog

Every change to prompts, intents or the note model records what was tested and
with whom.

## 0.1.0, 27 Nov 2026

Foundations for the build period.

* Backend: sandbox bank with a double entry ledger, staged and idempotent
  transfers, PIN with lockout, daily, per minute and second confirmation
  limits, airtime, Scam Guard rules, trusted helper mode, spoken responses and
  errors, mock speech provider, PostgreSQL migrations with append only audit.
* Amount parsing in five languages and intent parsing with YAML triggers.
  Tested with written sets only; no tester has reviewed Yoruba, Hausa or Igbo.
* Android: hold to talk, tactile PIN pad, assistant state machine for every
  journey, Naira Eye pipeline (model not yet trained), on device alert
  parsing, high contrast themes.
* Bank App Auditor: label, input, touch target, reachability, image and
  contrast checks with an HTML report.
* Tested with: automated tests only. No blind or low vision tester has used
  this version yet.
