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
* **Yoruba.** Number words checked against Wikipedia "Yoruba numerals": the
  decimal thousands ("egberun meji", 2,000), the traditional hundreds and
  thousands (irinwo 400, eedegbeta 500, egbaa 2,000, oke 20,000) and 11 to 19,
  plus code switching to English numbers. Subtractive compounds above 20 such
  as 35 are not parsed. Triggers are placeholders. Prompts empty.
* **Hausa.** Checked against languagesandnumbers.com, including its own
  examples ("ashirin da daya", 21). Hooked letters (the d in "daya" written
  with a hook) are handled. Triggers are placeholders. Prompts empty.
* **Igbo.** Checked against languagesandnumbers.com, including "puku na nnari
  abuo na iri ato na ano" (1,234). Whether "puku iri na ise" means 10,005 or
  15,000 must still be settled with speakers. Triggers are placeholders.
  Prompts empty.

Published references make the number parser more trustworthy, but they are
not speakers. Prompts and intent phrases are deliberately left empty for
these languages rather than machine translated: a wrong word in a money
prompt is a safety problem for a blind user who cannot check the screen.

## Week 1 work with native speakers

1. Write the number rules for money down before coding, per language.
2. Write at least 40 example phrases per intent.
3. Write every prompt in `prompts/en.yaml` in the language, keeping each
   under 12 words.
4. Write 300 amount phrases per language for the test sets.
5. Mark the files `reviewed: true` with the reviewer's tester ID.
