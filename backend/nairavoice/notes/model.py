from __future__ import annotations

import io
import logging
import threading
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

log = logging.getLogger("nairavoice.notes")

IMAGE_SIZE = 224
NOT_A_NOTE = "NOT_A_NOTE"
# Must match ml/naira_eye/labels.txt.
LABELS = ("N5", "N10", "N20", "N50", "N100", "N200", "N500", "N1000", NOT_A_NOTE)
DENOMINATIONS = {label: int(label[1:]) for label in LABELS if label != NOT_A_NOTE}


class UnreadableImage(ValueError):
    pass


@dataclass(frozen=True)
class NotePrediction:
    label: str
    confidence: float

    @property
    def naira(self) -> int | None:
        return DENOMINATIONS.get(self.label)


class NoteModel(Protocol):
    def predict(self, image: bytes) -> NotePrediction: ...


def _pixels(image: bytes):
    import numpy as np
    from PIL import Image, ImageOps

    try:
        with Image.open(io.BytesIO(image)) as source:
            rgb = ImageOps.exif_transpose(source).convert("RGB")
    except Exception as error:  # Pillow raises many types for bad input
        raise UnreadableImage("not an image") from error
    rgb = rgb.resize((IMAGE_SIZE, IMAGE_SIZE))
    return np.asarray(rgb, dtype=np.float32)[np.newaxis, ...]


class LiteRtNoteModel:
    """The same model file the Android app ships, run with LiteRT."""

    def __init__(self, path: Path) -> None:
        from ai_edge_litert.interpreter import Interpreter

        self._interpreter = Interpreter(model_path=str(path), num_threads=2)
        self._interpreter.allocate_tensors()
        self._input = self._interpreter.get_input_details()[0]
        self._output = self._interpreter.get_output_details()[0]
        # One interpreter is not thread safe; requests take turns.
        self._lock = threading.Lock()

    def predict(self, image: bytes) -> NotePrediction:
        import numpy as np

        batch = _pixels(image)
        if self._input["dtype"] == np.uint8:
            batch = batch.round().astype(np.uint8)
        with self._lock:
            self._interpreter.set_tensor(self._input["index"], batch)
            self._interpreter.invoke()
            scores = self._interpreter.get_tensor(self._output["index"])[0].astype(np.float32)
        if self._output["dtype"] == np.uint8:
            scores /= 255.0
        best = int(scores.argmax())
        return NotePrediction(LABELS[best], float(scores[best]))


def load_note_model(path: str | None) -> NoteModel | None:
    """Load the model if the file and runtime are present, else run without it."""
    if not path or not Path(path).is_file():
        log.info("note model not configured; /v1/notes/identify will report unavailable")
        return None
    try:
        return LiteRtNoteModel(Path(path))
    except ImportError:
        log.warning("ai-edge-litert is not installed; install the vision extra")
        return None
