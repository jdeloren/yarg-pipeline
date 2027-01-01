from yarg_pipeline.charting.charted_strum import ChartedStrum
from yarg_pipeline.charting.difficulty_reducer import DifficultyReducer
from yarg_pipeline.charting.profile import EasierProfile
from yarg_pipeline.charting.strum_chooser import KeptStrums
from yarg_pipeline.reaper.tempo_map import TempoMap, TempoPoint


def test_each_difficulty_is_made_from_the_one_above_within_its_lanes():
    shapes = [(0, 1, 2), (1, 3), (2, 4), (4,)]
    strums = [ChartedStrum(beat / 4, shapes[beat // 8 % 4], 0.1) for beat in range(64)]
    notes = [note for strum in strums for note in strum.notes("expert")]
    levels = EasierProfile().levels("PART GUITAR")
    easier = DifficultyReducer(KeptStrums.STEADY, levels).reduced(notes, TempoMap((TempoPoint(0, 120),)))
    beats = {name: {strum.beat for strum in kept} for name, kept in easier.items()}
    assert beats["easy"] < beats["medium"] < beats["hard"] < {strum.beat for strum in strums}
    assert max(strum.lanes[-1] for strum in easier["hard"]) == 4
    assert max(strum.lanes[-1] for strum in easier["medium"]) == 3
    assert max(strum.lanes[-1] for strum in easier["easy"]) == 2
    assert all(len(strum.lanes) == 1 for strum in easier["easy"])


def test_a_bass_keeps_the_quick_moves_a_guitar_loses():
    notes = [note for step in range(32) for note in ChartedStrum(step / 2, (step % 3,), 0.1).notes("expert")]
    levels = {part: EasierProfile().levels(part) for part in ("PART GUITAR", "PART BASS")}
    hard = {
        part: DifficultyReducer(KeptStrums.STEADY, by_name).reduced(notes, TempoMap((TempoPoint(0, 150),)))["hard"]
        for part, by_name in levels.items()
    }
    assert len(hard["PART BASS"]) == 32
    assert len(hard["PART GUITAR"]) < 32


def test_strums_are_read_back_as_they_were_charted():
    strums = [ChartedStrum(1, (0, 2), 0.5), ChartedStrum(2, (3,), 0.125)]
    assert ChartedStrum.of([note for strum in strums for note in strum.notes("hard")], "hard") == strums
