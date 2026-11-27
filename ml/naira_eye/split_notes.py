"""Split note photos into train, validation and test sets by physical note.

Photos of the same physical note must never appear in two sets, or the test
score measures memory of that note rather than recognition. Expected layout:

    data/naira_notes/<CLASS>/<note_id>__<anything>.jpg

``note_id`` identifies one physical note (for example ``n500_017``). The split
is a stable hash of the note id, so adding photos never moves a note between
sets.

Usage: python ml/naira_eye/split_notes.py data/naira_notes --out ml/naira_eye/splits.csv
"""

from __future__ import annotations

import argparse
import csv
import hashlib
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

IMAGE_SUFFIXES = {".jpg", ".jpeg", ".png", ".webp"}
SPLITS = (("train", 0.70), ("val", 0.15), ("test", 0.15))


@dataclass(frozen=True)
class Photo:
    path: Path
    label: str
    note_id: str


def note_id_of(path: Path) -> str:
    stem = path.stem
    if "__" not in stem:
        raise ValueError(f"{path.name}: name must start with '<note_id>__'")
    return f"{path.parent.name}/{stem.split('__', 1)[0]}"


def bucket(note_id: str) -> str:
    """Stable assignment from a hash of the note id."""
    value = int(hashlib.sha256(note_id.encode()).hexdigest()[:8], 16) / 0xFFFFFFFF
    cumulative = 0.0
    for name, share in SPLITS:
        cumulative += share
        if value <= cumulative:
            return name
    return SPLITS[-1][0]


def collect(root: Path, labels: list[str]) -> list[Photo]:
    photos = []
    for label in labels:
        folder = root / label
        if not folder.is_dir():
            continue
        for path in sorted(folder.iterdir()):
            if path.suffix.lower() in IMAGE_SUFFIXES:
                photos.append(Photo(path, label, note_id_of(path)))
    return photos


def split(photos: list[Photo]) -> dict[str, list[Photo]]:
    out: dict[str, list[Photo]] = {name: [] for name, _ in SPLITS}
    for photo in photos:
        out[bucket(photo.note_id)].append(photo)
    return out


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("root", type=Path)
    parser.add_argument("--labels", type=Path, default=Path(__file__).with_name("labels.txt"))
    parser.add_argument("--out", type=Path, default=Path(__file__).with_name("splits.csv"))
    args = parser.parse_args()

    labels = [line.strip() for line in args.labels.read_text().splitlines() if line.strip()]
    sets = split(collect(args.root, labels))
    with args.out.open("w", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(["path", "label", "note_id", "split"])
        for name, photos in sets.items():
            for photo in photos:
                writer.writerow([photo.path.as_posix(), photo.label, photo.note_id, name])

    for name, photos in sets.items():
        counts = Counter(p.label for p in photos)
        notes = len({p.note_id for p in photos})
        print(
            f"{name:5} photos={len(photos):5} notes={notes:4} "
            + " ".join(f"{k}={counts[k]}" for k in labels)
        )


if __name__ == "__main__":
    main()
