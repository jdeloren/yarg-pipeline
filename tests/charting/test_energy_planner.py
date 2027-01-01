from itertools import combinations, pairwise

import pytest

from yarg_pipeline.charting.energy_flow import EnergyFlow
from yarg_pipeline.charting.energy_plan import Span
from yarg_pipeline.charting.energy_planner import EnergyPlanner
from yarg_pipeline.charting.energy_report import EnergyReport
from yarg_pipeline.charting.played_part import PlayedPart
from yarg_pipeline.charting.profile import EnergyProfile
from yarg_pipeline.errors import PipelineError
from yarg_pipeline.reaper.tempo_map import TempoMap, TempoPoint

GUITAR, BASS, DRUMS = EnergyPlanner.BAND
STEADY = TempoMap((TempoPoint(0, 120),))
SONG_BEATS = 400


def part(track, played=range(SONG_BEATS)):
    """Return a part with a note on each beat, and one in four of them on Easy."""
    beats = {"expert": tuple(played), "easy": tuple(beat for beat in played if beat % 4 == 0)}
    return PlayedPart(track, beats, (0.5,) * len(beats["expert"]))


def singer():
    """Return a singer with a phrase of six notes every ten beats."""
    phrases = tuple(Span(start + 0.5, start + 6.5) for start in range(0, SONG_BEATS, 10))
    notes = tuple(phrase.start + step for phrase in phrases for step in range(6))
    return PlayedPart("PART VOCALS", {"expert": notes}, (0.5,) * len(notes), phrases)


BAND = [part(track) for track in EnergyPlanner.BAND]


@pytest.mark.parametrize("flow", EnergyFlow)
def test_band_phrases_are_the_same_or_apart_and_every_difficulty_can_earn_them(flow):
    parts = [*BAND, singer()]
    profile = EnergyProfile(flow=flow)
    plan = EnergyPlanner(profile, parts, STEADY).plan({})
    for one, other in combinations(EnergyPlanner.BAND, 2):
        pairs = [(a, b) for a in plan.phrases[one] for b in plan.phrases[other] if a.overlaps(b)]
        assert pairs == [(span, span) for span in plan.band_wide]
    assert plan.band_wide
    for played in parts:
        phrases = plan.phrases[played.track]
        assert len(phrases) >= profile.fewest
        assert all(played.is_played(phrase) for phrase in phrases)
        assert all(played.is_played(Span(a.end, b.start)) for a, b in pairwise(phrases))
    assert set(plan.phrases["PART VOCALS"]) <= set(singer().sung_phrases)


def test_no_part_opens_with_energy():
    late = part(BASS, range(60, SONG_BEATS))
    parts = [part(GUITAR), late, part(DRUMS), singer()]
    plan = EnergyPlanner(EnergyProfile(runway_beats=16), parts, STEADY).plan({})
    for played in parts:
        assert plan.phrases[played.track][0].start >= played.hardest[0] + 16


def test_a_freer_flow_gives_more_and_most_phrases_are_a_parts_own():
    counts = [
        len(EnergyPlanner(EnergyProfile(flow=flow), BAND, STEADY).plan({}).phrases[GUITAR])
        for flow in (EnergyFlow.SCARCE, EnergyFlow.BALANCED, EnergyFlow.GENEROUS)
    ]
    assert counts == sorted(set(counts))
    plan = EnergyPlanner(EnergyProfile(), BAND, STEADY).plan({})
    assert len(plan.band_wide) < len(plan.phrases[GUITAR]) / 2


def test_a_crash_draws_a_phrase_only_as_much_as_asked():
    crashes = {28.0, 128.0, 228.0, 328.0}
    with_pull, without = (
        EnergyPlanner(EnergyProfile(crash_pull=pull), BAND, STEADY, crashes=crashes).plan({}) for pull in (2, 0)
    )
    starts = [{span.start for spans in plan.phrases.values() for span in spans} for plan in (with_pull, without)]
    assert len(starts[0] & crashes) > len(starts[1] & crashes)
    assert starts[0] - crashes


def test_drum_fills_wait_for_energy_and_keep_clear_of_it_and_of_solos():
    solo = Span(200, 260)
    plan = EnergyPlanner(EnergyProfile(), BAND, STEADY).plan({DRUMS: (solo,)})
    assert plan.fills
    assert plan.fills[0].start > plan.phrases[DRUMS][1].end
    assert not any(fill.overlaps(other) for fill in plan.fills for other in (*plan.phrases[DRUMS], solo))
    assert all(b.end - a.end >= 30 for a, b in pairwise(plan.fills))
    assert {note.pitch for note in plan.fill_notes()} == set(range(120, 125))


def test_what_cannot_be_planned_is_refused():
    with pytest.raises(PipelineError, match="no charted parts"):
        EnergyPlanner(EnergyProfile(), [], STEADY)
    with pytest.raises(PipelineError, match="PART BASS has no easy notes"):
        PlayedPart(BASS, {"expert": (1,), "easy": ()}, (1,))
    with pytest.raises(PipelineError, match="solo without notes"):
        EnergyPlanner(EnergyProfile(), BAND, STEADY).plan({GUITAR: (Span(500, 520),)})
    apart = [part(GUITAR, range(100)), part(BASS, range(100, 200)), part(DRUMS, range(200, 300))]
    with pytest.raises(PipelineError, match="never play long enough together"):
        EnergyPlanner(EnergyProfile(), apart, STEADY).plan({})


def test_the_report_tells_band_wide_from_alone_and_warns_of_too_few():
    parts = [*BAND, part("PART VOCALS", range(20))]
    plan = EnergyPlanner(EnergyProfile(), parts, STEADY).plan({GUITAR: (Span(200, 240),)})
    lines = EnergyReport(plan, parts, STEADY, {0: "intro", 200: "solo"}).lines(4)
    text = "\n".join(lines)
    assert text.count("  BAND-WIDE") == 3 * len(plan.band_wide)
    assert "solo 1:40.0-2:00.0" in text
    assert "WARNING: wanted at least 4" in text
    rows = {line.split(" ")[1]: line for line in lines if "...." in line}
    assert rows["GUITAR"].count("#") == 2 * len(plan.band_wide)
    assert "f" in rows["DRUMS"].split()[-1]
    assert "#" not in rows["VOCALS"]


def test_without_the_whole_band_nothing_is_band_wide():
    parts = [part(GUITAR), part(BASS)]
    plan = EnergyPlanner(EnergyProfile(), parts, STEADY).plan({})
    assert plan.band_wide == ()
    assert plan.fills == ()
    assert "none" in EnergyReport(plan, parts, STEADY, {}).lines(1)[2]
