"""Convert the trained model to a TFLite file for the app.

Two options, both read by NoteClassifier.kt:

* float16 (default): weights stored as float16, float input and output.
  About 2 MB. Keeps the float model's accuracy.
* int8: full integer quantisation calibrated on training images, uint8 input
  and output. About 1 MB and faster, but MobileNetV3's hard swish activations
  lose accuracy badly when quantised (measured: 67% to 47% top 1 on the
  ADEKCURR scenes), so check evaluate_tflite.py before shipping it.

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
    parser.add_argument("--quantization", choices=["float16", "int8"], default="float16")
    args = parser.parse_args()

    model = tf.keras.models.load_model(args.model)
    # Keras 3 models convert most reliably through a SavedModel export.
    saved = args.out.parent / "_saved_model"
    model.export(str(saved))
    converter = tf.lite.TFLiteConverter.from_saved_model(str(saved))
    converter.optimizations = [tf.lite.Optimize.DEFAULT]
    if args.quantization == "int8":
        converter.representative_dataset = representative(args.splits, args.samples)
        converter.target_spec.supported_ops = [tf.lite.OpsSet.TFLITE_BUILTINS_INT8]
        converter.inference_input_type = tf.uint8
        converter.inference_output_type = tf.uint8
    else:
        converter.target_spec.supported_types = [tf.float16]
    tflite = converter.convert()
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_bytes(tflite)
    print(f"wrote {args.out} ({len(tflite) / 1e6:.1f} MB)")


if __name__ == "__main__":
    main()
