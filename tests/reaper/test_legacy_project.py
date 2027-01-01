from yarg_pipeline.reaper.legacy_project import LegacyProject

OLD_PROJECT = """<REAPER_PROJECT 0.1 "4.22"
  <TRACK '{A}'
    NAME "PART DRUMS"
    <FXCHAIN
      BYPASS 1 0
      <VST "VSTi: ReaSynth (Cockos)" "reasynth.dll" 0 ""
        AAAA
      >
      FLOATPOS 0 0 0 0
      FXID {1}
      WAK 0
      BYPASS 0 0
      <VST "VSTi: RBN Preview (RBN)" "rbprev_vst.dll" 0 ""
        BBBB
      >
      FLOATPOS 32 32 659 497
      FXID {2}
      WAK 0
    >
    <ITEM
      NAME "PART DRUMS"
      <SOURCE MIDI
        E 480 90 60 60
        COLORMAP "C:\\Users\\me\\rockband_drums.png"
        TEXTSTRINGFILE "Text Events List.txt"
      >
    >
  >
>
"""

MIGRATED = """<REAPER_PROJECT 0.1 "4.22"
  <TRACK '{A}'
    NAME "PART DRUMS"
    MIDICOLORMAPFN "colormap_drums.png"
    <FXCHAIN
      BYPASS 1 0
      <VST "VSTi: ReaSynth (Cockos)" "reasynth.dll" 0 ""
        AAAA
      >
      FLOATPOS 0 0 0 0
      FXID {1}
      WAK 0
    >
    <ITEM
      NAME "PART DRUMS"
      <SOURCE MIDI
        E 480 90 60 60
        TEXTSTRINGFILE "Pro Drums.txt"
      >
    >
  >
>
"""


def test_only_dead_plugins_and_missing_files_change(tmp_path):
    (tmp_path / "old.rpp").write_text(OLD_PROJECT, encoding="utf-8")
    LegacyProject(tmp_path / "old.rpp").save_migrated(tmp_path / "new.rpp")
    assert (tmp_path / "new.rpp").read_text(encoding="utf-8") == MIGRATED
