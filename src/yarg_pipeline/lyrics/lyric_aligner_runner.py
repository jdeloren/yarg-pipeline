# /// script
# requires-python = ">=3.13,<3.15"
# dependencies = [
#     "soundfile>=0.13",
#     "torch>=2.9",
#     "torchaudio>=2.9",
# ]
# ///
"""Times syllables against the vocals that sing them, as JSON, with a wav2vec 2.0 speech model.

The model says which letter is sung in each 20 ms; the best path through the known letters gives their
times. PyTorch is large, so uv runs this file on its own, in an environment it keeps in its cache:
`uv run --script lyric_aligner_runner.py <vocals> <lines .json> <new .json>`.
"""

import json
import re
import sys
from pathlib import Path
from statistics import fmean
from typing import Any

import soundfile as sf
import torch
from torchaudio.functional import forced_align, resample
from torchaudio.pipelines import WAV2VEC2_ASR_BASE_960H

RATE = 16000
SAMPLES_PER_FRAME = 320
FRAME_S = SAMPLES_PER_FRAME / RATE
# The song is read in pieces, each with some of the sound around it.
PIECE_SAMPLES = 20 * RATE
MARGIN_SAMPLES = 2 * RATE
BLANK = 0
BETWEEN_WORDS = "|"
NOBODY = -1
# A line further than this from its given time is looked for again, from a little before that time.
STRAY_S = 1.0
EARLY_S = 0.5
LONGEST_LINE_S = 15


def letter_scores(audio: Path) -> torch.Tensor:
    """Return how likely each letter is in each frame, as log probabilities."""
    sound, rate = sf.read(audio, always_2d=True, dtype="float32")
    samples = resample(torch.from_numpy(sound.mean(1)), rate, RATE)
    model = WAV2VEC2_ASR_BASE_960H.get_model(dl_kwargs={"progress": False}).eval()
    pieces = []
    with torch.inference_mode():
        for start in range(0, len(samples), PIECE_SAMPLES):
            first = max(0, start - MARGIN_SAMPLES)
            piece = samples[first : start + PIECE_SAMPLES + MARGIN_SAMPLES]
            scores = torch.log_softmax(model(((piece - piece.mean()) / (piece.std() + 1e-5))[None])[0][0], -1)
            skipped = (start - first) // SAMPLES_PER_FRAME
            pieces.append(scores[skipped : skipped + PIECE_SAMPLES // SAMPLES_PER_FRAME])
    return torch.cat(pieces)


def timed(lines: list[dict[str, Any]], scores: torch.Tensor, start_s: float, end_s: float) -> list[dict[str, Any]]:
    """Return the syllables of some lines with their times, looked for in one stretch of the song."""
    labels = {letter: index for index, letter in enumerate(WAV2VEC2_ASR_BASE_960H.get_labels())}
    syllables: list[dict[str, Any]] = []
    letters: list[int] = []
    owners: list[int] = []
    for line in lines:
        for word in line["words"]:
            for text in word:
                spelled = [labels[letter] for letter in re.sub(r"[^A-Z']", "", text.upper())]
                letters += spelled
                owners += [len(syllables)] * len(spelled)
                syllables.append({"text": text, "line": line["line"]})
            letters.append(labels[BETWEEN_WORDS])
            owners.append(NOBODY)
    first = round(start_s / FRAME_S)
    # A path needs a frame for each letter, and another between two alike.
    last = max(round(end_s / FRAME_S), first + 2 * len(letters))
    path, logs = forced_align(scores[first:last][None], torch.tensor([letters[:-1]]), blank=BLANK)
    sureness = logs[0].exp().tolist()
    frames: dict[int, list[int]] = {}
    position, previous = -1, BLANK
    for frame, label in enumerate(path[0].tolist()):
        position += label not in (BLANK, previous)
        previous = label
        if label != BLANK:
            frames.setdefault(owners[position], []).append(frame)
    return [
        {
            **syllable,
            "start_s": round((first + sung[0]) * FRAME_S, 3),
            "end_s": round((first + sung[-1] + 1) * FRAME_S, 3),
            "sureness": round(fmean(sureness[frame] for frame in sung), 3),
        }
        for index, syllable in enumerate(syllables)
        if (sung := frames.get(index))
    ]


def without_strays(
    found: list[dict[str, Any]], lines: list[dict[str, Any]], scores: torch.Tensor
) -> list[dict[str, Any]]:
    """Return the syllables with any line far from its given time looked for again, near that time."""
    by_line = {line["line"]: [syllable for syllable in found if syllable["line"] == line["line"]] for line in lines}
    song_end_s = len(scores) * FRAME_S
    for line, following in zip(lines, [*lines[1:], None], strict=True):
        given_s = line["start_s"]
        if given_s is None or abs(by_line[line["line"]][0]["start_s"] - given_s) <= STRAY_S:
            continue
        next_s = by_line[following["line"]][0]["start_s"] if following else song_end_s
        end_s = min(next_s, given_s + LONGEST_LINE_S)
        if end_s > given_s:
            by_line[line["line"]] = timed([line], scores, max(0, given_s - EARLY_S), end_s)
    return [syllable for line in lines for syllable in by_line[line["line"]]]


def main() -> None:
    """Write every syllable's start, end and sureness, in the order they are sung."""
    audio, sheet, out = map(Path, sys.argv[1:])
    lines = [{**line, "line": index} for index, line in enumerate(json.loads(sheet.read_text("utf-8")))]
    scores = letter_scores(audio)
    found = without_strays(timed(lines, scores, 0, len(scores) * FRAME_S), lines, scores)
    out.write_text(json.dumps(found, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
