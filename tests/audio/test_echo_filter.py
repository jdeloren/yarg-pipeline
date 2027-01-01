from yarg_pipeline.audio.echo_filter import EchoFilter
from yarg_pipeline.audio.onsets import Onset


def test_a_weak_peak_just_after_a_hit_is_its_echo_and_quick_strong_hits_are_not():
    hits = [Onset(1.0, 1.0), Onset(1.08, 0.4), Onset(2.0, 1.0), Onset(2.08, 0.9), Onset(3.0, 1.0), Onset(3.3, 0.3)]
    passed = EchoFilter(within_s=0.12, max_share=0.5).passed(hits)
    assert [hit.time_s for hit in passed] == [1.0, 2.0, 2.08, 3.0, 3.3]
