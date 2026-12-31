import numpy as np
import soundfile as sf

from yarg_pipeline.charting.drums import BLUE, GREEN, KICK, RED, YELLOW, DrumHit, draft_hits, playable
from yarg_pipeline.charting.profile import DrumProfile


def test_two_hands_play_the_strongest_hits_and_feet_are_free():
    struck = [DrumHit(1.0, KICK), DrumHit(1.01, RED, strength=0.9), DrumHit(1.0, YELLOW, strength=0.2)]
    hits = playable([*struck, DrumHit(1.02, GREEN, strength=0.8)])
    assert {hit.lane for hit in hits} == {KICK, RED, GREEN}
    assert len({hit.time_s for hit in hits}) == 1


def test_kit_pieces_land_in_their_lanes_and_leakage_is_ignored(make_clicks):
    kit = {
        "kick": make_clicks("kick.wav", [0.5, 1.5], 3),
        "ride": make_clicks("ride.wav", [1.0], 3),
        "crash": make_clicks("crash.wav", [], 3),
        "vocals": make_clicks("vocals.wav", [2.0], 3),
    }
    assert [hit.lane for hit in draft_hits(kit, DrumProfile())] == [KICK, BLUE, KICK]
    assert [hit.lane for hit in draft_hits(kit, DrumProfile(cymbal_lanes={"ride": "green"}))] == [KICK, GREEN, KICK]


def test_toms_are_spread_across_lanes_by_pitch(tmp_path):
    rate, audio = 44100, np.zeros(44100 * 4, dtype="float32")
    ring = np.arange(8000) / rate
    for time_s, pitch_hz in ((0.5, 220), (1.5, 140), (2.5, 80)):
        start = int(time_s * rate)
        audio[start : start + 8000] += (0.5 * np.sin(2 * np.pi * pitch_hz * ring) * np.exp(-ring * 15)).astype(
            "float32"
        )
    sf.write(tmp_path / "toms.wav", audio, rate)
    hits = draft_hits({"toms": tmp_path / "toms.wav"}, DrumProfile())
    assert [hit.lane for hit in hits] == [YELLOW, BLUE, GREEN]
    assert all(hit.is_tom for hit in hits)
