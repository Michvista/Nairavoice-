import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "naira_eye"))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "intent"))

import split_notes as note_split  # noqa: E402
from split_phrases import assign  # noqa: E402


def _touch(root: Path, label: str, name: str) -> None:
    folder = root / label
    folder.mkdir(parents=True, exist_ok=True)
    (folder / name).write_bytes(b"x")


def test_photos_of_one_note_stay_together(tmp_path: Path) -> None:
    for note in range(40):
        for shot in range(5):
            _touch(tmp_path, "N500", f"n500_{note:03d}__{shot}.jpg")
    sets = note_split.split(note_split.collect(tmp_path, ["N500"]))
    seen: dict[str, str] = {}
    for name, photos in sets.items():
        for photo in photos:
            assert seen.setdefault(photo.note_id, name) == name
    assert all(sets[name] for name in ("train", "val", "test"))


def test_assignment_is_stable() -> None:
    assert note_split.bucket("N500/n500_001") == note_split.bucket("N500/n500_001")


def test_name_without_note_id_is_rejected(tmp_path: Path) -> None:
    _touch(tmp_path, "N100", "photo.jpg")
    with pytest.raises(ValueError):
        note_split.collect(tmp_path, ["N100"])


def test_phrase_split_is_roughly_eighty_twenty() -> None:
    sets = [assign("en", f"phrase {i}") for i in range(2000)]
    assert 0.15 < sets.count("test") / len(sets) < 0.25
    assert assign("en", "Send 2k to Bisi") == assign("en", "  send 2k to bisi ")
