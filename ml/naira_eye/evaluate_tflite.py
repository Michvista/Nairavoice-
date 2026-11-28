"""Score an exported TFLite note model on the test split, the way the app runs it.

Reports top 1 accuracy, the wrong denomination rate (a confident wrong value,
the worst error) and how often the model says "not sure" at the threshold.

Usage: python ml/naira_eye/evaluate_tflite.py model.tflite ml/naira_eye/splits.csv --threshold 0.85
"""

from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path

import numpy as np
import tensorflow as tf

IMAGE_SIZE = 224


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("model", type=Path)
    parser.add_argument("splits", type=Path)
    parser.add_argument("--labels", type=Path, default=Path(__file__).with_name("labels.txt"))
    parser.add_argument("--threshold", type=float, default=0.85)
    args = parser.parse_args()

    labels = [line.strip() for line in args.labels.read_text().splitlines() if line.strip()]
    not_a_note = labels.index("NOT_A_NOTE")
    resolver = tf.lite.experimental.OpResolverType.BUILTIN_WITHOUT_DEFAULT_DELEGATES
    interpreter = tf.lite.Interpreter(str(args.model), experimental_op_resolver_type=resolver)
    interpreter.allocate_tensors()
    source = interpreter.get_input_details()[0]
    target = interpreter.get_output_details()[0]
    is_uint8 = source["dtype"] == np.uint8

    with args.splits.open() as handle:
        rows = [r for r in csv.DictReader(handle) if r["split"] == "test"]
    correct = wrong = unsure = 0
    for row in rows:
        image = tf.io.decode_image(
            tf.io.read_file(row["path"]), channels=3, expand_animations=False
        )
        image = tf.image.resize(image, (IMAGE_SIZE, IMAGE_SIZE))
        batch = tf.cast(tf.round(image), tf.uint8 if is_uint8 else tf.float32)[tf.newaxis].numpy()
        interpreter.set_tensor(source["index"], batch)
        interpreter.invoke()
        scores = interpreter.get_tensor(target["index"])[0].astype(np.float32)
        if is_uint8:
            scores /= 255.0
        predicted, truth = int(scores.argmax()), labels.index(row["label"])
        correct += predicted == truth
        if scores.max() < args.threshold:
            unsure += 1
        elif predicted not in (truth, not_a_note):
            wrong += 1
    n = max(len(rows), 1)
    print(
        json.dumps(
            {
                "model": args.model.name,
                "test_images": len(rows),
                "top1_accuracy": round(correct / n, 4),
                "wrong_denomination_rate": round(wrong / n, 4),
                "not_sure_rate": round(unsure / n, 4),
                "threshold": args.threshold,
                "size_mb": round(args.model.stat().st_size / 1e6, 2),
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
