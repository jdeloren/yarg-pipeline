import numpy as np
import soundfile as sf

from yarg_pipeline.charting.drum_part import BLUE, GREEN, KICK, YELLOW
from yarg_pipeline.charting.drums import Drums
from yarg_pipeline.charting.profile import DrumProfile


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
