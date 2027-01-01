"""Plans where a whole song gives energy, so that what its instruments share lines up exactly."""

from collections.abc import Container, Iterable, Mapping, Sequence
from itertools import pairwise

from yarg_pipeline.charting.energy_plan import EnergyPlan, Span
from yarg_pipeline.charting.line_finder import LineFinder
from yarg_pipeline.charting.played_part import PlayedPart
from yarg_pipeline.charting.profile import EnergyProfile
from yarg_pipeline.errors import PipelineError
from yarg_pipeline.reaper.tempo_map import TempoMap


class EnergyPlanner:
    """Plans energy for all the parts of a song at once: what the band shares first, then what each has alone.

    Rock Band's tools refuse phrases of guitar, bass and drums that nearly coincide. So two of those parts
    have the very same phrase or none at the same time. Vocals are never part of a shared one, and may overlap.
    """

    BAND = ("PART GUITAR", "PART BASS", "PART DRUMS")
    _BEATS_PER_BAR = 4
    _FILL_GAP_BEATS = 1
    _MIN_FILL_GAP_S = 2.5
    # Half a meter, which is two phrases, is the least that can be used.
    _PHRASES_TO_USE = 2
    _LANDING_WORTH = 1.0
    _SECTION_WORTH = 0.5
    _MIDDLE_WORTH = 0.5

    def __init__(
        self,
        profile: EnergyProfile,
        parts: Sequence[PlayedPart],
        tempo_map: TempoMap,
        *,
        crashes: Container[float] = (),
        sections: Container[float] = (),
    ) -> None:
        """Take the finished parts, and the beats where a kick and crash land together and where sections start."""
        self._profile = profile
        self._parts = {part.track: part for part in parts}
        self._tempo_map = tempo_map
        self._crashes = crashes
        self._sections = sections
        if not parts:
            raise PipelineError("there are no charted parts to give energy")
        self._song = Span(min(part.hardest[0] for part in parts), max(part.hardest[-1] for part in parts))
        self._bars = range(
            int(self._song.start // self._BEATS_PER_BAR) * self._BEATS_PER_BAR,
            int(self._song.end) + 1,
            self._BEATS_PER_BAR,
        )
        self._taken: dict[str, list[Span]] = {track: [] for track in self._parts}
        self._finder = LineFinder(profile, crashes, sections)
        self._found: dict[tuple[str, ...], dict[Span, float]] = {}

    def plan(self, solos: Mapping[str, tuple[Span, ...]]) -> EnergyPlan:
        """Return the plan, refusing a solo that some difficulty has no notes in."""
        for track, spans in solos.items():
            if track not in self._parts or not all(map(self._parts[track].is_played, spans)):
                raise PipelineError(f"{track} has a solo without notes in every difficulty")
        band_wide = self._share()
        for stretch in self._stretches(self._wanted):
            for track in self._neediest():
                if not any(stretch.start <= phrase.start < stretch.end for phrase in self._taken[track]):
                    self._give([track], [stretch])
        for track in self._parts:
            while len(self._taken[track]) < self._wanted and self._give([track], self._widest_gaps(track)):
                pass
        phrases = {track: tuple(sorted(spans)) for track, spans in self._taken.items()}
        return EnergyPlan(phrases, band_wide, solos, self._fills(solos.get("PART DRUMS", ())))

    @property
    def _wanted(self) -> int:
        """How many phrases each part should have."""
        length_s = self._tempo_map.time_at(self._song.end) - self._tempo_map.time_at(self._song.start)
        return max(self._profile.fewest, round(length_s / self._profile.phrase_every_s[self._profile.flow]))

    def _stretches(self, count: int) -> list[Span]:
        """Return the song cut into equal stretches."""
        length = self._song.length / count
        edges = [self._song.start + index * length for index in range(count + 1)]
        return [Span(start, end) for start, end in pairwise(edges)]

    def _share(self) -> tuple[Span, ...]:
        """Give the whole band its shared phrases, spread over the song, and return them."""
        band = [track for track in self.BAND if track in self._parts]
        if len(band) < len(self.BAND):
            return ()
        count = max(self._profile.fewest_band_wide, round(self._wanted * self._profile.band_wide_share))
        for stretch in self._stretches(count):
            self._give(band, [stretch])
        if not self._taken[band[0]]:
            raise PipelineError("guitar, bass and drums never play long enough together for a band-wide phrase")
        return tuple(sorted(self._taken[band[0]]))

    def _neediest(self) -> list[str]:
        """Return the tracks, those with the fewest phrases first."""
        return sorted(self._parts, key=lambda track: len(self._taken[track]))

    def _widest_gaps(self, track: str) -> list[Span]:
        """Return the stretches between a part's phrases, the widest first."""
        taken = sorted(self._taken[track])
        edges = [self._song.start, *(edge for span in taken for edge in (span.start, span.end)), self._song.end]
        gaps = [Span(start, end) for start, end in zip(edges[::2], edges[1::2], strict=True)]
        return sorted(gaps, key=lambda gap: -gap.length)

    def _give(self, tracks: Sequence[str], stretches: Iterable[Span]) -> bool:
        """Give tracks one phrase to share, in the first stretch with room, and return whether there was one."""
        lines = self._lines(tuple(tracks))
        for stretch in stretches:
            worth = {
                span: value - self._MIDDLE_WORTH * self._off_middle(span, stretch)
                for span, value in lines.items()
                if stretch.start <= span.start < stretch.end
            }
            for span in sorted(worth, key=lambda span: (-worth[span], span)):
                if all(self._fits(track, span) for track in tracks):
                    for track in tracks:
                        self._taken[track].append(span)
                    return True
        return False

    def _lines(self, tracks: tuple[str, ...]) -> dict[Span, float]:
        """Return the lines some parts play, found once."""
        if tracks not in self._found:
            self._found[tracks] = self._finder.lines([self._parts[track] for track in tracks])
        return self._found[tracks]

    def _fits(self, track: str, span: Span) -> bool:
        """Return whether a part can have a phrase there beside everything already given."""
        if span.start < self._parts[track].hardest[0] + self._profile.runway_beats:
            return False
        for other in self._taken[track]:
            first, second = sorted((span, other))
            if span.overlaps(other, gap=self._profile.min_gap_beats):
                return False
            if not self._parts[track].is_played(Span(first.end, second.start)):
                return False
        rivals = [name for name in self.BAND if name in self._parts] if track in self.BAND else []
        return not any(span.overlaps(other) for name in rivals for other in self._taken[name])

    @staticmethod
    def _off_middle(span: Span, stretch: Span) -> float:
        """Return how far a span is from the middle of a stretch, from 0 to about 1."""
        return abs(span.start + span.end - stretch.start - stretch.end) / stretch.length

    def _fills(self, solos: Sequence[Span]) -> tuple[Span, ...]:
        """Return the bars before a downbeat where the drummer can use energy, clear of energy and solos."""
        drums = self._parts.get("PART DRUMS")
        phrases = sorted(self._taken.get("PART DRUMS", ()))
        if drums is None or len(phrases) < self._PHRASES_TO_USE:
            return ()
        struck = set(drums.hardest)
        spans = [Span(bar - self._profile.fill_beats, bar) for bar in self._bars if bar in struck]
        ready_at = phrases[self._PHRASES_TO_USE - 1].end
        clear = [
            span
            for span in spans
            if span.start >= ready_at + self._FILL_GAP_BEATS
            and not any(span.overlaps(other, gap=self._FILL_GAP_BEATS) for other in phrases)
            and not any(span.overlaps(solo) for solo in solos)
        ]
        chosen: list[Span] = []
        for span in sorted(clear, key=lambda span: (-self._landing(span), span.start)):
            if all(self._are_apart(span, other) for other in chosen):
                chosen.append(span)
        return tuple(sorted(chosen))

    def _landing(self, fill: Span) -> float:
        """Return how good a downbeat a fill lands on."""
        return self._LANDING_WORTH * (fill.end in self._crashes) + self._SECTION_WORTH * (fill.end in self._sections)

    def _are_apart(self, one: Span, other: Span) -> bool:
        """Return whether two fills come far enough apart to be a choice each time."""
        first, second = (Span(*map(self._tempo_map.time_at, (span.start, span.end))) for span in sorted((one, other)))
        return second.end - first.end >= self._profile.fill_every_s and second.start - first.end >= self._MIN_FILL_GAP_S
