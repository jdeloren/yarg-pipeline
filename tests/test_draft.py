import numpy as np
import pytest
import soundfile as sf

from yarg_pipeline.draft import draft_drums
from yarg_pipeline.drums import GREEN, KICK, RED, YELLOW, Hit, playable, snap
from yarg_pipeline.onsets import hits, steady_tempo
from yarg_pipeline.project import Note, Project, TempoMap

RATE = 44100
PROJECT = """<REAPER_PROJECT 0.1 "7.86/win64" 1
  TEMPO 120 4 4 0
  <TEMPOENVEX
    ACT 1 -1
    PT 0.000000000000 120.0000000000 1 262148
    PT 4.000000000000 60.0000000000 1
  >
  <TRACK {A}
    NAME drums
    <ITEM
      POSITION 4
      LENGTH 60
      <SOURCE FLAC
        FILE "drums.wav"
      >
    >
  >
  <TRACK {B}
    NAME "PART DRUMS"
    <ITEM
      POSITION 0
      LENGTH 10
      <SOURCE MIDI
        HASDATA 1 480 QN
        <X 0 0 0 0 3 "PART DRUMS"
          /wNQQVJUIERSVU1T
        >
        E 960 90 60 60
        E 120 80 60 00
        E 480 b0 7b 00
        GUID {C}
      >
    >
  >
>
"""


def clicks(path, times, seconds):
    audio = np.zeros(int(seconds * RATE), dtype="float32")
    burst = np.random.default_rng(0).normal(0, 0.5, 2000) * np.exp(-np.arange(2000) / 300)
    for t in times:
        audio[int(t * RATE) : int(t * RATE) + 2000] += burst.astype("float32")
    sf.write(path, audio, RATE)
    return path


def test_tempo_map_round_trip():
    tempo = TempoMap(((0, 120), (4, 60)))
    assert tempo.beat(4) == 8 and tempo.beat(6) == 10
    assert tempo.time(10) == 6


def test_hits_are_found_at_the_right_time(tmp_path):
    times = [0.5, 1.0, 1.61, 2.2]
    found = [t for t, _ in hits(clicks(tmp_path / "a.wav", times, 3))]
    assert found == pytest.approx(times, abs=0.012)


def test_steady_tempo_refines_a_rough_guess(tmp_path):
    song = clicks(tmp_path / "a.wav", 0.2 + np.arange(115) * 60 / 137.3, 52)
    bpm, first, drift = steady_tempo(song, 137)
    assert bpm == pytest.approx(137.3, abs=0.02)
    assert first == pytest.approx(0.2, abs=0.02) and drift < 0.02


def test_playable_limits_hands_but_not_feet():
    group = [Hit(1.0, KICK), Hit(1.01, RED, strength=0.9), Hit(1.0, YELLOW, strength=0.2),
             Hit(1.02, GREEN, strength=0.8)]
    assert {h.note for h in playable(group)} == {KICK, RED, GREEN}
    assert len({h.time for h in playable(group)}) == 1


def test_snap_chooses_triplets_or_sixteenths_per_beat():
    assert snap([1.01, 1.34, 1.66, 2.0, 2.26, 2.49, 2.76]) == pytest.approx(
        [1, 4 / 3, 5 / 3, 2, 2.25, 2.5, 2.75])


def test_draft_keeps_the_tempo_map_and_uses_real_times(tmp_path):
    source = tmp_path / "a.rpp"
    source.write_text(PROJECT)
    stem = clicks(tmp_path / "kick.wav", [1.0, 2.0], 4)
    draft_drums(source, tmp_path / "b.rpp", stem, {"kick": stem})
    new = Project((tmp_path / "b.rpp").read_text())
    assert new.tempo_map() == Project(PROJECT).tempo_map()
    # Audio starts at 4 s = beat 8, then runs at 60 BPM: hits on beats 9 and 10.
    ticks = [int(x.split()[1]) for x in new.lines if " 90 60 " in x]
    assert ticks[0] == pytest.approx(9 * 480, abs=8)
    assert source.read_text() == PROJECT
    assert '        <X 0 0 0 0 3 "PART DRUMS"' in new.lines and "        GUID {C}" in new.lines


def test_draft_with_bpm_puts_hits_on_the_grid(tmp_path):
    source = tmp_path / "a.rpp"
    source.write_text(PROJECT)
    stem = clicks(tmp_path / "kick.wav", 0.3 + np.arange(80) * 0.5, 42)
    result = draft_drums(source, tmp_path / "b.rpp", stem, {"kick": stem}, 120)
    new = Project((tmp_path / "b.rpp").read_text())
    assert len(new.tempo_map().points) == 1 and result.notes == 80
    tick, on = 0, []
    for line in new.lines:
        if line.startswith("        E ") or line.startswith("        <X "):
            tick += int(line.split()[1])
            if " 90 60 " in line:
                on.append(tick)
    assert all(t % 480 == 0 for t in on)
    # The audio must move with the grid: its first hit is 0.3 s in.
    stem_start = float(new.lines[new.audio_items("drums")[0]].split()[1])
    assert new.tempo_map().time(on[0] / 480) == pytest.approx(stem_start + 0.3, abs=0.015)
    # Nothing outside the tempo, item positions and notes may change.
    allowed = ("TEMPO", "PT", "POSITION", "LENGTH", "E ", "<X")
    old = [x for x in PROJECT.splitlines() if not x.strip().startswith(allowed)]
    assert [x for x in new.lines if not x.strip().startswith(allowed)] == old


def test_set_notes_rejects_unknown_track():
    with pytest.raises(ValueError, match="no PART BASS"):
        Project(PROJECT).set_notes("PART BASS", [Note(1, 96)], 5)
