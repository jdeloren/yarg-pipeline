"""Makes the stems asked for, with whichever models make them."""

import shutil
import tempfile
from collections.abc import Iterable, Mapping
from pathlib import Path

from yarg_pipeline.config import SeparationModel
from yarg_pipeline.errors import PipelineError
from yarg_pipeline.separation.uvr import Uvr


class StemSplitter:
    """Splits a song, or one of its stems, into any stems its models make.

    Where several models make a stem, the first is used. A model that starts from a stem gets that stem
    made for it. Each model runs once at most.
    """

    def __init__(self, uvr: Uvr, models: Mapping[str, SeparationModel]) -> None:
        """Take UVR and the models to choose from, by name, the preferred first."""
        self._uvr = uvr
        self._models = models

    def stems_from(self, source: str) -> tuple[str, ...]:
        """Return every stem the models make directly from a song or stem."""
        made = (stem for model in self._models.values() if model.starts_from == source for stem in model.makes)
        return tuple(dict.fromkeys(made))

    def models_for(self, stems: Iterable[str], source: str) -> list[str]:
        """Return the names of the models that make the stems from a source, in the order to run them."""
        order: list[str] = []
        for stem in stems:
            self._add_models(stem, source, order, ())
        return order

    def split(self, audio: Path, out: Path, stems: Iterable[str], *, source: str) -> dict[str, Path]:
        """Write the stems to `<out>/<stem>.wav`, from audio that is a song or the stem named."""
        wanted = tuple(dict.fromkeys(stems))
        order = self.models_for(wanted, source)
        if not audio.is_file():
            raise PipelineError(f"{audio} not found")
        if out.exists() and any(out.iterdir()):
            raise PipelineError(f"{out} is not empty; choose a new folder")
        out.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=out) as work:
            made = self._run(order, audio, Path(work), source)
            return {stem: Path(shutil.move(made[stem], out / f"{stem}.wav")) for stem in wanted}

    def _run(self, order: Iterable[str], audio: Path, work: Path, source: str) -> dict[str, Path]:
        """Run each model on what it starts from, and return every stem made."""
        made = {source: audio}
        for name in order:
            model = self._models[name]
            found = self._uvr.separate(model, made[model.starts_from], work / name)
            if missing := set(model.makes) - set(found):
                raise PipelineError(f"model {name} made {', '.join(found)}, not {', '.join(sorted(missing))}")
            made |= {stem: found[stem] for stem in model.makes if self._maker(stem) == name}
        return made

    def _maker(self, stem: str) -> str | None:
        """Return the name of the preferred model for a stem."""
        return next((name for name, model in self._models.items() if stem in model.makes), None)

    def _add_models(self, stem: str, source: str, order: list[str], waiting: tuple[str, ...]) -> None:
        """Add the model that makes a stem to the order, after those it depends on."""
        name = self._maker(stem)
        if name is None:
            known = ", ".join(dict.fromkeys(stem for model in self._models.values() for stem in model.makes))
            raise PipelineError(f"no model makes {stem!r} from {source!r}. The models in the settings make: {known}")
        if name in waiting:
            raise PipelineError(f"models {', '.join(waiting)} each start from what another makes")
        if name not in order:
            if self._models[name].starts_from != source:
                self._add_models(self._models[name].starts_from, source, order, (*waiting, name))
            order.append(name)
