"""Drafts an Expert pro drums part from separated kit pieces."""

from collections.abc import Iterable, Iterator, Mapping, Sequence
from dataclasses import dataclass, replace
from pathlib import Path

import numpy as np
import soundfile as sf
from numpy.typing import NDArray

from yarg_pipeline.audio.gate import gate_onsets
from yarg_pipeline.audio.onsets import Onset, find_onsets
from yarg_pipeline.charting.profile import DrumProfile

KICK, RED, YELLOW, BLUE, GREEN = 96, 97, 98, 99, 100
# In pro drums a lane is a cymbal unless its marker covers the note.
TOM_MARKER = {YELLOW: 110, BLUE: 111, GREEN: 112}

_LANE_BY_COLOR = {"yellow": YELLOW, "blue": BLUE, "green": GREEN}
_TOMS = "toms"
# Quieter than -50 dB, a piece is only leakage from the others.
_LEAKAGE_RMS = 10 ** (-50 / 20)
_HANDS = 2
_TOGETHER_S = 0.03
_TOM_WINDOW_S = 0.12
_TOM_PITCH_HZ = (50, 400)
# With less between its high and low toms than this ratio, a kit has one tom.
_ONE_TOM_RATIO = 1.15


@dataclass(frozen=True, order=True)
class DrumHit:
    """One drum or cymbal struck, with its strength from 0 to 1."""

    time_s: float
    lane: int
    is_tom: bool = False
    strength: float = 1.0


def draft_hits(kit: Mapping[str, Path], profile: DrumProfile) -> list[DrumHit]:
    """Return a playable Expert part from kit pieces by name, ignoring pieces that are not drums."""
    found: list[DrumHit] = []
    lanes = _piece_lanes(profile)
    for piece, sensitivity in profile.sensitivity.items():
        path = kit.get(piece)
        if path is None or _rms(path) < _LEAKAGE_RMS:
            continue
        gate = profile.gates.get(piece)
        onsets = find_onsets(path, sensitivity=sensitivity, keep_ripples=gate is not None)
        if gate:
            onsets = gate_onsets(path, onsets, min_rise_db=gate.min_rise_db, hold_s=gate.hold_s)
        found += _tom_hits(path, onsets) if piece == _TOMS else _lane_hits(lanes[piece], onsets)
    return playable(found)


def playable(hits: Iterable[DrumHit]) -> list[DrumHit]:
    """Line up hits struck together, keeping one per lane and the strongest two for the hands."""
    return sorted(hit for group in _struck_together(hits) for hit in _playable_group(group))


def _piece_lanes(profile: DrumProfile) -> dict[str, int]:
    """Return the lane of each kit piece that keeps to one."""
    cymbals: dict[str, int] = {cymbal: _LANE_BY_COLOR[color] for cymbal, color in profile.cymbal_lanes.items()}
    return {"kick": KICK, "snare": RED, **cymbals}


def _lane_hits(lane: int, onsets: Iterable[Onset]) -> list[DrumHit]:
    """Return onsets as hits in one lane."""
    return [DrumHit(onset.time_s, lane, strength=onset.strength) for onset in onsets]


def _tom_hits(path: Path, onsets: Sequence[Onset]) -> list[DrumHit]:
    """Return onsets as tom hits, each in the lane its pitch suits."""
    lanes = _tom_lanes(path, [onset.time_s for onset in onsets])
    return [DrumHit(onset.time_s, lane, True, onset.strength) for onset, lane in zip(onsets, lanes, strict=True)]


def _rms(path: Path) -> float:
    """Return a file's average loudness, where 1 is full scale."""
    audio, _ = sf.read(path, always_2d=True, dtype="float32")
    return float(np.sqrt(np.mean(audio**2)))


def _tom_lanes(path: Path, times_s: Sequence[float]) -> list[int]:
    """Return a lane for each tom hit: high toms yellow, low toms green, the rest blue."""
    if not times_s:
        return []
    audio, rate = sf.read(path, always_2d=True, dtype="float32")
    mono = audio.mean(1)
    pitches = [_main_pitch_hz(mono[int(t * rate) : int((t + _TOM_WINDOW_S) * rate)], rate) for t in times_s]
    low, high = np.percentile(pitches, [33, 67])
    if high / low < _ONE_TOM_RATIO:
        return [BLUE] * len(times_s)
    return [YELLOW if pitch >= high else GREEN if pitch <= low else BLUE for pitch in pitches]


def _main_pitch_hz(sound: NDArray[np.float32], rate: int) -> float:
    """Return the loudest frequency a tom could have."""
    size = 4 * int(_TOM_WINDOW_S * rate)
    spectrum = np.abs(np.fft.rfft(sound * np.hanning(len(sound)), size))
    frequencies = np.fft.rfftfreq(size, 1 / rate)
    lowest, highest = _TOM_PITCH_HZ
    in_range = (frequencies > lowest) & (frequencies < highest)
    return float(frequencies[in_range][spectrum[in_range].argmax()])


def _struck_together(hits: Iterable[DrumHit]) -> Iterator[list[DrumHit]]:
    """Yield runs of hits too close in time to be played apart."""
    group: list[DrumHit] = []
    for hit in sorted(hits):
        if group and hit.time_s - group[0].time_s > _TOGETHER_S:
            yield group
            group = []
        group.append(hit)
    if group:
        yield group


def _playable_group(group: Sequence[DrumHit]) -> list[DrumHit]:
    """Return what one drummer can strike at once, all at the strongest hit's time."""
    time_s = max(group, key=lambda hit: hit.strength).time_s
    by_lane: dict[int, DrumHit] = {}
    for hit in sorted(group, key=lambda hit: -hit.strength):
        by_lane.setdefault(hit.lane, hit)
    feet = [hit for hit in by_lane.values() if hit.lane == KICK]
    hands = [hit for hit in by_lane.values() if hit.lane != KICK][:_HANDS]
    return [replace(hit, time_s=time_s) for hit in feet + hands]
