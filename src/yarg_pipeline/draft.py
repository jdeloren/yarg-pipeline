"""Write a drafted drum part into a copy of a REAPER project."""

from dataclasses import dataclass
from pathlib import Path

from . import drums
from .onsets import steady_tempo
from .project import Note, Project

LEAD_IN = 12  # beats before the start of the audio when the tempo map is rebuilt
COUNT_IN = (4, 6, 8, 9, 10, 11)
DOWNBEAT, UPBEAT = 12, 13


@dataclass
class Result:
    notes: int
    bpm: float | None
    drift: float | None


def draft_drums(
    source: Path,
    target: Path,
    drum_stem: Path,
    kit: dict[str, Path],
    near_bpm: float | None = None,
) -> Result:
    """Replace PART DRUMS with a drafted Expert part.

    With near_bpm the project gets one refined tempo, the stems are lined up to its beat
    and notes snap to the grid. Without it the project's tempo map is kept and each note
    is placed at the exact time of its hit.
    """
    if target.exists():
        raise FileExistsError(f"{target} already exists")
    if source.resolve().parent != target.resolve().parent:
        raise ValueError("keep the copy beside the original so relative audio paths still work")
    project = Project(source.read_text(encoding="utf-8", errors="surrogateescape"))
    bpm = drift = None

    if near_bpm is not None:
        bpm, first_beat, drift = steady_tempo(drum_stem, near_bpm)
        if drift > 0.03:
            raise ValueError(
                f"the song drifts {drift * 1000:.0f} ms from a steady {bpm:.2f} BPM; "
                "leave out --bpm to keep the project's own tempo map"
            )
        project.set_tempo(bpm)
        start = LEAD_IN * 60 / bpm - first_beat
        for line in _stem_items(project):
            project.move(line, start)
        if "COUNTIN" in project.track_names():
            for line, beat in zip(project.audio_items("COUNTIN"), COUNT_IN):
                project.move(line, beat * 60 / bpm)
    else:
        start = float(project.lines[_stem_items(project)[0]].split()[1])

    tempo = project.tempo_map()
    hits = drums.draft(kit)
    if not hits:
        raise ValueError("no drum hits found")
    beats = [tempo.beat(h.time + start) for h in hits]
    if bpm is not None:
        beats = drums.snap(beats)
    notes = {}
    for hit, beat in zip(hits, beats):
        notes[(beat, hit.note)] = Note(beat, hit.note)
        if hit.tom:
            marker = drums.TOM_MARKER[hit.note]
            notes[(beat, marker)] = Note(beat, marker)
    end = start + hits[-1].time + 4
    project.set_notes("PART DRUMS", _no_overlaps(list(notes.values())), end)
    if bpm is not None and "BEAT" in project.track_names():
        count = int(tempo.beat(end))
        project.set_notes(
            "BEAT",
            [Note(b, UPBEAT if b % 4 else DOWNBEAT, 1 / 4) for b in range(count)],
            end,
        )
    with target.open("w", encoding="utf-8", errors="surrogateescape", newline="\r\n") as f:
        f.write(project.text())
    return Result(len(hits), bpm, drift)


def _stem_items(project: Project) -> list[int]:
    """Every full-length stem item, checked to start together."""
    items = []
    for name in project.track_names():
        if name != "COUNTIN":
            items += project.audio_items(name)
    if not items:
        raise ValueError("the project has no audio stems")
    if len({round(float(project.lines[i].split()[1]), 4) for i in items}) > 1:
        raise ValueError("the audio stems do not all start at the same time")
    return items


def _no_overlaps(notes: list[Note]) -> list[Note]:
    """Shorten each note that would run into the next one in its lane."""
    out = []
    following: dict[int, float] = {}
    for n in sorted(notes, key=lambda n: -n.beat):
        gap = following.get(n.pitch, float("inf")) - n.beat
        out.append(Note(n.beat, n.pitch, min(n.length, gap), n.velocity))
        following[n.pitch] = n.beat
    return sorted(out, key=lambda n: (n.beat, n.pitch))
