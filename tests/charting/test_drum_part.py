import pytest

from yarg_pipeline.charting.drum_part import BLUE, GREEN, KICK, RED, TOM_MARKER, YELLOW, DrumHit, DrumPart
from yarg_pipeline.charting.grid import Grid
from yarg_pipeline.reaper.tempo_map import TempoMap, TempoPoint

ONE_BEAT_A_SECOND = TempoMap((TempoPoint(0, 60),))


def test_a_tom_is_marked_and_a_cymbal_is_not():
    part = DrumPart((DrumHit(1, BLUE, is_tom=True), DrumHit(2, BLUE)))
    notes = part.notes(ONE_BEAT_A_SECOND)
    assert [(note.beat, note.pitch) for note in notes] == [(1, BLUE), (1, TOM_MARKER[BLUE]), (2, BLUE)]


def test_hits_snapped_together_keep_to_two_hands():
    part = DrumPart((DrumHit(1, RED), DrumHit(1.04, YELLOW, strength=0.9), DrumHit(1.08, GREEN, strength=0.1)))
    snapped = part.snapped(ONE_BEAT_A_SECOND, Grid((1,)))
    assert {(hit.time_s, hit.lane) for hit in snapped.hits} == {(1, RED), (1, YELLOW)}


def test_a_delayed_part_keeps_its_shape():
    part = DrumPart((DrumHit(1, RED), DrumHit(2, RED))).delayed(0.5)
    assert part.end_s == pytest.approx(2.5)
    assert part.hits[0].time_s == pytest.approx(1.5)


def test_two_hands_play_the_strongest_hits_and_feet_are_free():
    struck = [DrumHit(1.0, KICK), DrumHit(1.01, RED, strength=0.9), DrumHit(1.0, YELLOW, strength=0.2)]
    hits = DrumPart((*struck, DrumHit(1.02, GREEN, strength=0.8))).playable().hits
    assert {hit.lane for hit in hits} == {KICK, RED, GREEN}
    assert len({hit.time_s for hit in hits}) == 1


def test_of_crowded_cymbals_the_one_struck_with_a_drum_is_kept():
    hits = (DrumHit(1.0, RED), DrumHit(1.0, YELLOW, strength=0.5), DrumHit(1.1, YELLOW), DrumHit(1.4, GREEN))
    assert [(hit.time_s, hit.lane) for hit in DrumPart(hits, 0.15).playable().hits] == [
        (1.0, RED),
        (1.0, YELLOW),
        (1.4, GREEN),
    ]
    assert len(DrumPart(hits).playable()) == 4
