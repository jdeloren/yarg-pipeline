from yarg_pipeline.reaper.tempo_map import TempoMap, TempoPoint


def test_beats_and_seconds_agree_across_a_tempo_change():
    tempo = TempoMap((TempoPoint(0, 120), TempoPoint(4, 60)))
    assert (tempo.beat_at(4), tempo.beat_at(6)) == (8, 10)
    assert (tempo.time_at(8), tempo.time_at(10)) == (4, 6)


def test_one_tempo_is_steady():
    assert TempoMap((TempoPoint(0, 92),)).is_steady
    assert not TempoMap((TempoPoint(0, 92), TempoPoint(4, 93))).is_steady
