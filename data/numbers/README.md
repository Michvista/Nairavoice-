# Amount test sets

One CSV per language: `phrase,expected_naira`. The backend test suite runs
every row and must score 100 percent (build doc section 6.3).

Status: English and Pidgin rows were written by the team. Hausa, Igbo and
Yoruba rows are a starting point from published number lists and must be
replaced by native speakers in week 1, with a target of 300 rows per language.
Ambiguous phrases such as "one fifty" are tested separately, because the
correct behaviour is to ask, not to answer.
