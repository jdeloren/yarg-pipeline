"""Sounds and projects made for tests, so none need real songs."""

from collections.abc import Callable, Iterable
from pathlib import Path

import numpy as np
import pytest
import soundfile as sf

RATE = 44100
MakeClicks = Callable[[str, Iterable[float], float], Path]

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
  <TRACK {D}
    NAME COUNTIN
    <ITEM
      POSITION 0
      LENGTH 1
      <SOURCE WAVE
        FILE "stick.wav"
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
        <X 4800 0 0 0 1 "[play]"
          /wFbcGxheV0=
        >
        E 480 b0 7b 00
        GUID {C}
      >
    >
  >
  <TRACK {E}
    NAME BEAT
    <ITEM
      POSITION 0
      LENGTH 10
      <SOURCE MIDI
        HASDATA 1 480 QN
        E 480 b0 7b 00
      >
    >
  >
>
"""


@pytest.fixture
def make_clicks(tmp_path: Path) -> MakeClicks:
    """Write a sound with a short burst of noise at each time."""

    def make(name: str, times_s: Iterable[float], length_s: float) -> Path:
        audio = np.zeros(int(length_s * RATE), dtype="float32")
        burst = np.random.default_rng(0).normal(0, 0.5, 2000) * np.exp(-np.arange(2000) / 300)
        for time_s in times_s:
            start = int(time_s * RATE)
            audio[start : start + 2000] += burst.astype("float32")
        path = tmp_path / name
        sf.write(path, audio, RATE)
        return path

    return make


@pytest.fixture
def project_file(tmp_path: Path) -> Path:
    """Write a small project with a tempo change, a stem, a count-in, drums and a beat track."""
    path = tmp_path / "song.rpp"
    path.write_text(PROJECT, encoding="utf-8")
    return path


@pytest.fixture
def magma_listing():
    """Return the details of a song as Magma writes them, for guitar and drums in stereo."""
    return """(
   'song'
   (
      'name'
      "Song"
   )
   (
      'song'
      (
         'name'
         "songs/song/song"
      )
      (
         'tracks'
         (
            (
               'guitar'
               (4 5)
            )
         )
      )
      (
         'vols'
         (0.00 0.00 0.00 0.00)
      )
      ('vocal_parts' 1)
   )
   (
      'rank'
      ('drum' 242)
      ('guitar' 176)
      ('bass' 0)
      ('vocals' 218)
      ('keys' 0)
      ('real_keys' 0)
      ('band' 243)
   )
   ('rating' 4)
   ('song_id' 0)
)
"""
