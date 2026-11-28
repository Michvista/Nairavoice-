"""Naira note recognition on the server, for clients that cannot run the model.

The Android app runs the model on the phone. The web app, and phones too old
to run it, send single camera frames here instead; this is the fallback the
build doc names. Frames are classified in memory and never stored or logged.
"""

from nairavoice.notes.model import (
    DENOMINATIONS,
    NOT_A_NOTE,
    LiteRtNoteModel,
    NoteModel,
    NotePrediction,
    load_note_model,
)

__all__ = [
    "DENOMINATIONS",
    "NOT_A_NOTE",
    "LiteRtNoteModel",
    "NoteModel",
    "NotePrediction",
    "load_note_model",
]
