import argparse
import subprocess
import sys
from pathlib import Path

from . import config
from .check import check
from .convert import convert_file
from .draft import draft_drums
from .stems import separate


def _doctor(cfg: config.Config) -> int:
    ok = True
    for label, path in {
        "UVR 6 command line": cfg.uvr_cli,
        "REAPER": cfg.reaper_exe,
    }.items():
        found = path.exists()
        ok &= found
        print(f"{'ok     ' if found else 'MISSING'} {label}: {path}")
    if cfg.uvr_cli.is_file():
        for use, model in (("stem", cfg.stems), ("drum kit", cfg.kit)):
            listed = subprocess.run(
                [str(cfg.uvr_cli), "--models-dir", str(model.models_dir), "list-models"],
                capture_output=True, text=True, encoding="utf-8", errors="replace",
            ).stdout
            names = {line.split("  [")[0].strip() for line in listed.splitlines()}
            found = model.name in names
            ok &= found
            print(f"{'ok     ' if found else 'MISSING'} {use} model: {model.name}")
    return 0 if ok else 1


def _check(folder: Path) -> int:
    report = check(folder)
    for part, counts in report.counts.items():
        print(f"{part:18}" + "  ".join(f"{d} {n}" for d, n in counts.items()))
    for problem in report.problems:
        print(f"PROBLEM: {problem}")
    return 1 if report.problems else 0


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8", errors="replace")
    parser = argparse.ArgumentParser(prog="yarg-pipeline")
    parser.add_argument("--config", type=Path, default=config.DEFAULT_FILE)
    sub = parser.add_subparsers(dest="cmd", required=True)
    sub.add_parser("doctor", help="check that the tools and model are installed")
    p = sub.add_parser("stems", help="split a song into stems")
    p.add_argument("audio", type=Path)
    p.add_argument("out", type=Path, help="new or empty folder")
    p = sub.add_parser("kit", help="split a drum stem into kick, snare, toms and cymbals")
    p.add_argument("audio", type=Path)
    p.add_argument("out", type=Path, help="new or empty folder")
    p = sub.add_parser("draft-drums", help="draft Expert drums into a copy of a project")
    p.add_argument("project", type=Path)
    p.add_argument("drums", type=Path, help="the drum stem")
    p.add_argument("kit", type=Path, help="folder made by the kit command")
    p.add_argument("out", type=Path, help="new project file, in the same folder")
    p.add_argument(
        "--bpm", type=float,
        help="rough tempo of a steady song; rebuilds the tempo map. Leave out to keep it",
    )
    p = sub.add_parser("check", help="check a finished YARG song folder")
    p.add_argument("folder", type=Path)
    p = sub.add_parser("convert", help="make a REAPER 7 copy of an old REAPER 4 project")
    p.add_argument("project", type=Path)
    args = parser.parse_args(argv)
    try:
        if args.cmd == "check":
            return _check(args.folder)
        if args.cmd == "convert":
            target = args.project.with_name(f"{args.project.stem} (Reaper 7).rpp")
            convert_file(args.project, target)
            print(target)
            return 0
        if args.cmd == "draft-drums":
            kit = {f.stem: f for f in args.kit.glob("*.wav")}
            result = draft_drums(args.project, args.out, args.drums, kit, args.bpm)
            if result.bpm:
                print(f"tempo {result.bpm:.3f} BPM, within {result.drift * 1000:.0f} ms throughout")
            print(f"{result.notes} notes written to {args.out}")
            return 0
        cfg = config.load(args.config)
        if args.cmd == "doctor":
            return _doctor(cfg)
        for name, path in separate(cfg, getattr(cfg, args.cmd), args.audio, args.out).items():
            print(f"{name:8} {path}")
        return 0
    except (OSError, ValueError, RuntimeError, subprocess.CalledProcessError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
