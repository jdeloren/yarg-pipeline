import numpy as np
import pytest
import soundfile as sf

from yarg_pipeline.charting.drum_part import BLUE, GREEN, KICK, YELLOW
from yarg_pipeline.charting.drums import Drums
from yarg_pipeline.charting.profile import DrumProfile, Gate


def test_kit_pieces_land_in_their_lanes_and_leakage_is_ignored(make_clicks):
    kit = {
        "kick": make_clicks("kick.wav", [0.5, 1.5], 3),
        "ride": make_clicks("ride.wav", [1.0], 3),
        "crash": make_clicks("crash.wav", [], 3),
        "vocals": make_clicks("vocals.wav", [2.0], 3),
    }
    assert [hit.lane for hit in Drums(kit, DrumProfile()).listen().hits] == [KICK, BLUE, KICK]
    assert [hit.lane for hit in Drums(kit, DrumProfile(cymbal_lanes={"ride": "green"})).listen().hits] == [
        KICK,
        GREEN,
        KICK,
    ]


def test_toms_are_spread_across_lanes_by_pitch(tmp_path):
    rate, audio = 44100, np.zeros(44100 * 4, dtype="float32")
    ring = np.arange(8000) / rate
    for time_s, pitch_hz in ((0.5, 220), (1.5, 140), (2.5, 80)):
        start = int(time_s * rate)
        audio[start : start + 8000] += (0.5 * np.sin(2 * np.pi * pitch_hz * ring) * np.exp(-ring * 15)).astype(
            "float32"
        )
    sf.write(tmp_path / "toms.wav", audio, rate)
    hits = Drums({"toms": tmp_path / "toms.wav"}, DrumProfile()).listen().hits
    assert [hit.lane for hit in hits] == [YELLOW, BLUE, GREEN]
    assert all(hit.is_tom for hit in hits)


def struck(tmp_path, name, hits, *, seconds=4):
    """Write a stem of drum hits, each a time, a pitch and a loudness."""
    rate, audio = 44100, np.zeros(44100 * seconds, dtype="float32")
    ring = np.arange(8000) / rate
    for time_s, pitch_hz, loudness in hits:
        start = int(time_s * rate)
        sound = loudness * np.sin(2 * np.pi * pitch_hz * ring) * np.exp(-ring * 15)
        audio[start : start + 8000] += sound.astype("float32")
    sf.write(tmp_path / name, audio, rate)
    return tmp_path / name


def test_a_snare_heard_through_the_toms_is_not_a_tom(tmp_path):
    kit = {
        "toms": struck(tmp_path, "toms.wav", [(0.5, 220, 0.3), (1.5, 230, 0.1), (2.5, 220, 0.3)]),
        "snare": struck(tmp_path, "snare.wav", [(1.5, 230, 0.8), (2.5, 230, 0.3)]),
    }
    assert [hit.time_s for hit in Drums(kit, DrumProfile()).listen().hits if hit.is_tom] == pytest.approx(
        [0.5, 2.5], abs=0.03
    )


def test_a_kick_in_the_tom_stem_is_not_a_tom(tmp_path):
    kit = {"toms": struck(tmp_path, "toms.wav", [(0.5, 220, 0.3), (1.5, 50, 0.3)])}
    assert len(Drums(kit, DrumProfile()).listen().hits) == 1


@pytest.mark.parametrize(("max_below_around", "count"), [(7, 10), (0, 9)])
def test_a_tom_in_the_hi_hat_stem_is_charted_like_the_others(tmp_path, max_below_around, count):
    times = [0.5 + place * 0.5 for place in range(10)]
    kit = {
        "toms": struck(tmp_path, "toms.wav", [(time_s, 220, 0.3) for time_s in times if time_s != 2.5], seconds=6),
        "snare": struck(tmp_path, "snare.wav", [(5.5, 230, 0.8)], seconds=6),
        "hi-hat": struck(tmp_path, "hi-hat.wav", [(2.5, 220, 0.3)], seconds=6),
    }
    profile = DrumProfile(max_below_around=max_below_around, sensitivity={"hi-hat": 1}, leave_out=["crash"])
    assert sum(hit.is_tom for hit in Drums(kit, profile).listen().hits) == count


def test_a_tom_roll_is_kept_whole_without_a_gate(tmp_path):
    roll = [(1 + 0.12 * stroke, 110, 0.5) for stroke in range(4)]
    kit = {"toms": struck(tmp_path, "toms.wav", roll)}
    counts = [
        len(Drums(kit, DrumProfile(gates={"toms": gate})).listen().hits)
        for gate in (Gate(min_rise=12, hold=0.1), Gate(min_rise=0))
    ]
    assert counts == [1, 4]


def test_one_cymbal_heard_in_two_stems_is_charted_once(tmp_path):
    hat = [(1, 6000, 0.5), (2, 6000, 0.15), (3, 6000, 0.5)]
    ride = [(1, 5000, 0.15), (2, 5000, 0.5), (3, 5000, 0.5)]
    kit = {"hi-hat": struck(tmp_path, "hat.wav", hat), "ride": struck(tmp_path, "ride.wav", ride)}
    hits = Drums(kit, DrumProfile()).listen().hits
    assert sorted((round(hit.time_s), hit.lane) for hit in hits) == [(1, YELLOW), (2, BLUE), (3, YELLOW), (3, BLUE)]
