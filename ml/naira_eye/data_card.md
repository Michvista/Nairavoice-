# Data card: naira notes

Fill this in as photos are collected. It ships with the submission.

## Summary

* Purpose: train and test Naira Eye, on device recognition of naira notes.
* Classes: N5, N10, N20, N50, N100, N200, N500, N1000, NOT_A_NOTE. Both the
  2022 redesigned N200, N500 and N1000 and the older designs are included and
  share one class per value.
* Licence: to be decided with contributors before collection starts.

## Sources in use now

* **ADEKCURR-DB**, Mendeley Data, doi 10.17632/ywdtdzb99t.1, licence CC BY
  4.0. 580 photos of the eight denominations, front and back, cropped to the
  note on a plain background. Fetched and hash checked by
  `fetch_adekcurr.py`. Changes made: renamed into the layout above, and
  composited onto backgrounds by `make_scenes.py`. Front and back photos that
  share an index are assumed to be one physical note.
* **Backgrounds**: TensorFlow example photos (flower_photos), licence CC BY
  2.0, photographers credited in the archive's LICENSE.txt, plus procedural
  surfaces. Used only as scenery behind notes and as the NOT_A_NOTE class.

Known limits of these sources: no worn, folded or dirty notes; no 2022
redesigned notes are confirmed in ADEKCURR; scenes are synthetic, not real
camera frames; NOT_A_NOTE has no other currencies or paper. Treat test
scores on this data as an upper bound, not as field accuracy.

## Current model

Trained 28 Nov 2026: 10 frozen epochs then 20 fine tuning epochs (top 60
backbone layers, learning rate 1e-4). Test metrics in
`metrics_adekcurr_v1.json` and `docs/evaluation.md`.

## Collection still needed

* Who collected: team member IDs and tester IDs, never names.
* Phones used (at least three low cost models): model, Android version, camera.
* Lighting: daylight, indoor bulb, dim. Record the count for each.
* Conditions: front and back, folded, worn, dirty, partly covered by fingers.
* Photos taken by blind and low vision testers the way they really would:
  count and share of the total.
* Existing datasets checked on Kaggle and Zindi: name, licence, used or not and why.

## Counts

Target: at least 300 photos per class. Copy the output of split_notes.py here,
one line per class: physical notes, photos, and photos in train, val and test.

* N5:
* N10:
* N20:
* N50:
* N100:
* N200:
* N500:
* N1000:
* NOT_A_NOTE:

## Splits

Split by physical note with split_notes.py (70, 15, 15), so the test set only has
notes the model has never seen.

## Known gaps

List conditions with few photos and how the model performs on them.
