# /// script
# requires-python = ">=3.13,<3.15"
# dependencies = [
#     "basic-pitch[onnx]==0.4.0",
#     "setuptools<81",
# ]
#
# [tool.uv]
# override-dependencies = [
#     "onnxruntime>=1.20",
#     "tensorflow; python_version < '3'",
#     "tensorflow-macos; python_version < '3'",
# ]
# ///
"""Lists the notes in an audio file as JSON, with Spotify's Basic Pitch.

Basic Pitch asks for a TensorFlow too old for this Python, though its model runs without one. The overrides
above leave TensorFlow out, and uv runs this file on its own, in an environment it keeps in its cache:
`uv run --script basic_pitch_runner.py <audio> <new .json>`.
"""

import json
import sys
from pathlib import Path

from basic_pitch.inference import predict

# Basic Pitch drops notes under 128 ms unless told otherwise, which loses fast riffs.
_SHORTEST_NOTE_MS = 58


def main() -> None:
    """Write each note's start, end, pitch and strength, in time order."""
    audio, out = map(Path, sys.argv[1:])
    _, _, events = predict(audio, minimum_note_length=_SHORTEST_NOTE_MS)
    notes = [
        {"start_s": float(start), "end_s": float(end), "pitch": int(pitch), "strength": float(strength)}
        for start, end, pitch, strength, _ in sorted(events, key=lambda event: event[:3])
    ]
    out.write_text(json.dumps(notes, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
