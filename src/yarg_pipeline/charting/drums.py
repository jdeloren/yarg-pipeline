"""The drums of a song, heard from separated kit pieces."""

from collections.abc import Mapping
from pathlib import Path
from typing import ClassVar

import numpy as np
import soundfile as sf
from numpy.typing import NDArray
from scipy.signal import find_peaks

from yarg_pipeline.audio.click_gate import ClickGate
from yarg_pipeline.audio.echo_filter import EchoFilter
from yarg_pipeline.audio.kicked_crashes import KickedCrashes
from yarg_pipeline.audio.leak_filter import LeakFilter
from yarg_pipeline.audio.onsets import Onset, find_onsets
from yarg_pipeline.audio.ringing_gate import RingingGate
from yarg_pipeline.charting.drum_part import BLUE, GREEN, KICK, RED, YELLOW, DrumHit, DrumPart
from yarg_pipeline.charting.grid import Grid
from yarg_pipeline.charting.profile import DrumProfile, KitPiece
from yarg_pipeline.charting.stroke import Stroke
from yarg_pipeline.charting.stroke_evener import StrokeEvener
from yarg_pipeline.charting.tom_lanes import TomLanes
from yarg_pipeline.errors import PipelineError


class Drums:
    """An Expert pro drums part, waiting to be heard in a kit's stems."""

    track = "PART DRUMS"

    LANE_BY_COLOR: ClassVar[Mapping[str, int]] = {"yellow": YELLOW, "blue": BLUE, "green": GREEN}
    _TOMS: ClassVar[KitPiece] = "toms"
    _STRUCK: ClassVar[tuple[KitPiece, ...]] = ("snare", "toms")
    # The pieces that can be heard through each other, by the one the leak is in.
    _LEAKS_FROM: ClassVar[Mapping[KitPiece, KitPiece]] = {"toms": "snare", "hi-hat": "ride", "ride": "hi-hat"}
    # Quieter than -50 dB, a piece is only leakage from the others.
    _LEAKAGE_RMS = 10 ** (-50 / 20)
    _TOM_WINDOW_S = 0.12
    _PITCH_HZ = (40, 450)
    _LOWEST_TOM_HZ = 62
    _STRONG_SHARE = 0.35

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
        hits = self._struck()
        hits += [hit for piece in self._played if piece not in self._STRUCK for hit in self._piece_hits(piece)]
        if not hits:
            raise PipelineError("no drum hits found")
        return DrumPart(tuple(hits), self._profile.fastest_cymbals).playable()

    @property
    def _played(self) -> list[KitPiece]:
        """The kit pieces to chart."""
        return [piece for piece in self._profile.sensitivity if piece not in self._profile.leave_out]

    def _piece_hits(self, piece: KitPiece) -> list[DrumHit]:
        """Return the hits of one kit piece, if the song has it."""
        if not self._is_heard(piece):
            return []
        lane = self._piece_lanes[piece]
        onsets = self._crashes() if piece == "crash" else self._kicks() if piece == "kick" else self._plain(piece)
        return [DrumHit(onset.time_s, lane, strength=onset.strength) for onset in onsets]

    def _plain(self, piece: KitPiece) -> list[Onset]:
        """Return when a piece is struck, without the strokes of another heard through."""
        return self._without_leaks(piece, self._piece_onsets(piece, self._kit[piece]))

    def _kicks(self) -> list[Onset]:
        """Return the kicks that are struck, not swells as low as one."""
        kicks = self._plain("kick")
        if not self._profile.max_click_below_usual:
            return kicks
        return ClickGate(self._kit["kick"], max_below_usual=self._profile.max_click_below_usual).passed(kicks)

    def _crashes(self) -> list[Onset]:
        """Return the crashes, with those that only the kick gives away."""
        crashes = self._plain("crash")
        if not self._profile.min_crash_surge or not self._is_heard("kick"):
            return crashes
        surges = KickedCrashes(self._kit["crash"], self._kicks(), min_surge_db=self._profile.min_crash_surge)
        return surges.completed(crashes)

    def _is_heard(self, piece: KitPiece) -> bool:
        """Return whether a kit piece is to be charted, and is in the song."""
        return piece in self._played and piece in self._kit and not self._is_leakage(self._kit[piece])

    def _piece_onsets(self, piece: KitPiece, stem: Path) -> list[Onset]:
        """Return when a piece is struck, without the ringing of pieces that have a gate."""
        echoes = EchoFilter(within_s=self._profile.echo, max_share=self._profile.max_echo_share)
        gate = self._profile.gates.get(piece)
        is_gated = gate is not None and gate.min_rise > 0
        onsets = find_onsets(stem, sensitivity=self._profile.sensitivity[piece], keep_ripples=is_gated)
        if gate is None or not gate.min_rise:
            return echoes.passed(onsets)
        return RingingGate(stem, min_rise=gate.min_rise, hold=gate.hold).passed(onsets)

    @property
    def _piece_lanes(self) -> dict[str, int]:
        """The lane of each kit piece that keeps to one."""
        cymbals: dict[str, int] = {
            cymbal: self.LANE_BY_COLOR[color] for cymbal, color in self._profile.cymbal_lanes.items()
        }
        return {"kick": KICK, **cymbals}

    def _is_leakage(self, stem: Path) -> bool:
        """Return whether a stem is too quiet to hold a kit piece."""
        audio, _ = sf.read(stem, always_2d=True, dtype="float32")
        return float(np.sqrt(np.mean(audio**2))) < self._LEAKAGE_RMS

    def _without_leaks(self, piece: KitPiece, onsets: list[Onset]) -> list[Onset]:
        """Return a piece's hits that are not a louder piece heard through."""
        source = self._LEAKS_FROM.get(piece)
        if source is None or source not in self._kit:
            return onsets
        struck = self._piece_onsets(source, self._kit[source])
        return LeakFilter(self._kit[piece], self._kit[source], struck, min_lead=self._profile.min_leak).passed(onsets)

    def _struck(self) -> list[DrumHit]:
        """Return the hits on the snare and toms, charted alike where they sound alike."""
        stems = {piece: self._kit[piece] for piece in self._STRUCK if self._is_heard(piece)}
        strokes = [stroke for piece, stem in stems.items() for stroke in self._strokes(piece, stem)]
        if len(stems) == len(self._STRUCK) and self._profile.max_below_around and self._is_heard("hi-hat"):
            heard = [*stems.values(), self._kit["hi-hat"]]
            strokes = StrokeEvener(heard, max_below_db=self._profile.max_below_around).evened(strokes)
        toms = [(stroke, stroke.pitch_hz) for stroke in strokes if stroke.pitch_hz is not None]
        lanes = TomLanes([self.LANE_BY_COLOR[color] for color in self._profile.tom_lanes])
        tom_hits = [
            DrumHit(stroke.time_s, lane, True, stroke.strength)
            for (stroke, _), lane in zip(toms, lanes.for_pitches([pitch for _, pitch in toms]), strict=True)
        ]
        snare_hits = [DrumHit(stroke.time_s, RED, False, stroke.strength) for stroke in strokes if not stroke.pitch_hz]
        return tom_hits + snare_hits

    def _strokes(self, piece: KitPiece, stem: Path) -> list[Stroke]:
        """Return the strokes in the snare's stem or the toms'. Anything lower than a tom is the kick."""
        onsets = self._piece_onsets(piece, stem)
        if piece != self._TOMS:
            return [Stroke(onset.time_s, onset.strength) for onset in onsets]
        audio, rate = sf.read(stem, always_2d=True, dtype="float32")
        mono = audio.mean(1)
        strokes = [
            Stroke(onset.time_s, onset.strength, self._pitch_hz(mono[int(onset.time_s * rate) :], rate))
            for onset in self._without_leaks(piece, onsets)
        ]
        return [stroke for stroke in strokes if stroke.pitch_hz and stroke.pitch_hz >= self._LOWEST_TOM_HZ]

    def _pitch_hz(self, sound: NDArray[np.float32], rate: int) -> float:
        """Return the pitch of the hit a sound starts with: the lowest strong one, as overtones can be louder."""
        sound = sound[: int(self._TOM_WINDOW_S * rate)]
        size = 4 * int(self._TOM_WINDOW_S * rate)
        spectrum = np.abs(np.fft.rfft(sound * np.hanning(len(sound)), size))
        frequencies = np.fft.rfftfreq(size, 1 / rate)
        lowest, highest = self._PITCH_HZ
        in_range = (frequencies > lowest) & (frequencies < highest)
        heard, loudness = frequencies[in_range], spectrum[in_range]
        peaks, _ = find_peaks(loudness, height=self._STRONG_SHARE * loudness.max())
        return float(heard[peaks[0]] if len(peaks) else heard[loudness.argmax()])
