"""Turn cropped note photos into camera like training scenes.

Public naira datasets show each note cropped against plain white. A phone
camera sees notes on tables, cloth and hands, often tilted, partly covered
and in poor light. Training on clean crops alone gives a high test score and
a model that fails in use. This script places every note onto varied
backgrounds with random scale, rotation, lighting, blur and finger shaped
occlusion, and builds the NOT_A_NOTE class from backgrounds alone.

Scenes keep the physical note id in their file name, so split_notes.py still
keeps every scene of one note in the same split.

Backgrounds come from --backgrounds (any folder of photos, searched
recursively) plus procedural surfaces (cloth, wood grain, gradients), so the
script works with no download at all.

Usage:
    python ml/naira_eye/make_scenes.py data/naira_notes --out data/naira_scenes \\
        --backgrounds data/backgrounds --per_note 4 --negatives 500
"""

from __future__ import annotations

import argparse
import random
from pathlib import Path

from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageOps

SIZE = 320
NOTE_CLASSES = ("N5", "N10", "N20", "N50", "N100", "N200", "N500", "N1000")
IMAGE_SUFFIXES = {".jpg", ".jpeg", ".png", ".webp"}
SKIN = [(141, 85, 36), (198, 134, 66), (224, 172, 105), (110, 60, 30), (80, 50, 30)]


def procedural_background(rng: random.Random) -> Image.Image:
    kind = rng.choice(["cloth", "wood", "gradient", "speckle"])
    base = tuple(rng.randrange(20, 235) for _ in range(3))
    image = Image.new("RGB", (SIZE, SIZE), base)
    draw = ImageDraw.Draw(image)
    if kind == "wood":
        for y in range(0, SIZE, rng.randrange(3, 7)):
            shade = rng.randrange(-30, 30)
            draw.line(
                [(0, y), (SIZE, y + rng.randrange(-8, 8))],
                tuple(max(0, min(255, c + shade)) for c in base),
                width=2,
            )
    elif kind == "cloth":
        step = rng.randrange(6, 16)
        other = tuple(rng.randrange(20, 235) for _ in range(3))
        for x in range(0, SIZE, step * 2):
            draw.rectangle([x, 0, x + step, SIZE], fill=other)
        image = Image.blend(image, image.rotate(90), 0.5)
    elif kind == "gradient":
        end = tuple(rng.randrange(20, 235) for _ in range(3))
        for y in range(SIZE):
            t = y / SIZE
            draw.line(
                [(0, y), (SIZE, y)],
                tuple(int(a + (b - a) * t) for a, b in zip(base, end, strict=True)),
            )
    else:
        for _ in range(4000):
            x, y = rng.randrange(SIZE), rng.randrange(SIZE)
            draw.point((x, y), tuple(rng.randrange(0, 255) for _ in range(3)))
    return image.filter(ImageFilter.GaussianBlur(rng.uniform(0, 1.5)))


def photo_background(path: Path, rng: random.Random) -> Image.Image:
    with Image.open(path) as source:
        image = ImageOps.exif_transpose(source).convert("RGB")
    side = min(image.size)
    crop = rng.randrange(max(1, side // 3), side + 1)
    x = rng.randrange(0, image.width - crop + 1)
    y = rng.randrange(0, image.height - crop + 1)
    return image.crop((x, y, x + crop, y + crop)).resize((SIZE, SIZE))


def background(photos: list[Path], rng: random.Random) -> Image.Image:
    if photos and rng.random() < 0.7:
        return photo_background(rng.choice(photos), rng)
    return procedural_background(rng)


def lighting(image: Image.Image, rng: random.Random) -> Image.Image:
    image = ImageEnhance.Brightness(image).enhance(rng.uniform(0.35, 1.3))
    image = ImageEnhance.Contrast(image).enhance(rng.uniform(0.6, 1.3))
    image = ImageEnhance.Color(image).enhance(rng.uniform(0.6, 1.3))
    # Warm indoor bulb or cool daylight cast.
    r, g, b = image.split()
    shift = rng.uniform(-0.12, 0.12)
    r = r.point(lambda v: min(255, int(v * (1 + shift))))
    b = b.point(lambda v: min(255, int(v * (1 - shift))))
    image = Image.merge("RGB", (r, g, b))
    if rng.random() < 0.4:
        image = image.filter(ImageFilter.GaussianBlur(rng.uniform(0.3, 2.2)))
    return image


def scene(note: Image.Image, photos: list[Path], rng: random.Random) -> Image.Image:
    canvas = background(photos, rng)
    width = int(SIZE * rng.uniform(0.55, 0.95))
    height = max(1, int(note.height * width / note.width))
    placed = note.convert("RGBA").resize((width, height))
    if rng.random() < 0.15:
        placed = placed.transpose(Image.Transpose.ROTATE_180)
    placed = placed.rotate(rng.uniform(-25, 25), expand=True, resample=Image.Resampling.BICUBIC)
    # Allow up to about a tenth of the note to fall outside the frame.
    x = rng.randrange(-placed.width // 10, max(1, SIZE - placed.width * 9 // 10))
    y = rng.randrange(-placed.height // 10, max(1, SIZE - placed.height * 9 // 10))
    canvas.paste(placed, (x, y), placed)
    if rng.random() < 0.5:
        draw = ImageDraw.Draw(canvas)
        cx = rng.choice([x, x + placed.width]) + rng.randrange(-20, 20)
        cy = rng.randrange(max(0, y), max(1, min(SIZE, y + placed.height)))
        rx, ry = rng.randrange(18, 40), rng.randrange(40, 80)
        draw.ellipse([cx - rx, cy - ry, cx + rx, cy + ry], fill=rng.choice(SKIN))
    return lighting(canvas, rng)


def note_id(path: Path) -> str:
    return path.stem.split("__", 1)[0]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("notes", type=Path)
    parser.add_argument("--out", type=Path, default=Path("data/naira_scenes"))
    parser.add_argument("--backgrounds", type=Path)
    parser.add_argument("--per_note", type=int, default=4)
    parser.add_argument("--negatives", type=int, default=500)
    parser.add_argument("--seed", type=int, default=2026)
    args = parser.parse_args()

    rng = random.Random(args.seed)
    photos = []
    if args.backgrounds and args.backgrounds.is_dir():
        photos = [p for p in args.backgrounds.rglob("*") if p.suffix.lower() in IMAGE_SUFFIXES]

    made = 0
    for label in NOTE_CLASSES:
        out = args.out / label
        out.mkdir(parents=True, exist_ok=True)
        for path in sorted((args.notes / label).glob("*")):
            if path.suffix.lower() not in IMAGE_SUFFIXES:
                continue
            with Image.open(path) as source:
                note = ImageOps.exif_transpose(source).convert("RGB")
            note.thumbnail((640, 640))
            for k in range(args.per_note):
                scene(note, photos, rng).save(
                    out / f"{note_id(path)}__{path.stem.split('__')[-1]}_s{k}.jpg", quality=88
                )
                made += 1

    negatives = args.out / "NOT_A_NOTE"
    negatives.mkdir(parents=True, exist_ok=True)
    for i in range(args.negatives):
        image = lighting(background(photos, rng), rng)
        if rng.random() < 0.3:
            draw = ImageDraw.Draw(image)
            cx, cy = rng.randrange(SIZE), rng.randrange(SIZE)
            draw.ellipse([cx - 40, cy - 70, cx + 40, cy + 70], fill=rng.choice(SKIN))
        image.save(negatives / f"bg{i:04d}__neg.jpg", quality=88)

    print(f"{made} note scenes and {args.negatives} negatives in {args.out}")
    print(f"{len(photos)} background photos used")


if __name__ == "__main__":
    main()
