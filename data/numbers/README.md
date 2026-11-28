# Amount test sets

One CSV per language: `phrase,expected_naira,source`. The backend test suite runs
every row and must score 100 percent (build doc section 6.3).

Status: rows marked `team draft` were written by the team. Rows marked with a
published source (Wikipedia "Yoruba numerals", languagesandnumbers.com for
Hausa and Igbo) copy that source's own examples. None has been reviewed by a
native speaker yet; the target is 300 rows per language from speakers.
Ambiguous phrases such as "one fifty" are tested separately, because the
correct behaviour is to ask, not to answer.
