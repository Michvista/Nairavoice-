# App assets

* `naira_eye_labels.txt`: class order of the note model. Must match
  `ml/naira_eye/labels.txt`.
* `naira_eye.tflite`: the int8 note model. Not committed. Produce it with
  `ml/naira_eye/export_tflite.py` and copy it here, or download it from the
  latest release. Without it Naira Eye tells the user the model is missing.
