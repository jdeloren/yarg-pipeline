from yarg_pipeline.charting.energy_plan import Span
from yarg_pipeline.charting.line_finder import LineFinder
from yarg_pipeline.charting.played_part import PlayedPart
from yarg_pipeline.charting.profile import EnergyProfile

FINDER = LineFinder(EnergyProfile(), crashes=(), sections=())


def played(*notes):
    """Return a part from beats and lengths, the same in every difficulty."""
    beats = tuple(beat for beat, _ in notes)
    return PlayedPart("PART BASS", {"expert": beats, "easy": beats}, tuple(length for _, length in notes))


def best(room, *parts):
    """Return the line that would make the best phrase, of those within a span."""
    lines = {
        span: worth for span, worth in FINDER.lines(parts).items() if room.start <= span.start and span.end <= room.end
    }
    return max(lines, key=lambda span: lines[span])


def run(start, count):
    """Return notes half a beat apart."""
    return [(start + index / 2, 0.25) for index in range(count)]


def test_a_whole_line_is_better_than_part_of_it_however_long():
    for count in (6, 10, 20):
        line = run(9.5, count)
        part = played(*run(0, 12), *line, *run(line[-1][0] + 4, 12))
        whole = Span(9.5, line[-1][0] + 0.25)
        assert best(Span(6, whole.end + 3), part) == whole


def test_one_note_is_a_line_only_if_it_is_held():
    alone = Span(10, 13)
    assert alone in FINDER.lines([played(*run(0, 12), (10, 3), *run(16, 12))])
    short = FINDER.lines([played(*run(0, 12), (10, 0.25), *run(16, 12))])
    assert not any(span.start == 10 and span.end < 16 for span in short)


def test_a_line_shared_by_parts_suits_them_all():
    steady = played(*run(0, 80))
    pausing = played(*run(0, 12), *run(10, 12), *run(20, 12))
    shared = best(Span(6, 19), steady, pausing)
    assert shared.start == 10
    assert shared.end < 20
