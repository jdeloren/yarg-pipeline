"""Shows a plan for a song's energy as text, so that it can be judged without playing it."""

from collections.abc import Mapping, Sequence

from yarg_pipeline.charting.energy_plan import EnergyPlan, Span
from yarg_pipeline.charting.energy_planner import EnergyPlanner
from yarg_pipeline.charting.played_part import PlayedPart
from yarg_pipeline.reaper.tempo_map import TempoMap


class EnergyReport:
    """Writes where each part's energy is, what the whole band shares, and a map of the song a bar at a time."""

    _BEATS_PER_BAR = 4
    # A phrase fills a quarter of the meter, and a full meter lasts eight bars.
    _BEATS_EARNED = 8
    _BAND_WIDE, _ALONE, _SOLO, _FILL, _NOTHING = "#", "=", "s", "f", "."

    def __init__(
        self, plan: EnergyPlan, parts: Sequence[PlayedPart], tempo_map: TempoMap, sections: Mapping[float, str]
    ) -> None:
        """Take a plan, the parts it is for, and the beat each section starts on with its name."""
        self._plan = plan
        self._parts = parts
        self._tempo_map = tempo_map
        self._sections = sorted(sections.items())
        self._end = max(part.hardest[-1] for part in parts)

    def lines(self, fewest: int) -> list[str]:
        """Return the report, with a warning for a part that has fewer phrases than it should."""
        lines = ["Times are on the project's ruler.", "", f"BAND-WIDE (guitar, bass and drums): {self._band_wide()}"]
        for part in self._parts:
            lines += ["", *self._part(part, fewest)]
        if self._plan.fills:
            lines += ["", f"Drum fills, where the drummer can use energy: {self._times(self._plan.fills)}"]
        return [*lines, "", *self._map()]

    def _band_wide(self) -> str:
        """Return when the whole band shares a phrase."""
        return self._times(self._plan.band_wide) or "none, as the project does not have all three"

    def _part(self, part: PlayedPart, fewest: int) -> list[str]:
        """Return a part's heading and a line for each of its phrases."""
        phrases = self._plan.phrases[part.track]
        shared = self._shared(part.track)
        share = len(phrases) * self._BEATS_EARNED / (self._end - part.hardest[0])
        lines = [f"{part.track}: {len(phrases)} phrases, {len(shared)} band-wide, energy for {share:.0%} of the song"]
        if len(phrases) < fewest:
            lines.append(f"  WARNING: wanted at least {fewest}, but there was no room for more")
        if solos := self._plan.solos.get(part.track):
            lines.append(f"  solo {self._times(solos)}")
        for phrase in phrases:
            kind = "BAND-WIDE" if phrase in shared else "alone"
            count = part.count(phrase)
            notes = f"{count} notes" if count > 1 else "one held note"
            length = f"{phrase.length:.1f} beats"
            lines.append(
                f"  {self._times([phrase]):<15} {kind:<9} {length:>10}  {notes:<13}  {self._section(phrase)}".rstrip()
            )
        return lines

    def _shared(self, track: str) -> list[Span]:
        """Return a part's phrases that the whole band has."""
        return list(self._plan.band_wide) if track in EnergyPlanner.BAND else []

    def _section(self, phrase: Span) -> str:
        """Return the section a phrase starts in."""
        return next((name for start, name in reversed(self._sections) if start <= phrase.start), "")

    def _times(self, spans: Sequence[Span]) -> str:
        """Return spans as times."""
        return ", ".join(f"{self._time(span.start)}-{self._time(span.end)}" for span in spans)

    def _time(self, beat: float) -> str:
        """Return the time of a beat in minutes and seconds."""
        tenths = round(self._tempo_map.time_at(beat) * 10)
        return f"{tenths // 600}:{tenths % 600 / 10:04.1f}"

    def _map(self) -> list[str]:
        """Return a row for each part with a mark for each bar."""
        width = max(len(part.track) for part in self._parts)
        rows = [f"{part.track:<{width}} {self._row(part.track)}" for part in self._parts]
        return [*rows, f"{'':<{width}} each mark is a bar: # band-wide, = alone, s solo, f drum fill"]

    def _row(self, track: str) -> str:
        """Return the marks of a part's bars."""
        fills = self._plan.fills if track == "PART DRUMS" else ()
        phrases, shared = self._plan.phrases[track], self._shared(track)
        layers = (
            (self._BAND_WIDE, shared),
            (self._ALONE, phrases),
            (self._FILL, fills),
            (self._SOLO, self._plan.solos.get(track, ())),
        )
        bars = [Span(bar, bar + self._BEATS_PER_BAR) for bar in range(0, int(self._end) + 1, self._BEATS_PER_BAR)]
        return "".join(
            next((mark for mark, spans in layers if any(bar.overlaps(span) for span in spans)), self._NOTHING)
            for bar in bars
        )
