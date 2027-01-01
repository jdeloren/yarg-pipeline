import pytest

from yarg_pipeline.charting.drum_reducer import DrumReducer
from yarg_pipeline.charting.drum_thinner import Driver
from yarg_pipeline.charting.profile import DrumLevels
from yarg_pipeline.midi import Note
from yarg_pipeline.reaper.tempo_map import TempoMap, TempoPoint

KICK, SNARE, HAT, CRASH = 96, 97, 98, 100
GREEN_TOM_MARKER = 112


@pytest.fixture
def reduced():
    """Return a function that thins hits, given as beats and pitches at 92 beats a minute."""

    def reduce(hits, *, driver=Driver.CYMBALS, markers=()):
        notes = [Note(beat, pitch) for beat, pitch in hits] + [Note(beat, GREEN_TOM_MARKER) for beat in markers]
        easier = DrumReducer(driver, DrumLevels().by_name).reduced(notes, TempoMap((TempoPoint(0, 92),)))
        return {name: {(hit.beat, 96 + lane) for hit in kept for lane in hit.lanes} for name, kept in easier.items()}

    return reduce


def test_easy_is_one_hand_on_the_beat_and_each_difficulty_is_within_the_one_above(reduced):
    hats = [(third / 3, HAT) for third in range(24)]
    hits = {*hats, *((beat, SNARE) for beat in (1, 3, 5, 7)), (0, KICK), (4, KICK)}
    easier = reduced(hits)
    assert easier["easy"] < easier["medium"] < easier["hard"] <= hits
    assert {hit for hit in easier["easy"] if hit[1] != KICK} == {
        *((beat, SNARE) for beat in (1, 3, 5, 7)),
        *((beat, HAT) for beat in (0, 2, 4, 6)),
    }


def test_the_beat_is_kept_over_a_cymbal_beside_it(reduced):
    assert reduced([(0, KICK), (1 / 3, HAT)])["medium"] == {(0, KICK)}


@pytest.mark.parametrize(("driver", "kept"), [(Driver.CYMBALS, HAT), (Driver.KICK, KICK)])
def test_what_drives_the_song_stays_longest(reduced, driver, kept):
    assert reduced([(1 / 3, HAT), (2 / 3, KICK)], driver=driver)["medium"] in [{(1 / 3, kept)}, {(2 / 3, kept)}]


def test_quick_kicks_go_first_unless_they_drive_the_song(reduced):
    hits = [(0, KICK), (1 / 3, KICK), (0, HAT), (1 / 3, HAT)]
    assert reduced(hits)["hard"] == set(hits) - {(1 / 3, KICK)}
    assert reduced(hits, driver=Driver.KICK)["hard"] == set(hits)


def test_a_crash_off_the_beat_stays_but_a_tom_in_its_lane_does_not(reduced):
    hits = [(1, HAT), (4 / 3, CRASH)]
    assert reduced(hits)["easy"] == {(4 / 3, CRASH)}
    assert reduced(hits, markers=[4 / 3])["easy"] == {(1, HAT)}
