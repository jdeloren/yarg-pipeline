import pytest

from yarg_pipeline.convert import convert, convert_file

PROJECT = """<REAPER_PROJECT 0.1 "4.22"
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


def test_only_dead_plugins_and_paths_change():
    new = convert(PROJECT)
    assert "rbprev" not in new and "COLORMAP \"C:" not in new
    assert new.count('MIDICOLORMAPFN "colormap_drums.png"') == 1
    assert 'TEXTSTRINGFILE "Pro Drums.txt"' in new
    kept = PROJECT.splitlines()
    dropped = [line.strip() for line in kept if line not in new.splitlines()]
    assert dropped == [
        "BYPASS 0 0", '<VST "VSTi: RBN Preview (RBN)" "rbprev_vst.dll" 0 ""', "BBBB",
        "FLOATPOS 32 32 659 497", "FXID {2}",
        'COLORMAP "C:\\Users\\me\\rockband_drums.png"', 'TEXTSTRINGFILE "Text Events List.txt"',
    ]
    assert sum(line.strip().startswith("<") for line in new.splitlines()) == new.splitlines().count(
        ">") + sum(line.strip() == ">" and line != ">" for line in new.splitlines())


def test_never_overwrites(tmp_path):
    source = tmp_path / "a.rpp"
    source.write_text(PROJECT)
    with pytest.raises(FileExistsError):
        convert_file(source, source)
