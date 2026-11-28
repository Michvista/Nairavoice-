"""Fine tune MobileNetV3 Small on naira notes (build doc section 6.5).

Reads the split file from split_notes.py, trains at 224x224 with augmentation
(rotation, blur, brightness, crop), tunes the confidence threshold on the
validation set, and reports test accuracy with wrong denominations counted on
their own, because a wrong value is worse than "not sure".

Usage:
    pip install -r ml/requirements.txt
    python ml/naira_eye/train.py --splits ml/naira_eye/splits.csv --out ml/naira_eye/runs/v1
"""

from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path

import numpy as np
import tensorflow as tf

IMAGE_SIZE = 224
NOT_A_NOTE = "NOT_A_NOTE"


def load_labels(path: Path) -> list[str]:
    return [line.strip() for line in path.read_text().splitlines() if line.strip()]


def read_splits(path: Path, labels: list[str]) -> dict[str, tuple[list[str], list[int]]]:
    index = {label: i for i, label in enumerate(labels)}
    sets: dict[str, tuple[list[str], list[int]]] = {
        "train": ([], []),
        "val": ([], []),
        "test": ([], []),
    }
    with path.open() as handle:
        for row in csv.DictReader(handle):
            paths, ys = sets[row["split"]]
            paths.append(row["path"])
            ys.append(index[row["label"]])
    return sets


def decode(path: tf.Tensor, label: tf.Tensor) -> tuple[tf.Tensor, tf.Tensor]:
    image = tf.io.decode_image(tf.io.read_file(path), channels=3, expand_animations=False)
    image = tf.image.resize(image, (IMAGE_SIZE, IMAGE_SIZE))
    return tf.cast(image, tf.float32), label


def augmenter() -> tf.keras.Sequential:
    return tf.keras.Sequential(
        [
            tf.keras.layers.RandomRotation(0.08),
            tf.keras.layers.RandomZoom((-0.2, 0.1)),
            tf.keras.layers.RandomTranslation(0.1, 0.1),
            tf.keras.layers.RandomBrightness(0.35, value_range=(0, 255)),
            tf.keras.layers.RandomContrast(0.3),
        ],
        name="augment",
    )


def noisy(image: tf.Tensor) -> tf.Tensor:
    """Sensor noise on 0 to 255 pixels (Keras 3 GaussianNoise only allows stddev up to 1)."""
    return tf.clip_by_value(image + tf.random.normal(tf.shape(image), stddev=6.0), 0.0, 255.0)


def dataset(paths: list[str], ys: list[int], training: bool, batch: int) -> tf.data.Dataset:
    data = tf.data.Dataset.from_tensor_slices((paths, ys))
    if training:
        data = data.shuffle(len(paths), reshuffle_each_iteration=True)
    data = data.map(decode, num_parallel_calls=tf.data.AUTOTUNE)
    if training:
        aug = augmenter()
        data = data.map(
            lambda x, y: (noisy(aug(x, training=True)), y), num_parallel_calls=tf.data.AUTOTUNE
        )
    return data.batch(batch).prefetch(tf.data.AUTOTUNE)


def build_model(num_classes: int) -> tf.keras.Model:
    # MobileNetV3 includes its own preprocessing and expects 0 to 255 inputs.
    base = tf.keras.applications.MobileNetV3Small(
        input_shape=(IMAGE_SIZE, IMAGE_SIZE, 3),
        include_top=False,
        weights="imagenet",
        pooling="avg",
    )
    base.trainable = False
    inputs = tf.keras.Input((IMAGE_SIZE, IMAGE_SIZE, 3))
    x = base(inputs, training=False)
    x = tf.keras.layers.Dropout(0.3)(x)
    outputs = tf.keras.layers.Dense(num_classes, activation="softmax")(x)
    return tf.keras.Model(inputs, outputs)


def tune_threshold(probs: np.ndarray, ys: np.ndarray, not_a_note: int) -> float:
    """Lowest threshold that keeps wrong denominations under 1% on validation."""
    for threshold in np.arange(0.50, 0.99, 0.01):
        confident = probs.max(axis=1) >= threshold
        predicted = probs.argmax(axis=1)
        wrong = confident & (predicted != ys) & (predicted != not_a_note)
        if wrong.sum() / max(len(ys), 1) < 0.01:
            return float(round(threshold, 2))
    return 0.99


def evaluate(
    probs: np.ndarray, ys: np.ndarray, threshold: float, not_a_note: int
) -> dict[str, float]:
    predicted = probs.argmax(axis=1)
    confident = probs.max(axis=1) >= threshold
    spoken = confident & (predicted != not_a_note)
    n = max(len(ys), 1)
    return {
        "top1_accuracy": float((predicted == ys).mean()),
        "wrong_denomination_rate": float((spoken & (predicted != ys)).sum() / n),
        "not_sure_rate": float((~confident).sum() / n),
        "threshold": threshold,
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--splits", type=Path, required=True)
    parser.add_argument("--labels", type=Path, default=Path(__file__).with_name("labels.txt"))
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--epochs", type=int, default=15)
    parser.add_argument("--fine_tune_epochs", type=int, default=10)
    parser.add_argument("--batch", type=int, default=32)
    parser.add_argument("--fine_tune_lr", type=float, default=1e-4)
    parser.add_argument("--unfreeze", type=int, default=60, help="backbone layers to unfreeze")
    args = parser.parse_args()

    labels = load_labels(args.labels)
    sets = read_splits(args.splits, labels)
    train = dataset(*sets["train"], training=True, batch=args.batch)
    val = dataset(*sets["val"], training=False, batch=args.batch)
    test = dataset(*sets["test"], training=False, batch=args.batch)

    model = build_model(len(labels))
    model.compile(
        optimizer=tf.keras.optimizers.Adam(1e-3),
        loss="sparse_categorical_crossentropy",
        metrics=["accuracy"],
    )
    stop = tf.keras.callbacks.EarlyStopping(patience=4, restore_best_weights=True)
    model.fit(train, validation_data=val, epochs=args.epochs, callbacks=[stop])

    # Unfreeze the top of the backbone with a low learning rate.
    base = model.layers[1]
    base.trainable = True
    for layer in base.layers[: -args.unfreeze]:
        layer.trainable = False
    model.compile(
        optimizer=tf.keras.optimizers.Adam(args.fine_tune_lr),
        loss="sparse_categorical_crossentropy",
        metrics=["accuracy"],
    )
    model.fit(train, validation_data=val, epochs=args.fine_tune_epochs, callbacks=[stop])

    not_a_note = labels.index(NOT_A_NOTE)
    val_probs = model.predict(val)
    threshold = tune_threshold(val_probs, np.array(sets["val"][1]), not_a_note)
    report = evaluate(model.predict(test), np.array(sets["test"][1]), threshold, not_a_note)

    args.out.mkdir(parents=True, exist_ok=True)
    model.save(args.out / "model.keras")
    (args.out / "metrics.json").write_text(json.dumps(report, indent=2))
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
