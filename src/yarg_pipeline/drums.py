"""Draft an Expert pro drums part from separated kit pieces."""

from dataclasses import dataclass
from pathlib import Path

import numpy as np
import soundfile as sf

from .onsets import hits

KICK, RED, YELLOW, BLUE, GREEN = 96, 97, 98, 99, 100
# Pro drums: lanes are cymbals unless one of these markers covers the note.
TOM_MARKER = {YELLOW: 110, BLUE: 111, GREEN: 112}
CYMBALS = {"hi-hat": YELLOW, "ride": BLUE, "crash": GREEN}
SENSITIVITY = {"kick": 0.30, "snare": 0.25, "toms": 0.30, "hi-hat": 0.25, "ride": 0.35, "crash": 0.35}
# Quieter than this and a piece is only leakage from the others.
_SILENT = 10 ** (-50 / 20)


@dataclass(frozen=True, order=True)
class Hit:
    time: float
    note: int
    tom: bool = False
    strength: float = 1.0


def draft(kit: dict[str, Path]) -> list[Hit]:
    found: list[Hit] = []
    for piece, path in kit.items():
        if piece not in SENSITIVITY or _loudness(path) < _SILENT:
            continue
        times = hits(path, SENSITIVITY[piece])
        if piece == "kick":
            found += [Hit(t, KICK, strength=s) for t, s in times]
        elif piece == "snare":
            found += [Hit(t, RED, strength=s) for t, s in times]
        elif piece == "toms":
            lanes = _tom_lanes(path, [t for t, _ in times])
            found += [Hit(t, lane, True, s) for (t, s), lane in zip(times, lanes)]
        else:
            found += [Hit(t, CYMBALS[piece], strength=s) for t, s in times]
    return playable(found)


def _loudness(path: Path) -> float:
    audio, _ = sf.read(path, always_2d=True, dtype="float32")
    return float(np.sqrt(np.mean(audio**2)))


def _tom_lanes(path: Path, times: list[float]) -> list[int]:
    """High toms go to yellow and low toms to green, by each hit's main pitch."""
    if not times:
        return []
    audio, rate = sf.read(path, always_2d=True, dtype="float32")
    audio = audio.mean(1)
    size = int(0.12 * rate)
    pitches = []
    for t in times:
        chunk = audio[int(t * rate) : int(t * rate) + size]
        spec = np.abs(np.fft.rfft(chunk * np.hanning(len(chunk)), 4 * size))
        freq = np.fft.rfftfreq(4 * size, 1 / rate)
        band = (freq > 50) & (freq < 400)
        pitches.append(float(freq[band][spec[band].argmax()]))
    low, high = np.percentile(pitches, [33, 67])
    if high / low < 1.15:  # effectively one tom
        return [BLUE] * len(times)
    return [YELLOW if p >= high else GREEN if p <= low else BLUE for p in pitches]


def playable(found: list[Hit], together: float = 0.03) -> list[Hit]:
    """Line up simultaneous hits, one per lane, with at most two hands at once."""
    out: list[Hit] = []
    group: list[Hit] = []

    def flush() -> None:
        if not group:
            return
        time = max(group, key=lambda h: h.strength).time
        lanes: dict[int, Hit] = {}
        for h in sorted(group, key=lambda h: -h.strength):
            lanes.setdefault(h.note, h)
        hands = [h for h in lanes.values() if h.note != KICK][:2]
        feet = [h for h in lanes.values() if h.note == KICK]
        out.extend(Hit(time, h.note, h.tom, h.strength) for h in feet + hands)

    for h in sorted(found):
        if group and h.time - group[0].time > together:
            flush()
            group = []
        group.append(h)
    flush()
    return sorted(out)


def snap(beats: list[float]) -> list[float]:
    """Snap to sixteenths or triplets, whichever fits each beat's hits better."""
    out = []
    by_beat: dict[int, list[float]] = {}
    for b in beats:
        by_beat.setdefault(int(np.floor(b + 1 / 12)), []).append(b)
    for b in beats:
        group = by_beat[int(np.floor(b + 1 / 12))]
        # Finer grids always fit closer, so each must earn its place.
        cost = {
            n: sum(abs(x * n - round(x * n)) / n for x in group) / len(group) + n * 0.004
            for n in (3, 4, 6, 8)
        }
        n = min(cost, key=cost.get)
        out.append(round(b * n) / n)
    return out
