"""The drums of a song, heard from separated kit pieces."""

from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import ClassVar

import numpy as np
import soundfile as sf
from numpy.typing import NDArray

from yarg_pipeline.audio.echo_filter import EchoFilter
from yarg_pipeline.audio.onsets import Onset, find_onsets
from yarg_pipeline.audio.ringing_gate import RingingGate
from yarg_pipeline.charting.drum_part import BLUE, GREEN, KICK, RED, YELLOW, DrumHit, DrumPart
from yarg_pipeline.charting.grid import Grid
from yarg_pipeline.charting.profile import DrumProfile, KitPiece
from yarg_pipeline.errors import PipelineError


class Drums:
    """An Expert pro drums part, waiting to be heard in a kit's stems."""

    track = "PART DRUMS"

    _LANE_BY_COLOR: ClassVar[Mapping[str, int]] = {"yellow": YELLOW, "blue": BLUE, "green": GREEN}
    _TOMS = "toms"
    # Quieter than -50 dB, a piece is only leakage from the others.
    _LEAKAGE_RMS = 10 ** (-50 / 20)
    _TOM_WINDOW_S = 0.12
    _TOM_PITCH_HZ = (50, 400)
    # With less between its high and low toms than this ratio, a kit has one tom.
    _ONE_TOM_RATIO = 1.15

    def __init__(self, kit: Mapping[str, Path], profile: DrumProfile) -> None:
        """Take a stem for each kit piece by name, and the charting choices to hear them by."""
        self._kit = kit
        self._profile = profile

    @property
    def grid(self) -> Grid:
        """The grid the hits snap to."""
        return Grid(self._profile.grid_divisions)

    def listen(self) -> DrumPart:
        """Return a playable part, ignoring stems that are not drums."""
        hits = [hit for piece in self._played for hit in self._piece_hits(piece)]
        if not hits:
            raise PipelineError("no drum hits found")
        return DrumPart(tuple(hits), self._profile.fastest_cymbals_s).playable()

    @property
    def _played(self) -> list[KitPiece]:
        """The kit pieces to chart."""
        return [piece for piece in self._profile.sensitivity if piece not in self._profile.leave_out]

    def _piece_hits(self, piece: KitPiece) -> list[DrumHit]:
        """Return the hits of one kit piece, if the song has it."""
        stem = self._kit.get(piece)
        if stem is None or self._is_leakage(stem):
            return []
        onsets = self._piece_onsets(piece, stem)
        lanes = self._tom_lanes(stem, onsets) if piece == self._TOMS else [self._piece_lanes[piece]] * len(onsets)
        return [
            DrumHit(onset.time_s, lane, piece == self._TOMS, onset.strength)
            for onset, lane in zip(onsets, lanes, strict=True)
        ]

    def _piece_onsets(self, piece: KitPiece, stem: Path) -> list[Onset]:
        """Return when a piece is struck, without the ringing of pieces that have a gate."""
        echoes = EchoFilter(within_s=self._profile.echo_s, max_share=self._profile.max_echo_share)
        gate = self._profile.gates.get(piece)
        onsets = find_onsets(stem, sensitivity=self._profile.sensitivity[piece], keep_ripples=gate is not None)
        if gate is None:
            return echoes.passed(onsets)
        return RingingGate(stem, min_rise_db=gate.min_rise_db, hold_s=gate.hold_s).passed(onsets)

    @property
    def _piece_lanes(self) -> dict[str, int]:
        """The lane of each kit piece that keeps to one."""
        cymbals: dict[str, int] = {
            cymbal: self._LANE_BY_COLOR[color] for cymbal, color in self._profile.cymbal_lanes.items()
        }
        return {"kick": KICK, "snare": RED, **cymbals}

    def _is_leakage(self, stem: Path) -> bool:
        """Return whether a stem is too quiet to hold a kit piece."""
        audio, _ = sf.read(stem, always_2d=True, dtype="float32")
        return float(np.sqrt(np.mean(audio**2))) < self._LEAKAGE_RMS

    def _tom_lanes(self, stem: Path, onsets: Sequence[Onset]) -> list[int]:
        """Return a lane for each tom hit: high toms yellow, low toms green, the rest blue."""
        if not onsets:
            return []
        audio, rate = sf.read(stem, always_2d=True, dtype="float32")
        mono = audio.mean(1)
        starts = [onset.time_s for onset in onsets]
        pitches = [
            self._main_pitch_hz(mono[int(start * rate) : int((start + self._TOM_WINDOW_S) * rate)], rate)
            for start in starts
        ]
        low, high = np.percentile(pitches, [33, 67])
        if high / low < self._ONE_TOM_RATIO:
            return [BLUE] * len(onsets)
        return [YELLOW if pitch >= high else GREEN if pitch <= low else BLUE for pitch in pitches]

    def _main_pitch_hz(self, sound: NDArray[np.float32], rate: int) -> float:
        """Return the loudest frequency a tom could have."""
        size = 4 * int(self._TOM_WINDOW_S * rate)
        spectrum = np.abs(np.fft.rfft(sound * np.hanning(len(sound)), size))
        frequencies = np.fft.rfftfreq(size, 1 / rate)
        lowest, highest = self._TOM_PITCH_HZ
        in_range = (frequencies > lowest) & (frequencies < highest)
        return float(frequencies[in_range][spectrum[in_range].argmax()])
