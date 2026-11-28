# App assets

* `naira_eye_labels.txt`: class order of the note model. Must match
  `ml/naira_eye/labels.txt`.
* `naira_eye.tflite`: the float16 note model, 1.9 MB, trained on ADEKCURR-DB
  (CC BY 4.0) scenes. Rebuild it with `ml/naira_eye/train.py` then
  `export_tflite.py`. Its scores are in `docs/evaluation.md`. Without it
  Naira Eye tells the user the model is missing.
