# Languages

Order from the build doc: English (Nigerian accent) and Pidgin first, Yoruba
and Hausa second, Igbo third. Final order depends on who our testers are.
**Do not claim a language in the demo unless a native speaker has tested it.**

## Where language lives

* Voice prompts: `backend/nairavoice/prompts/<lang>.yaml`
* Intent triggers: `backend/nairavoice/intent/triggers/<lang>.yaml`
* Number words: `backend/nairavoice/numbers/lexicon.py`
* Example phrases (training and test): `data/intents/<lang>.yaml`
* Amount test sets: `data/numbers/<lang>_amounts.csv`
* Offline phone strings: `android/app/src/main/res/values*/strings.xml`

Each YAML file has `reviewed: false` until a native speaker signs it off.
Missing prompts fall back to English and the API marks them `fallback: true`,
so the app can tell the user. Prompts are never machine translated.

## Status

* **English.** Prompts drafted, intents and amounts working. Needs
  co designer rewrite in week 1.
* **Pidgin.** Some prompts and triggers drafted from the build doc. Needs a
  native speaker review of every line.
* **Yoruba.** Amount parsing works for the modern multiplicative pattern
  ("egberun meji" is 2,000) and code switching to English numbers. Vigesimal
  compounds such as 35 are not covered yet. Triggers are placeholders.
  Prompts empty.
* **Hausa.** Amount parsing works ("dubu biyu da dari biyar" is 2,500).
  Triggers are placeholders. Prompts empty.
* **Igbo.** Amount parsing works ("puku abuo na nari ise" is 2,500). Whether
  "puku iri na ise" means 10,005 or 15,000 must be settled with speakers.
  Triggers are placeholders. Prompts empty.

## Week 1 work with native speakers

1. Write the number rules for money down before coding, per language.
2. Write at least 40 example phrases per intent.
3. Write every prompt in `prompts/en.yaml` in the language, keeping each
   under 12 words.
4. Write 300 amount phrases per language for the test sets.
5. Mark the files `reviewed: true` with the reviewer's tester ID.
