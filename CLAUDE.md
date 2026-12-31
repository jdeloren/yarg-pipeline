# yarg-pipeline

Song audio to a playable YARG chart. Read [docs/CONVENTIONS.md](docs/CONVENTIONS.md) before
changing code, and [docs/PLAN.md](docs/PLAN.md) for what is built and what is next.

- Run everything through `uv run`. Bare `python` is not on this machine's PATH.
- All five checks in CONVENTIONS.md pass before a commit.
- Never commit audio, stems, model weights or `*_rb3con` files: the songs are copyrighted.
- Never overwrite a REAPER project. Commands write a new copy beside it.
