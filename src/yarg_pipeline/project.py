"""Read and rewrite the parts of a REAPER project that a chart depends on.

Works on text so everything it does not understand (effects, colors, routing) survives.
"""

import re
from bisect import bisect_right
from dataclasses import dataclass, field

TICKS = 480
_POINT = re.compile(r"^    PT (\S+) (\S+)")
_NAME = re.compile(r'^    NAME (?:"([^"]*)"|(\S+))$')


@dataclass(frozen=True)
class TempoMap:
    """Square tempo changes, as (seconds, BPM)."""

    points: tuple[tuple[float, float], ...]
    beats: tuple[float, ...] = field(init=False)

    def __post_init__(self):
        beats = [0.0]
        for (t0, bpm), (t1, _) in zip(self.points, self.points[1:]):
            beats.append(beats[-1] + (t1 - t0) * bpm / 60)
        object.__setattr__(self, "beats", tuple(beats))

    def beat(self, time: float) -> float:
        i = max(0, bisect_right([t for t, _ in self.points], time) - 1)
        start, bpm = self.points[i]
        return self.beats[i] + (time - start) * bpm / 60

    def time(self, beat: float) -> float:
        i = max(0, bisect_right(self.beats, beat) - 1)
        start, bpm = self.points[i]
        return start + (beat - self.beats[i]) * 60 / bpm


@dataclass(frozen=True)
class Note:
    beat: float
    pitch: int
    length: float = 1 / 8  # beats
    velocity: int = 96


class Project:
    def __init__(self, text: str):
        self.lines = text.splitlines()

    def text(self) -> str:
        return "\n".join(self.lines) + "\n"

    def track(self, name: str) -> tuple[int, int]:
        """Line range of the named track's block."""
        start = None
        for i, line in enumerate(self.lines):
            if line.startswith("  <TRACK"):
                start = i
            elif start is not None and (m := _NAME.match(line)):
                if (m[1] if m[1] is not None else m[2]) == name:
                    end = next(j for j in range(i, len(self.lines)) if self.lines[j] == "  >")
                    return start, end + 1
        raise ValueError(f"the project has no {name} track")

    def tempo_map(self) -> TempoMap:
        points = []
        inside = False
        for line in self.lines:
            if line.startswith("  <TEMPOENVEX"):
                inside = True
            elif inside and line == "  >":
                break
            elif inside and (m := _POINT.match(line)):
                shape = line.split()[3] if len(line.split()) > 3 else "0"
                if shape != "1":
                    raise ValueError("gradual tempo changes are not supported")
                points.append((float(m[1]), float(m[2])))
        if not points:
            tempo = next(x for x in self.lines if x.startswith("  TEMPO "))
            points = [(0.0, float(tempo.split()[1]))]
        return TempoMap(tuple(points))

    def set_tempo(self, bpm: float) -> None:
        """Replace the whole tempo map with one 4/4 tempo."""
        out, inside = [], False
        for line in self.lines:
            if line.startswith("  <TEMPOENVEX"):
                inside = True
            elif inside and line == "  >":
                out.append(f"    PT 0 {bpm:.6f} 1 262148")
                inside = False
            if inside and _POINT.match(line):
                continue
            if line.startswith("  TEMPO "):
                line = f"  TEMPO {bpm:.6f} 4 4"
            out.append(line)
        self.lines = out

    def audio_items(self, name: str) -> list[int]:
        """Line numbers of the POSITION of each audio item on a track."""
        start, end = self.track(name)
        found, position = [], None
        for i in range(start, end):
            word = self.lines[i].strip()
            if word.startswith("POSITION "):
                position = i
            elif word.startswith("<SOURCE ") and word != "<SOURCE MIDI" and position:
                found.append(position)
        return found

    def move(self, line: int, seconds: float) -> None:
        if not self.lines[line].startswith("      POSITION "):
            raise ValueError("stale line number: look up items again after editing the project")
        self.lines[line] = f"      POSITION {seconds:.9f}"

    def track_names(self) -> list[str]:
        return [
            (m[1] if m[1] is not None else m[2])
            for i, line in enumerate(self.lines)
            if (m := _NAME.match(line)) and self.lines[i - 1].startswith("  <TRACK")
        ]

    def set_notes(self, name: str, notes: list[Note], seconds: float) -> None:
        """Replace the notes in a track's MIDI item, keeping its text events before beat 4."""
        start, end = self.track(name)
        source = next(
            (i for i in range(start, end) if self.lines[i].strip() == "<SOURCE MIDI"), None
        )
        if source is None:
            raise ValueError(f"{name} has no MIDI item")
        close = next(i for i in range(source, end) if self.lines[i] == "      >")
        head, tail, events = [], [], []
        tick, i = 0, source + 1
        while i < close:
            word = self.lines[i].strip()
            if re.match(r"<X \d+", word):
                block_end = next(
                    j for j in range(i, close) if self.lines[j].strip() == ">"
                )
                parts = word.split(" ", 2)
                tick += int(parts[1])
                if tick < 4 * TICKS:
                    events.append((tick, 0, parts[2], self.lines[i + 1 : block_end + 1]))
                i = block_end + 1
                continue
            if m := re.match(r"[Ee]m? (\d+) ", word):
                tick += int(m[1])
            else:
                (tail if events or tick else head).append(self.lines[i])
            i += 1

        for n in notes:
            on = round(n.beat * TICKS)
            off = on + max(1, round(n.length * TICKS))
            events.append((on, 2, f"90 {n.pitch:02x} {n.velocity:02x}", None))
            events.append((off, 1, f"80 {n.pitch:02x} 00", None))
        last = round(self.tempo_map().beat(seconds) * TICKS)
        events = sorted(events, key=lambda e: (e[0], e[1]))
        last = max([last] + [e[0] for e in events])
        events.append((last, 3, "b0 7b 00", None))

        body, previous = [], 0
        for tick, _, data, block in events:
            if block is None:
                body.append(f"        E {tick - previous} {data}")
            else:
                body += [f"        <X {tick - previous} {data}", *block]
            previous = tick
        self.lines[source + 1 : close] = head + body + tail

        for i in range(source, start, -1):  # the item must be long enough to show them
            if self.lines[i].startswith("      LENGTH "):
                self.lines[i] = f"      LENGTH {seconds:.9f}"
                break
