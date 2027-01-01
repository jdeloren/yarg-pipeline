import re

import numpy as np
import pytest
from tests.conftest import PROJECT

from yarg_pipeline.audio.tempo_finder import SteadyTempo, TempoFinder
from yarg_pipeline.charting.drum_part import KICK, DrumHit, DrumPart
from yarg_pipeline.charting.drums import Drums
from yarg_pipeline.charting.grid import Grid
from yarg_pipeline.charting.profile import DrumProfile
from yarg_pipeline.errors import PipelineError
from yarg_pipeline.reaper.project import Project
from yarg_pipeline.workflows.drafter import Drafter


def draft_drums(project_file, kit, *, near_bpm=None, profile=None):
    """Draft drums into b.rpp, taking the tempo from the kick."""
    target = project_file.with_name("b.rpp")
    drafter = Drafter(project_file, target, near_bpm and TempoFinder(kit["kick"]).near(near_bpm))
    hit_count = drafter.add(Drums(kit, profile or DrumProfile()))
    drafter.save()
    return hit_count


def kick_ticks(project_text):
    tick, found = 0, []
    block = project_text.split('NAME "PART DRUMS"')[1].split("<TRACK")[0]
    for delta, content in re.findall(r"^ +(?:E|<X) (\d+) (.*)$", block, re.MULTILINE):
        tick += int(delta)
        if content == "90 60 60":
            found.append(tick)
    return found


def test_without_a_tempo_the_map_is_kept_and_notes_go_at_real_times(project_file, make_clicks, tmp_path):
    kick = make_clicks("kick.wav", [1.0, 2.0], 4)
    draft_drums(project_file, {"kick": kick})
    text = (tmp_path / "b.rpp").read_text(encoding="utf-8")
    assert Project(text).tempo_map == Project(PROJECT).tempo_map
    assert kick_ticks(text) == pytest.approx([9 * 480, 10 * 480], abs=8)
    assert project_file.read_text(encoding="utf-8") == PROJECT


def test_with_a_tempo_the_stems_move_with_the_grid_and_every_hit_is_on_it(project_file, make_clicks, tmp_path):
    kick = make_clicks("kick.wav", 0.3 + np.arange(80) * 0.5, 42)
    hit_count = draft_drums(project_file, {"kick": kick}, near_bpm=120)
    text = (tmp_path / "b.rpp").read_text(encoding="utf-8")
    project, ticks = Project(text), kick_ticks(text)
    assert hit_count == len(ticks) == 80
    assert all(tick % 480 == 0 for tick in ticks)
    first_hit_s = project.tempo_map.time_at(ticks[0] / 480)
    assert first_hit_s == pytest.approx(project.audio_positions_s("drums")[0] + 0.3, abs=0.015)
    assert project.audio_positions_s("COUNTIN") == pytest.approx([2.0], abs=0.01)
    assert text.split("NAME BEAT")[1].count(" 90 0c ") == pytest.approx(23, abs=2)


def test_a_drifting_song_is_refused_and_nothing_is_written(project_file, make_clicks, tmp_path):
    kick = make_clicks("kick.wav", np.cumsum(np.linspace(0.5, 0.506, 100)), 52)
    with pytest.raises(PipelineError, match="drifts"):
        draft_drums(project_file, {"kick": kick}, near_bpm=120)
    assert not (tmp_path / "b.rpp").exists()


def test_a_silent_kit_is_refused(project_file, make_clicks, tmp_path):
    silence = make_clicks("kick.wav", [], 4)
    with pytest.raises(PipelineError, match="no drum hits"):
        draft_drums(project_file, {"kick": silence})


def test_hits_the_grid_brings_together_still_need_only_two_hands(project_file, make_clicks, tmp_path):
    beats = np.arange(80) * 0.5
    kit = {
        "kick": make_clicks("kick.wav", 0.3 + beats, 42),
        "snare": make_clicks("snare.wav", 0.3 + beats, 42),
        "hi-hat": make_clicks("hat.wav", 0.3 + beats, 42),
        "crash": make_clicks("crash.wav", 0.35 + beats, 42),
    }
    profile = DrumProfile(grid_divisions=(1,))
    draft_drums(project_file, kit, near_bpm=120, profile=profile)
    text = (tmp_path / "b.rpp").read_text(encoding="utf-8")
    block = text.split('NAME "PART DRUMS"')[1].split("<TRACK")[0]
    assert len(re.findall(r" 90 6[1234] ", block)) == 2 * 80
    assert len(kick_ticks(text)) == 80


class Cowbell:
    """An instrument the drafter has never heard of, struck once."""

    grid = Grid((1,))

    def __init__(self, track, time_s):
        self.track = track
        self._time_s = time_s

    def listen(self):
        return DrumPart((DrumHit(self._time_s, KICK),))


def test_any_instruments_can_be_added_and_the_beat_track_covers_the_longest(project_file):
    target = project_file.with_name("b.rpp")
    drafter = Drafter(project_file, target, SteadyTempo(bpm=120, first_beat_s=0, worst_drift_s=0))
    assert [drafter.add(Cowbell("PART DRUMS", 20)), drafter.add(Cowbell("BEAT", 1))] == [1, 1]
    drafter.save()
    text = target.read_text(encoding="utf-8")
    assert kick_ticks(text) == [(12 + 40) * 480]
    assert text.split("NAME BEAT")[1].count(" 90 0c ") == (12 + 40 + 8) / 4


def test_an_empty_draft_is_not_saved(project_file):
    with pytest.raises(PipelineError, match="add an instrument"):
        Drafter(project_file, project_file.with_name("b.rpp")).save()
