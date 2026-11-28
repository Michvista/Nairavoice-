"""Convert the trained model to an int8 TFLite file for the app.

Full integer quantisation with a representative set from the training split
keeps the model under 5 MB and fast on low end phones. Inputs are uint8 RGB
(what the camera gives), outputs are uint8 scores, matching NoteClassifier.kt.

Usage:
    python ml/naira_eye/export_tflite.py --model ml/naira_eye/runs/v1/model.keras \
        --splits ml/naira_eye/splits.csv \
        --out android/app/src/main/assets/naira_eye.tflite
"""

from __future__ import annotations

import argparse
import csv
import itertools
from pathlib import Path

import tensorflow as tf

IMAGE_SIZE = 224


def representative(splits: Path, limit: int):
    with splits.open() as handle:
        rows = [r for r in csv.DictReader(handle) if r["split"] == "train"]

    def generator():
        for row in itertools.islice(rows, limit):
            image = tf.io.decode_image(
                tf.io.read_file(row["path"]), channels=3, expand_animations=False
            )
            image = tf.image.resize(image, (IMAGE_SIZE, IMAGE_SIZE))
            yield [tf.cast(image[tf.newaxis, ...], tf.float32)]

    return generator


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--model", type=Path, required=True)
    parser.add_argument("--splits", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--samples", type=int, default=300)
    args = parser.parse_args()

    model = tf.keras.models.load_model(args.model)
    # Keras 3 models convert most reliably through a SavedModel export.
    saved = args.out.parent / "_saved_model"
    model.export(str(saved))
    converter = tf.lite.TFLiteConverter.from_saved_model(str(saved))
    converter.optimizations = [tf.lite.Optimize.DEFAULT]
    converter.representative_dataset = representative(args.splits, args.samples)
    converter.target_spec.supported_ops = [tf.lite.OpsSet.TFLITE_BUILTINS_INT8]
    converter.inference_input_type = tf.uint8
    converter.inference_output_type = tf.uint8
    tflite = converter.convert()
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_bytes(tflite)
    print(f"wrote {args.out} ({len(tflite) / 1e6:.1f} MB)")


if __name__ == "__main__":
    main()
